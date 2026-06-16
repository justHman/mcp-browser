"""Playwright runtime - MCP-facing bridge over a CloakBrowser context.

All browser interaction methods live here. CloakBrowser's humanize layer
patches page.click/fill/hover etc. so calling page.X() is automatically
human-like.
"""

from __future__ import annotations

import asyncio
import base64
import random
from typing import Any

import structlog

from mcp_browser.errors import ErrorCode, McpBrowserError

log = structlog.get_logger()


class PlaywrightRuntime:
    """Thin wrapper over a Playwright BrowserContext from CloakBrowser."""

    def __init__(self, context: Any, *, debug_cursor: bool = False) -> None:
        self.context = context
        self.debug_cursor = debug_cursor
        self._pages: dict[str, Any] = {}
        self._ref_map: dict[str, str] = {}  # @eN -> selector
        self._unbound_pages: list[Any] = list(getattr(context, "pages", []) or [])

    # -- Tab Management --

    async def bind_default_tab(self, tab_id: str, url: str) -> None:
        page = self._unbound_pages.pop(0) if self._unbound_pages else await self.context.new_page()
        self._pages[tab_id] = page
        if url and url != "about:blank":
            await page.goto(url, wait_until="domcontentloaded")
        await self._ensure_debug_cursor(tab_id)

    async def new_tab(self, tab_id: str, url: str) -> None:
        page = await self.context.new_page()
        self._pages[tab_id] = page
        if url and url != "about:blank":
            await page.goto(url, wait_until="domcontentloaded")
        await self._ensure_debug_cursor(tab_id)

    async def close_tab(self, tab_id: str) -> None:
        page = self._pages.pop(tab_id, None)
        if page is not None:
            await page.close()

    async def switch_tab(self, tab_id: str) -> None:
        page = self._page(tab_id)
        bring_to_front = getattr(page, "bring_to_front", None)
        if bring_to_front is not None:
            await bring_to_front()

    async def close(self) -> None:
        await self.context.close()

    def tab_ids(self) -> list[str]:
        return list(self._pages.keys())

    # -- Navigation --

    async def navigate(self, tab_id: str, url: str) -> str:
        page = self._page(tab_id)
        await page.goto(url, wait_until="domcontentloaded")
        await self._ensure_debug_cursor(tab_id)
        return str(getattr(page, "url", url))

    async def current_url(self, tab_id: str) -> str:
        return str(getattr(self._page(tab_id), "url", ""))

    async def title(self, tab_id: str) -> str:
        return str(await self._page(tab_id).title())

    async def reload(self, tab_id: str) -> str:
        page = self._page(tab_id)
        await page.reload(wait_until="domcontentloaded")
        await self._ensure_debug_cursor(tab_id)
        return str(getattr(page, "url", ""))

    async def back(self, tab_id: str) -> str:
        page = self._page(tab_id)
        try:
            await page.go_back(wait_until="domcontentloaded")
        except Exception:
            pass
        await self._ensure_debug_cursor(tab_id)
        return str(getattr(page, "url", ""))

    async def forward(self, tab_id: str) -> str:
        page = self._page(tab_id)
        try:
            await page.go_forward(wait_until="domcontentloaded")
        except Exception:
            pass
        await self._ensure_debug_cursor(tab_id)
        return str(getattr(page, "url", ""))

    # -- Capture --

    async def snapshot_nodes(self, tab_id: str, *, include_bounds: bool = False) -> dict[str, Any]:
        """Capture interactive elements as compact @eN-referenced JSON."""
        page = self._page(tab_id)
        raw_nodes = await page.evaluate(_SNAPSHOT_JS)
        if not isinstance(raw_nodes, list):
            raw_nodes = []

        # Assign @eN refs and build ref→selector map
        self._ref_map.clear()
        nodes = []
        for i, node in enumerate(raw_nodes):
            ref = f"@e{i}"
            self._ref_map[ref] = node.get("selector", "")
            entry: dict[str, Any] = {
                "ref": ref,
                "role": node.get("role", ""),
                "name": node.get("name", "")[:80],
                "selector": node.get("selector", ""),
            }
            if node.get("value") is not None:
                entry["value"] = node["value"]
            if node.get("checked") is not None:
                entry["checked"] = node["checked"]
            if include_bounds and node.get("bounds"):
                entry["bounds"] = node["bounds"]
            nodes.append(entry)

        url = str(getattr(page, "url", ""))
        title_text = await page.title()
        captcha = raw_nodes[0].get("__captcha") if raw_nodes else None

        in_viewport = sum(1 for n in raw_nodes if n.get("in_viewport", False))
        return {
            "url": url,
            "title": title_text,
            "nodes": nodes,
            "captcha": captcha,
            "meta": {
                "total": len(nodes),
                "truncated": len(raw_nodes) > 80,
                "in_viewport": in_viewport,
            },
        }

    async def screenshot(self, tab_id: str, *, full_page: bool = False, save_path: str | None = None) -> str:
        """Take screenshot. If save_path provided, save to file and return path. Otherwise return base64."""
        page = self._page(tab_id)
        if save_path:
            await page.screenshot(type="png", full_page=full_page, path=save_path)
            return save_path
        img_bytes = await page.screenshot(type="png", full_page=full_page)
        return base64.b64encode(img_bytes).decode("utf-8")

    async def get_body_text(self, tab_id: str) -> str:
        """All visible text on page via native Playwright locator."""
        page = self._page(tab_id)
        return await page.locator("body").inner_text()


    # -- Extraction --

    async def get_inner_html(self, tab_id: str, selector: str) -> str:
        page = self._page(tab_id)
        el = await page.query_selector(selector)
        if el is None:
            raise McpBrowserError(ErrorCode.ELEMENT_NOT_FOUND, f"Element not found: {selector}")
        return await el.inner_html()

    async def get_outer_html(self, tab_id: str, selector: str) -> str:
        page = self._page(tab_id)
        el = await page.query_selector(selector)
        if el is None:
            raise McpBrowserError(ErrorCode.ELEMENT_NOT_FOUND, f"Element not found: {selector}")
        return await el.evaluate("e => e.outerHTML")

    async def get_inner_text(self, tab_id: str, selector: str) -> str:
        page = self._page(tab_id)
        el = await page.query_selector(selector)
        if el is None:
            raise McpBrowserError(ErrorCode.ELEMENT_NOT_FOUND, f"Element not found: {selector}")
        return await el.inner_text()

    async def get_value(self, tab_id: str, selector: str) -> str:
        page = self._page(tab_id)
        el = await page.query_selector(selector)
        if el is None:
            raise McpBrowserError(ErrorCode.ELEMENT_NOT_FOUND, f"Element not found: {selector}")
        return await el.input_value()

    async def get_page_content(self, tab_id: str) -> str:
        """Return full page HTML."""
        return await self._page(tab_id).content()

    # -- Interaction (CloakBrowser humanize patches these automatically) --

    async def click(self, tab_id: str, selector: str) -> bool:
        page = self._page(tab_id)
        await self._ensure_debug_cursor(tab_id)
        await page.click(selector)
        return True

    async def fill(self, tab_id: str, selector: str, value: str) -> None:
        page = self._page(tab_id)
        await self._ensure_debug_cursor(tab_id)
        await page.fill(selector, value)

    async def hover(self, tab_id: str, selector: str) -> None:
        page = self._page(tab_id)
        await self._ensure_debug_cursor(tab_id)
        await page.hover(selector)

    async def check(self, tab_id: str, selector: str) -> None:
        page = self._page(tab_id)
        await self._ensure_debug_cursor(tab_id)
        await page.check(selector)

    async def select_option(self, tab_id: str, selector: str, value: str) -> None:
        """Hover → pause → select (humanize gap for non-patched method)."""
        page = self._page(tab_id)
        await self._ensure_debug_cursor(tab_id)
        await page.hover(selector)
        await asyncio.sleep(random.uniform(0.5, 1.0))
        try:
            option_sel = f"{selector} option[value='{value}'], {selector} option:has-text('{value}')"
            await page.click(option_sel, timeout=2000)
        except Exception:
            await page.select_option(selector, value)

    async def upload(self, tab_id: str, selector: str, files: list[str]) -> None:
        """Hover → pause → set_input_files (humanize gap for non-patched method)."""
        page = self._page(tab_id)
        await self._ensure_debug_cursor(tab_id)
        await page.hover(selector)
        await asyncio.sleep(random.uniform(0.3, 0.6))
        await page.set_input_files(selector, files)

    async def focus(self, tab_id: str, selector: str) -> None:
        """Hover → focus (humanize gap for non-patched method)."""
        page = self._page(tab_id)
        await self._ensure_debug_cursor(tab_id)
        await page.hover(selector)
        await page.focus(selector)

    async def press_key(self, tab_id: str, key: str) -> None:
        await self._page(tab_id).keyboard.press(key)

    async def click_coordinates(self, tab_id: str, x: int, y: int) -> None:
        page = self._page(tab_id)
        await self._ensure_debug_cursor(tab_id)
        await page.mouse.click(x, y)

    async def scroll(self, tab_id: str, delta_x: int, delta_y: int) -> None:
        await self._page(tab_id).mouse.wheel(delta_x, delta_y)

    # -- JavaScript --

    async def evaluate(self, tab_id: str, expression: str, args: Any = None) -> Any:
        return await self._page(tab_id).evaluate(expression, args)

    async def add_init_script(self, tab_id: str, script: str) -> None:
        await self.context.add_init_script(script)

    # -- Wait --

    async def wait_for_selector(
        self, tab_id: str, selector: str, *, state: str = "visible", timeout_s: float = 15.0,
    ) -> dict[str, Any]:
        page = self._page(tab_id)
        try:
            handle = await page.wait_for_selector(
                selector, state=state, timeout=max(0.0, timeout_s) * 1000,
            )
        except Exception as exc:
            raise McpBrowserError(
                ErrorCode.CDP_TIMEOUT,
                "Selector did not appear before timeout",
                details={"selector": selector, "timeout_s": timeout_s, "error": str(exc)},
            ) from exc
        if handle is None:
            raise McpBrowserError(
                ErrorCode.CDP_TIMEOUT, "Selector not found", details={"selector": selector},
            )
        return {"selector": selector, "found": True}

    # -- Storage --

    async def get_cookies(self, tab_id: str) -> list[dict]:
        return await self.context.cookies()

    async def set_cookie(self, tab_id: str, cookie: dict) -> None:
        await self.context.add_cookies([cookie])

    async def delete_cookies(self, tab_id: str, name: str | None = None) -> None:
        await self.context.clear_cookies(name=name)

    # -- Viewport --

    async def get_viewport(self, tab_id: str) -> dict[str, int]:
        page = self._page(tab_id)
        vs = page.viewport_size
        return {"width": vs["width"], "height": vs["height"]} if vs else {"width": 0, "height": 0}

    async def set_viewport(self, tab_id: str, width: int, height: int) -> None:
        await self._page(tab_id).set_viewport_size({"width": width, "height": height})

    # -- Frames --

    async def frame_list(self, tab_id: str) -> list[dict[str, str]]:
        page = self._page(tab_id)
        return [
            {"name": f.name or "", "url": f.url}
            for f in page.frames
        ]

    # -- Ref Resolution --

    def resolve_ref(self, ref: str) -> str:
        """Resolve @eN ref to CSS selector."""
        sel = self._ref_map.get(ref)
        if sel is None:
            raise McpBrowserError(
                ErrorCode.ELEMENT_NOT_FOUND,
                f"Unknown ref: {ref}. Run capture(type=snapshot) first.",
            )
        return sel

    # -- Internal --

    def _page(self, tab_id: str) -> Any:
        try:
            return self._pages[tab_id]
        except KeyError as exc:
            raise McpBrowserError(
                ErrorCode.TAB_NOT_FOUND,
                "Tab not found",
                details={"tab_id": tab_id, "known_tabs": list(self._pages)},
            ) from exc

    def get_page_raw(self, tab_id: str) -> Any:
        """Get raw Playwright page object (for diagnostics/storage)."""
        return self._page(tab_id)

    async def _ensure_debug_cursor(self, tab_id: str) -> None:
        if not self.debug_cursor:
            return
        page = self._page(tab_id)
        try:
            await page.evaluate(_INSTALL_DEBUG_CURSOR_JS)
        except Exception:
            return


# -- JavaScript Constants --

_INSTALL_DEBUG_CURSOR_JS = r"""
(() => {
  const cursorId = "__mcp_browser_debug_cursor";
  const styleId = "__mcp_browser_debug_cursor_style";
  if (!document.getElementById(styleId)) {
    const style = document.createElement("style");
    style.id = styleId;
    style.textContent = `
      #${cursorId} {
        position: fixed; left: 0; top: 0;
        width: 22px; height: 22px;
        border: 3px solid #ff3b30; border-radius: 999px;
        background: rgba(255, 59, 48, 0.18);
        box-shadow: 0 0 0 4px rgba(255,255,255,0.95), 0 0 18px rgba(255,59,48,0.75);
        pointer-events: none; z-index: 2147483647;
        transform: translate(24px, 24px); opacity: 0;
        transition: opacity 120ms linear;
      }
      #${cursorId}::after {
        content: ""; position: absolute;
        left: 8px; top: 8px; width: 4px; height: 4px;
        border-radius: 999px; background: #ff3b30;
      }
    `;
    (document.head || document.documentElement).appendChild(style);
  }
  let cursor = document.getElementById(cursorId);
  if (!cursor) {
    cursor = document.createElement("div");
    cursor.id = cursorId;
    cursor.setAttribute("aria-hidden", "true");
    (document.body || document.documentElement).appendChild(cursor);
  }
  window.__mcpBrowserDebugCursor = window.__mcpBrowserDebugCursor || { x: 24, y: 24, visible: false };
  const state = window.__mcpBrowserDebugCursor;
  const setCursor = (x, y, visible = true) => {
    state.x = x; state.y = y; state.visible = Boolean(visible);
    cursor.style.transform = `translate(${Math.round(x - 11)}px, ${Math.round(y - 11)}px)`;
    cursor.style.opacity = state.visible ? "1" : "0";
  };
  setCursor(state.x, state.y, state.visible);
  if (!window.__mcpBrowserDebugCursorListenerInstalled) {
    window.__mcpBrowserDebugCursorListenerInstalled = true;
    document.addEventListener("mousemove", (event) => {
      setCursor(event.clientX, event.clientY, true);
    }, true);
  }
  return true;
})()
"""

_SNAPSHOT_JS = r"""
(() => {
  const pickRole = (el) => {
    if (el.getAttribute("role")) return el.getAttribute("role");
    const tag = el.tagName.toLowerCase();
    if (tag === "input") {
      const type = (el.getAttribute("type") || "text").toLowerCase();
      if (type === "checkbox") return "checkbox";
      if (type === "radio") return "radio";
      if (type === "file") return "file";
      if (type === "hidden") return "hidden";
      return "textbox";
    }
    if (tag === "textarea") return "textbox";
    if (tag === "button") return "button";
    if (tag === "a") return "link";
    if (tag === "select") return "combobox";
    return tag;
  };

  const cssEscape = (v) => (window.CSS && CSS.escape) ? CSS.escape(v) : String(v).replace(/["\\]/g, "\\$&");

  const selectorFor = (el) => {
    if (el.id) return `#${cssEscape(el.id)}`;
    const tag = el.tagName.toLowerCase();
    const name = el.getAttribute("name");
    if (name) return `${tag}[name="${cssEscape(name)}"]`;
    const aria = el.getAttribute("aria-label");
    if (aria) return `${tag}[aria-label="${cssEscape(aria)}"]`;
    let current = el;
    const parts = [];
    while (current && current.nodeType === Node.ELEMENT_NODE && parts.length < 5) {
      const ct = current.tagName.toLowerCase();
      const parent = current.parentElement;
      if (!parent) { parts.unshift(ct); break; }
      const siblings = [...parent.children].filter(s => s.tagName === current.tagName);
      parts.unshift(`${ct}:nth-of-type(${siblings.indexOf(current) + 1})`);
      current = parent;
    }
    return parts.join(" > ");
  };

  // Only interactive elements - no h1/h2/h3/p
  const candidates = [
    ...document.querySelectorAll(
      'input, textarea, button, a, select, [role="button"], [contenteditable="true"]'
    )
  ];

  // Viewport-priority sorting
  const vh = window.innerHeight;
  const scored = candidates.map(el => {
    const rect = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    const isHidden = el.type === "hidden";
    const visible = isHidden || (rect.width > 0 && rect.height > 0 && style.visibility !== "hidden" && style.display !== "none");
    const inVp = rect.top >= 0 && rect.bottom <= vh;
    return { el, rect, visible, inVp, isHidden };
  }).filter(s => s.visible);

  // Sort: in-viewport first, then by document position
  scored.sort((a, b) => {
    if (a.inVp !== b.inVp) return a.inVp ? -1 : 1;
    return a.rect.top - b.rect.top;
  });

  // Captcha detection
  const captchaMarkers = [
    'iframe[src*="recaptcha"]', 'iframe[src*="hcaptcha"]',
    '.h-captcha', '#cf-turnstile', '[data-sitekey]'
  ];
  let captcha = null;
  for (const m of captchaMarkers) {
    if (document.querySelector(m)) {
      captcha = m.includes("recaptcha") ? "recaptcha" :
                m.includes("hcaptcha") ? "hcaptcha" :
                m.includes("turnstile") ? "turnstile" : "unknown";
      break;
    }
  }

  const result = scored.slice(0, 80).map(s => {
    const el = s.el;
    const role = pickRole(el);
    const name = el.getAttribute("aria-label") ||
      el.getAttribute("placeholder") ||
      el.getAttribute("name") ||
      (el.innerText || "").trim().slice(0, 80) ||
      el.value ||
      el.tagName.toLowerCase();
    return {
      role,
      name: String(name).trim().slice(0, 80),
      value: "value" in el ? String(el.value || "") : null,
      checked: "checked" in el ? Boolean(el.checked) : null,
      selector: selectorFor(el),
      in_viewport: s.inVp,
      bounds: {
        x: Math.round(s.rect.x), y: Math.round(s.rect.y),
        w: Math.round(s.rect.width), h: Math.round(s.rect.height)
      }
    };
  });

  // Inject captcha as metadata on first node
  if (result.length > 0) {
    result[0].__captcha = captcha;
  } else {
    result.push({ __captcha: captcha });
  }

  return result;
})()
"""
