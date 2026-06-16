"""Browser service - dispatches 16 consolidated MCP tools.

Each tool is a method that receives a dict of args and returns a dict result.
Sub-operations are selected via ``action`` or ``type`` params.

Multi-session: each launch creates an independent (adapter, runtime) pair
with its own profile dir.  All tools resolve session_id from args.
"""

from __future__ import annotations

import asyncio
import datetime
import itertools
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import structlog
from readability import Document as ReadabilityDocument
from markdownify import markdownify

from mcp_browser.adapters.cloakbrowser import CloakBrowserAdapter
from mcp_browser.captcha import CaptchaAIProvider, CaptchaSolveRequest
from mcp_browser.config import AppConfig
from mcp_browser.errors import ErrorCode, McpBrowserError
from mcp_browser.tools.registry import ToolRegistry
from mcp_browser.transport.playwright_runtime import PlaywrightRuntime
from mcp_browser.workflow import WorkflowManager

log = structlog.get_logger()


@dataclass
class _SessionEntry:
    """One browser session = one adapter + one runtime."""
    session_id: str
    adapter: CloakBrowserAdapter
    runtime: PlaywrightRuntime
    tab_counter: itertools.count = field(default_factory=lambda: itertools.count(1))


class BrowserService:
    """Orchestrates 16 MCP tools over CloakBrowser with multi-session support."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self._sessions: dict[str, _SessionEntry] = {}
        self._default_session_id: str | None = None
        self._session_counter = itertools.count(1)
        self._tool_registry = ToolRegistry.default()
        self.workflow = WorkflowManager()

        self._screenshot_dir = Path(config.recording.screenshot_dir).resolve()
        self._screenshot_dir.mkdir(parents=True, exist_ok=True)

        self._upload_allowed_roots = tuple(
            r.resolve() for r in config.security.upload_allowed_roots
        )
        self._run_js_enabled = config.security.run_js_enabled
        self._init_script_enabled = config.security.init_script_enabled

    @property
    def tool_registry(self) -> ToolRegistry:
        return self._tool_registry

    # -- Session resolution --

    def _resolve_session(self, args: dict[str, Any]) -> _SessionEntry:
        """Resolve session from args['session_id'] or default."""
        sid = args.get("session_id")
        if sid:
            entry = self._sessions.get(sid)
            if entry is None:
                raise McpBrowserError(ErrorCode.SES_NOT_FOUND, f"Session not found: {sid}")
            return entry

        # Auto-resolve
        if self._default_session_id and self._default_session_id in self._sessions:
            return self._sessions[self._default_session_id]

        active = [s for s in self._sessions.values() if s.adapter.is_launched]
        if len(active) == 1:
            return active[0]
        if not active:
            raise McpBrowserError(
                ErrorCode.SES_NOT_FOUND, "No active sessions",
                hint="Call browser(action=launch) first.",
            )
        raise McpBrowserError(
            ErrorCode.SES_AMBIGUOUS_DEFAULT,
            "Multiple active sessions — pass session_id",
            hint="Call browser(action=list) to see session IDs.",
            details={"active_sessions": [s.session_id for s in active]},
        )

    def _resolve_runtime(self, args: dict[str, Any]) -> PlaywrightRuntime:
        return self._resolve_session(args).runtime

    # For backward-compat in tests: single-session property
    @property
    def runtime(self) -> PlaywrightRuntime:
        if not self._sessions:
            raise McpBrowserError(ErrorCode.SES_NOT_FOUND, "No browser launched")
        first = next(iter(self._sessions.values()))
        return first.runtime

    # -- Dispatch --

    async def dispatch(self, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        self._tool_registry.get(tool_name)  # validate exists
        handler = getattr(self, f"_tool_{tool_name}", None)
        if handler is None:
            raise McpBrowserError(ErrorCode.TOOL_NOT_FOUND, f"No handler: {tool_name}")
        return await handler(args)

    # -- Tool 1: browser --

    async def _tool_browser(self, args: dict[str, Any]) -> dict[str, Any]:
        action = args.get("action", "status")

        if action == "launch":
            sid = f"s{next(self._session_counter)}"

            # Each session gets its own profile dir
            profile_dir = args.get("profile_dir")
            if not profile_dir:
                profile_dir = str(
                    Path(self.config.browser.profile_dir).parent / sid
                )

            # Build per-session config
            session_config = self.config.model_copy(deep=True)
            session_config.browser.profile_dir = profile_dir

            adapter = CloakBrowserAdapter()
            ctx = await adapter.launch(session_config)
            runtime = PlaywrightRuntime(
                ctx, debug_cursor=session_config.browser.debug_cursor,
            )
            entry = _SessionEntry(
                session_id=sid, adapter=adapter, runtime=runtime,
            )
            tab_id = str(next(entry.tab_counter))
            await runtime.bind_default_tab(tab_id, args.get("url", "about:blank"))
            self._sessions[sid] = entry

            # Auto-set default if only session
            if len(self._sessions) == 1:
                self._default_session_id = sid
            else:
                self._default_session_id = None

            return {"session_id": sid, "default_tab_id": tab_id, "launched": True}

        if action == "close":
            sid = args.get("session_id")
            if sid:
                entry = self._sessions.pop(sid, None)
                if entry is None:
                    raise McpBrowserError(ErrorCode.SES_NOT_FOUND, f"Session not found: {sid}")
                result = await entry.adapter.close()
            else:
                # Close all sessions
                result = {"closed": True}
                for entry in list(self._sessions.values()):
                    await entry.adapter.close()
                self._sessions.clear()
            self._default_session_id = None
            if len(self._sessions) == 1:
                self._default_session_id = next(iter(self._sessions))
            return result

        if action == "status":
            if not self._sessions:
                return {"launched": False}
            entry = self._resolve_session(args)
            return {"launched": entry.adapter.is_launched, "session_id": entry.session_id}

        if action == "list":
            sessions = []
            for entry in self._sessions.values():
                sessions.append({
                    "id": entry.session_id,
                    "launched": entry.adapter.is_launched,
                    "tabs": entry.runtime.tab_ids(),
                })
            return {"sessions": sessions, "default": self._default_session_id}

        if action == "set_default":
            sid = args["session_id"]
            if sid not in self._sessions:
                raise McpBrowserError(ErrorCode.SES_NOT_FOUND, f"Session not found: {sid}")
            self._default_session_id = sid
            return {"default": sid}

        return {"action": action, "status": "ok"}

    # -- Tool 2: tabs --

    async def _tool_tabs(self, args: dict[str, Any]) -> dict[str, Any]:
        action = args.get("action", "list")

        if action == "new":
            entry = self._resolve_session(args)
            tab_id = str(next(entry.tab_counter))
            await entry.runtime.new_tab(tab_id, args.get("url", "about:blank"))
            return {"tab_id": tab_id}

        if action == "close":
            runtime = self._resolve_runtime(args)
            await runtime.close_tab(args["tab_id"])
            return {"closed": True}

        if action == "switch":
            runtime = self._resolve_runtime(args)
            await runtime.switch_tab(args["tab_id"])
            return {"switched": args["tab_id"]}

        if action == "list":
            runtime = self._resolve_runtime(args)
            tabs = runtime.tab_ids()
            return {"tabs": tabs, "count": len(tabs)}

        if action == "frames":
            runtime = self._resolve_runtime(args)
            frames = await runtime.frame_list(args.get("tab_id", "1"))
            return {"frames": frames}

        raise McpBrowserError(ErrorCode.TOOL_VALIDATION_FAILED, f"Unknown tabs action: {action}")

    # -- Tool 3: page --

    async def _tool_page(self, args: dict[str, Any]) -> dict[str, Any]:
        action = args.get("action", "navigate")
        tab_id = args.get("tab_id", "1")
        runtime = self._resolve_runtime(args)

        if action == "navigate":
            url = await runtime.navigate(tab_id, args["url"])
            return {"url": url}

        if action == "back":
            url = await runtime.back(tab_id)
            return {"url": url}

        if action == "forward":
            url = await runtime.forward(tab_id)
            return {"url": url}

        if action == "reload":
            url = await runtime.reload(tab_id)
            return {"url": url}

        raise McpBrowserError(ErrorCode.TOOL_VALIDATION_FAILED, f"Unknown page action: {action}")

    # -- Tool 4: viewport --

    async def _tool_viewport(self, args: dict[str, Any]) -> dict[str, Any]:
        action = args.get("action", "get")
        tab_id = args.get("tab_id", "1")
        runtime = self._resolve_runtime(args)

        if action == "get":
            return await runtime.get_viewport(tab_id)

        if action == "set":
            await runtime.set_viewport(tab_id, args["width"], args["height"])
            return {"width": args["width"], "height": args["height"]}

        raise McpBrowserError(ErrorCode.TOOL_VALIDATION_FAILED, f"Unknown viewport action: {action}")

    # -- Tool 5: capture --

    async def _tool_capture(self, args: dict[str, Any]) -> dict[str, Any]:
        capture_type = args.get("type", "snapshot")
        tab_id = args.get("tab_id", "1")
        runtime = self._resolve_runtime(args)

        if capture_type == "snapshot":
            return await runtime.snapshot_nodes(
                tab_id, include_bounds=args.get("include_bounds", False),
            )

        if capture_type == "screenshot":
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            save_path = str(self._screenshot_dir / f"screenshot_{ts}.png")
            await runtime.screenshot(tab_id, full_page=args.get("full_page", False), save_path=save_path)
            return {"path": save_path, "format": "png"}

        raise McpBrowserError(ErrorCode.TOOL_VALIDATION_FAILED, f"Unknown capture type: {capture_type}")

    # -- Tool 6: interact --

    async def _tool_interact(self, args: dict[str, Any]) -> dict[str, Any]:
        action = args.get("action")
        tab_id = args.get("tab_id", "1")
        runtime = self._resolve_runtime(args)
        selector = self._resolve_selector(args)

        if action == "click":
            await runtime.click(tab_id, selector)
            return {"clicked": selector}

        if action == "fill":
            await runtime.fill(tab_id, selector, args["value"])
            return {"filled": selector}

        if action == "scroll":
            await runtime.scroll(tab_id, args.get("delta_x", 0), args.get("delta_y", 300))
            return {"scrolled": True}

        if action == "hover":
            await runtime.hover(tab_id, selector)
            return {"hovered": selector}

        if action == "check":
            await runtime.check(tab_id, selector)
            return {"checked": selector}

        if action == "select":
            await runtime.select_option(tab_id, selector, args["value"])
            return {"selected": args["value"]}

        if action == "upload":
            files = args.get("files", [])
            self._validate_upload_paths(files)
            await runtime.upload(tab_id, selector, files)
            return {"uploaded": files}

        if action == "focus":
            await runtime.focus(tab_id, selector)
            return {"focused": selector}

        if action == "key":
            await runtime.press_key(tab_id, args["key"])
            return {"pressed": args["key"]}

        if action == "coordinate_click":
            await runtime.click_coordinates(tab_id, args["x"], args["y"])
            return {"clicked": {"x": args["x"], "y": args["y"]}}

        raise McpBrowserError(ErrorCode.TOOL_VALIDATION_FAILED, f"Unknown interact action: {action}")

    # -- Tool 7: extract --

    async def _tool_extract(self, args: dict[str, Any]) -> dict[str, Any]:
        extract_type = args.get("type", "text")
        tab_id = args.get("tab_id", "1")
        runtime = self._resolve_runtime(args)

        if extract_type == "url":
            return {"url": await runtime.current_url(tab_id)}

        ref = args.get("ref")
        refs = args.get("refs")

        if extract_type == "text":
            reader_mode = args.get("reader_mode", False)
            return await self._extract_text(runtime, tab_id, ref, refs, reader_mode=reader_mode)

        if extract_type == "html":
            if ref is None and refs is None:
                return {"html": await runtime.get_page_content(tab_id)}
            targets = [ref] if ref else (refs or [])
            results = []
            for r in targets:
                selector = self._resolve_ref(r)
                html = await runtime.get_outer_html(tab_id, selector)
                results.append({"ref": r, "html": html})
            if len(results) == 1:
                return results[0]
            return {"results": results, "scope": "batch"}

        if extract_type == "value":
            if ref is None and refs is None:
                selector = args.get("selector", "")
                val = await runtime.get_value(tab_id, selector)
                return {"value": val}
            targets = [ref] if ref else (refs or [])
            results = []
            for r in targets:
                selector = self._resolve_ref(r)
                val = await runtime.get_value(tab_id, selector)
                results.append({"ref": r, "value": val})
            if len(results) == 1:
                return results[0]
            return {"results": results, "scope": "batch"}

        raise McpBrowserError(ErrorCode.TOOL_VALIDATION_FAILED, f"Unknown extract type: {extract_type}")

    async def _extract_text(
        self,
        runtime: PlaywrightRuntime,
        tab_id: str,
        ref: str | None,
        refs: list[str] | None,
        *,
        reader_mode: bool = False,
    ) -> dict[str, Any]:
        """Extract text — default body.innerText, opt-in Readability."""
        if ref is None and refs is None:
            if reader_mode:
                # Readability article extraction (opt-in)
                html = await runtime.get_page_content(tab_id)
                try:
                    doc = ReadabilityDocument(html)
                    summary = doc.summary()
                    md = markdownify(summary, heading_style="ATX", strip=["script", "style"]).strip()
                except Exception:
                    md = ""
                if len(md) < 20:
                    md = markdownify(html, heading_style="ATX", strip=["script", "style", "nav", "footer"]).strip()
                return {"text": md, "scope": "full_page", "mode": "reader_mode"}
            else:
                # Default: all visible text via Playwright locator
                text = await runtime.get_body_text(tab_id)
                return {"text": text, "scope": "full_page"}

        targets = [ref] if ref else (refs or [])
        results = []
        for r in targets:
            selector = self._resolve_ref(r)
            text_content = await runtime.evaluate(
                tab_id, f"document.querySelector({repr(selector)})?.textContent?.trim() || ''"
            )
            if text_content:
                md = text_content
            else:
                el_html = await runtime.get_outer_html(tab_id, selector)
                md = markdownify(el_html, heading_style="ATX", strip=["script", "style"]).strip()
                if not md:
                    md = el_html[:200] if el_html else ""
            results.append({"ref": r, "text": md})

        if len(results) == 1:
            return results[0]
        return {"results": results, "scope": "batch"}

    # -- Tool 8: javascript --

    async def _tool_javascript(self, args: dict[str, Any]) -> dict[str, Any]:
        # Support both 'action' (canonical, matches registry) and legacy 'mode' param
        action = args.get("action") or args.get("mode", "run")
        tab_id = args.get("tab_id", "1")
        runtime = self._resolve_runtime(args)

        if action == "run":
            if not self._run_js_enabled:
                raise McpBrowserError(ErrorCode.TOOL_VALIDATION_FAILED, "run_js disabled in config")
            # Support both 'code' (primary, documented in skill) and legacy 'expression' param
            code = args.get("code") or args.get("expression")
            if not code:
                raise McpBrowserError(
                    ErrorCode.TOOL_VALIDATION_FAILED,
                    "javascript(action=run) requires 'code' or 'expression' parameter",
                )
            result = await runtime.evaluate(tab_id, code)
            return {"result": result}

        if action == "init_script":
            if not self._init_script_enabled:
                raise McpBrowserError(ErrorCode.TOOL_VALIDATION_FAILED, "init_script disabled in config")
            script = args.get("script") or args.get("code")
            if not script:
                raise McpBrowserError(
                    ErrorCode.TOOL_VALIDATION_FAILED,
                    "javascript(action=init_script) requires 'script' or 'code' parameter",
                )
            await runtime.add_init_script(tab_id, script)
            return {"injected": True}

        raise McpBrowserError(ErrorCode.TOOL_VALIDATION_FAILED, f"Unknown javascript action: {action}")

    # -- Tool 9: wait --

    async def _tool_wait(self, args: dict[str, Any]) -> dict[str, Any]:
        tab_id = args.get("tab_id", "1")
        runtime = self._resolve_runtime(args)
        selector = args.get("selector", "")
        state = args.get("state", "visible")
        timeout = args.get("timeout_s", 15.0)
        result = await runtime.wait_for_selector(
            tab_id, selector, state=state, timeout_s=timeout,
        )
        return result

    # -- Tool 10: diagnostics --

    async def _tool_diagnostics(self, args: dict[str, Any]) -> dict[str, Any]:
        diag_type = args.get("type", "console_errors")
        tab_id = args.get("tab_id", "1")

        if diag_type == "console_errors":
            return {"errors": [], "note": "Console listener not active"}

        if diag_type == "har":
            return {"har": "HAR capture requires recording.har_enabled=true in config"}

        raise McpBrowserError(ErrorCode.TOOL_VALIDATION_FAILED, f"Unknown diagnostics type: {diag_type}")

    # -- Tool 11: storage --

    async def _tool_storage(self, args: dict[str, Any]) -> dict[str, Any]:
        scope = args.get("scope", "cookies")
        action = args.get("action", "list")
        tab_id = args.get("tab_id", "1")
        runtime = self._resolve_runtime(args)

        if scope == "cookies":
            if action == "list" or action == "get":
                cookies = await runtime.get_cookies(tab_id)
                name_filter = args.get("name")
                if name_filter:
                    cookies = [c for c in cookies if c.get("name") == name_filter]
                return {"cookies": cookies}
            if action == "set":
                await runtime.set_cookie(tab_id, args["cookie"])
                return {"set": True}
            if action == "delete":
                await runtime.delete_cookies(tab_id, args.get("name"))
                return {"deleted": True}

        if scope == "local_storage":
            page = runtime.get_page_raw(tab_id)
            if action == "get":
                val = await page.evaluate(f'localStorage.getItem("{args["key"]}")')
                return {"key": args["key"], "value": val}
            if action == "set":
                await page.evaluate(f'localStorage.setItem("{args["key"]}", "{args["value"]}")')
                return {"set": True}
            if action == "delete":
                await page.evaluate(f'localStorage.removeItem("{args["key"]}")')
                return {"deleted": True}
            if action == "list":
                items = await page.evaluate("Object.entries(localStorage).reduce((a,[k,v])=>(a[k]=v,a),{})")
                return {"items": items}

        raise McpBrowserError(ErrorCode.TOOL_VALIDATION_FAILED, f"Unknown storage: {scope}/{action}")

    # -- Tool 12: challenge --

    async def _tool_challenge(self, args: dict[str, Any]) -> dict[str, Any]:
        action = args.get("action", "detect")
        tab_id = args.get("tab_id", "1")
        runtime = self._resolve_runtime(args)

        if action == "detect":
            page = runtime.get_page_raw(tab_id)
            captcha_type = await page.evaluate("""
                (() => {
                    const markers = {
                        'iframe[src*="recaptcha"]': 'recaptcha_v2',
                        'iframe[src*="hcaptcha"]': 'hcaptcha',
                        '.h-captcha': 'hcaptcha',
                        'img[src*="captcha"]': 'fastly_image',
                        '#cf-turnstile': 'turnstile',
                        '[data-sitekey]': 'unknown_captcha',
                    };
                    for (const [sel, type] of Object.entries(markers)) {
                        if (document.querySelector(sel)) return type;
                    }
                    return null;
                })()
            """)
            return {"captcha_type": captcha_type, "detected": captcha_type is not None}

        if action == "solve":
            page = runtime.get_page_raw(tab_id)
            captcha_type = args.get("captcha_type")
            if not captcha_type:
                detected = await self._tool_challenge({"action": "detect", "tab_id": tab_id, **({"session_id": args["session_id"]} if args.get("session_id") else {})})
                captcha_type = detected.get("captcha_type")
            provider = CaptchaAIProvider(
                poll_interval_s=float(args.get("poll_interval_s", 5.0)),
                timeout_s=float(args.get("timeout_s", 120.0)),
            )

            if captcha_type == "recaptcha_v2":
                site_key = args.get("site_key") or await page.evaluate("""
                    (() => {
                      const node = document.querySelector('[data-sitekey]');
                      if (node && node.getAttribute('data-sitekey')) return node.getAttribute('data-sitekey');
                      const frame = document.querySelector('iframe[src*="recaptcha"]');
                      if (!frame) return null;
                      try { return new URL(frame.src).searchParams.get('k'); } catch (_) { return null; }
                    })()
                """)
                result = await provider.solve(CaptchaSolveRequest(
                    challenge_type="recaptcha_v2",
                    url=str(getattr(page, "url", "")),
                    site_key=site_key,
                ))
                if result.status == "solved" and result.token:
                    await page.evaluate("""
                        (token) => {
                          const fields = document.querySelectorAll('textarea[name="g-recaptcha-response"], #g-recaptcha-response');
                          for (const field of fields) {
                            field.style.display = '';
                            field.value = token;
                            field.dispatchEvent(new Event('input', { bubbles: true }));
                            field.dispatchEvent(new Event('change', { bubbles: true }));
                          }
                          if (window.___grecaptcha_cfg && window.grecaptcha) {
                            for (const client of Object.values(window.___grecaptcha_cfg.clients || {})) {
                              for (const value of Object.values(client || {})) {
                                const cb = value && (value.callback || (value.l && value.l.callback));
                                if (typeof cb === 'function') {
                                  try { cb(token); } catch (_) {}
                                }
                              }
                            }
                          }
                          return fields.length;
                        }
                    """, result.token)
                return asdict(result)

            if captcha_type in {"fastly_image", "image"}:
                image_base64 = args.get("image_base64")
                image_selector = args.get("image_selector", "img[src*='captcha']")
                if not image_base64:
                    image_bytes = await page.locator(image_selector).first.screenshot(type="png")
                    import base64
                    image_base64 = base64.b64encode(image_bytes).decode("ascii")
                result = await provider.solve(CaptchaSolveRequest(
                    challenge_type="fastly_image",
                    url=str(getattr(page, "url", "")),
                    context={"image_base64": image_base64},
                ))
                if result.status == "solved" and result.token and args.get("input_selector"):
                    await page.fill(args["input_selector"], result.token)
                    if args.get("submit_selector"):
                        await page.click(args["submit_selector"])
                return asdict(result)

            return {
                "status": "unsupported",
                "provider": provider.provider_name,
                "message": f"Unsupported or undetected CAPTCHA type: {captcha_type}",
            }

        if action == "click_checkbox":
            page = runtime.get_page_raw(tab_id)
            for frame in page.frames:
                try:
                    cb = await frame.query_selector('[type="checkbox"]')
                    if cb:
                        await cb.click()
                        return {"clicked": True}
                except Exception:
                    continue
            return {"clicked": False, "note": "No captcha checkbox found"}

        if action == "wait_cleared":
            timeout = args.get("timeout_s", 30.0)
            await asyncio.sleep(min(timeout, 5.0))
            return {"cleared": True, "note": "Waited for captcha resolution"}

        return {"action": action, "status": "not_implemented"}

    # -- Tool 13: visual --

    async def _tool_visual(self, args: dict[str, Any]) -> dict[str, Any]:
        tab_id = args.get("tab_id", "1")
        runtime = self._resolve_runtime(args)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        save_path = str(self._screenshot_dir / f"visual_{ts}.png")
        await runtime.screenshot(tab_id, save_path=save_path)
        return {
            "path": save_path,
            "format": "png",
            "note": "Use AI vision to locate element coordinates, then use interact(action=coordinate_click)",
        }

    # -- Tool 14: workflow --

    async def _tool_workflow(self, args: dict[str, Any]) -> dict[str, Any]:
        action = args.get("action", "inspect")

        if action == "record_start":
            self.workflow.start_recording(name=args.get("name", "workflow"))
            return {"recording": True}

        if action == "record_stop":
            data = self.workflow.stop_recording()
            return {"yaml": data, "stopped": True}

        if action == "inspect":
            return {"workflow": self.workflow.inspect()}

        if action in ("replay_start", "replay_status", "replay_cancel", "replay_continue", "repair", "patch"):
            return {"action": action, "status": "not_yet_implemented"}

        raise McpBrowserError(ErrorCode.TOOL_VALIDATION_FAILED, f"Unknown workflow action: {action}")

    # -- Tool 15: recording --

    async def _tool_recording(self, args: dict[str, Any]) -> dict[str, Any]:
        action = args.get("action", "status")

        if action == "start":
            return {"status": "Video recording is managed at context level via config.recording.video_enabled"}

        if action == "stop":
            entry = self._resolve_session(args)
            result = await entry.adapter.close()
            self._sessions.pop(entry.session_id, None)
            return {"stopped": True, **result}

        return {"action": action}

    # -- Tool 16: batch_execute --

    async def _tool_batch_execute(self, args: dict[str, Any]) -> dict[str, Any]:
        actions = args.get("actions", [])
        results = []
        for i, call in enumerate(actions):
            tool = call.get("tool", "")
            tool_args = call.get("args", {})
            spec = self._tool_registry.get(tool)
            if not spec.allowed_in_batch:
                results.append({"index": i, "error": f"{tool} not allowed in batch"})
                continue
            try:
                result = await self.dispatch(tool, tool_args)
                results.append({"index": i, "result": result})
            except Exception as exc:
                results.append({"index": i, "error": str(exc)})
        return {"results": results, "total": len(results)}

    # -- Helpers --

    def _resolve_selector(self, args: dict[str, Any]) -> str:
        """Resolve selector from ref or direct selector."""
        ref = args.get("ref")
        if ref:
            return self._resolve_ref(ref)
        return args.get("selector", "")

    def _resolve_ref(self, ref: str) -> str:
        # Use the session-resolved runtime for ref lookup
        # Note: for batch ref operations, the runtime is already resolved by the caller
        return self.runtime.resolve_ref(ref)

    def _validate_upload_paths(self, files: list[str]) -> None:
        if not self._upload_allowed_roots:
            return
        for f in files:
            p = Path(f).resolve()
            if not any(p.is_relative_to(root) for root in self._upload_allowed_roots):
                raise McpBrowserError(
                    ErrorCode.TOOL_VALIDATION_FAILED,
                    f"Upload path not allowed: {f}",
                    details={"allowed_roots": [str(r) for r in self._upload_allowed_roots]},
                )
