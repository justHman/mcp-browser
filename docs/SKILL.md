---
name: mcp-browser
description: Use the local mcp-browser MCP server for browser automation with Chrome-family adapters, persistent profiles, multiple sessions, multiple tabs, and Windows-safe paths.
---

# MCP Browser Agent Guide

## Rule

Use the `mcp-browser` MCP server as the browser-control surface. Do not replace
it with ad hoc browser automation unless the MCP server is unavailable and the
user explicitly approves a fallback.

## Config First

Before launching a browser, read:

```text
mcp_browser_super_plan/configs/launch.yml
```

Treat it as a portable template. Resolve `${...}` placeholders from the current
machine, environment variables, user request, or repo location before calling
MCP tools. Use `active_profile` unless the user asks for another profile.

Useful launch profiles in the template:

```text
cloak_default      -> production CloakBrowser, humanize default, no debug overlay
cloak_careful      -> slower CloakBrowser, humanize careful, no debug overlay
cloak_debug        -> visual debug only; red cursor follows real mouse events
cloak_speed        -> fastest CloakBrowser, no humanized pointer/typing behavior
chromium_profile   -> existing Chrome-family profile through Chromium/CDP
extension_profile  -> existing Chrome-family profile with the unpacked extension loaded
```

Example workflow templates live in:

```text
mcp_browser_super_plan/workflows/
```

Use a workflow file only when it matches the user task. Otherwise call the MCP
tools directly using the same pattern. Workflow files are agent runbooks, not
raw `workflow_replay_start` payloads, because they may contain dynamic refs
that must be resolved from prior MCP results.

## 16 Tools

```
browser       Launch, close, status, list, set_default — multi-session (s1, s2, ...)
tabs          New, close, switch, list tabs
page          Navigate, back, forward, reload
viewport      Get/set viewport dimensions
capture       Snapshot (interactive @eN refs) / screenshot (→ file path)
interact      Click, fill, hover, check, select, key, scroll, focus, upload, coordinate_click
extract       Text (innerText default, reader_mode opt-in), HTML, value, URL
javascript    Run JS (action=run, code=...) or inject init script (action=init_script, script=...)
wait          Wait for selector with state + timeout
diagnostics   Console errors, HAR data
storage       Cookies + localStorage (get/set/list/delete)
challenge     Detect/click captchas (reCAPTCHA, Turnstile, hCaptcha)
visual        Find element via screenshot (→ file path)
workflow      Record/replay/inspect/repair interaction sequences
recording     Video recording (context-level, ffmpeg required)
batch_execute Sequential multi-tool dispatch

All tools accept optional session_id (auto-resolves when only 1 session).
```

Full tool reference: `docs/tools_reference.md`

## Execution Pattern

```text
browser(action=launch)                       # → session_id: "s1", default_tab_id: "1"
→ page(action=navigate, url=...)
→ capture(action=snapshot)                   # get @eN refs  [action OR type param]
→ interact(action=click, ref=@e5)            # click by ref
→ extract(action=text)                       # body.innerText  [action OR type param]
→ extract(action=text, reader_mode=true)     # Readability article (opt-in)
→ javascript(action=run, code="...")         # run JS, returns {result}
→ capture(action=screenshot)                 # → {path: ".../screenshot.png"}
→ browser(action=close)
```

Always use `capture(action=snapshot)` first to get interactive element refs.
Then use `@eN` refs for `interact`, `extract`, and `wait` operations.

## MCP-Only Execution

Use browser tools from `mcp-browser` directly:

```text
browser(action=launch) -> wait(action=selector) -> interact(action=fill/click/key) -> capture(action=snapshot) -> browser(action=close)
```

Do not drive the browser with local Playwright/Selenium scripts when the MCP
server is available. Scripts under `.runtime/` are debugging aids only and are
not the primary workflow contract.

Prefer the grouped public tools:

```text
browser, tabs, page, viewport, capture, interact, extract, javascript, wait,
diagnostics, storage, challenge, visual, workflow, batch_execute, recording
```

Legacy names such as `browser_launch`, `snapshot`, `fill`, and
`wait_for_selector` may still work internally for older workflow drafts, but
new instructions should use the grouped tools with an explicit `action`.

Use `capture` with `action="snapshot"` first. The default snapshot schema is
`llm-v1`: viewport-only, interactive-first, and no `bounds` or `selector`
noise. Request `schema="full"` only when repairing a selector, debugging
coordinates, or inspecting HTML.

## javascript Tool

Use `action` + `code` params (canonical):

```json
{ "action": "run", "code": "document.title" }
{ "action": "run", "code": "Array.from(document.querySelectorAll('a')).map(a => a.href)" }
{ "action": "run", "code": "JSON.stringify({url: location.href, title: document.title})" }
{ "action": "init_script", "script": "window.__injected = true;" }
```

> **Aliases accepted (backward-compat):** `mode` = `action`, `expression` = `code`.
> The old call `{ "mode": "run", "expression": "..." }` still works but is deprecated.

Use `batch_execute` only for small realtime batches such as
`fill + click`, `click + capture`, or `page.navigate + capture`. Do not encode
an end-to-end workflow into a JSON batch.

## Extract Modes

| Ref    | type=text (default)           | type=text (reader_mode=true) | type=html      | type=value     |
|--------|-------------------------------|------------------------------|----------------|----------------|
| null   | body.innerText (all text)     | Readability article MD       | Full page HTML | By selector    |
| single | Element textContent           | —                            | outerHTML      | input_value    |
| batch  | Per-element textContent       | —                            | Per-element    | Per-element    |

Default text extraction (`body.innerText`) returns ALL visible text — nothing stripped.
`reader_mode=true` is opt-in for article-focused extraction.
Screenshot returns `{path, format}` — saved as PNG file, no base64.

## CLI

```powershell
uv run mcp-browser serve                  # Start MCP server (stdio)
uv run mcp-browser serve --transport sse  # SSE transport
uv run mcp-browser tools                  # List all 16 tools
uv run mcp-browser config                 # Show active config
uv run mcp-browser setup all              # Configure all clients
uv run mcp-browser doctor                 # Health check
```

## MCP Client Setup

### Antigravity (`~/.gemini/antigravity/mcp_config.json`)

```json
{
  "mcpServers": {
    "mcp-browser": {
      "command": "<PROJECT_ROOT>/.venv/Scripts/python.exe",
      "args": ["-m", "mcp_browser", "serve"],
      "env": {
        "PYTHONUTF8": "1",
        "PYTHONPATH": "<PROJECT_ROOT>/src"
      }
    }
  }
}
```

### Codex (`~/.codex/config.toml`)

```toml
[mcp_servers.mcp-browser]
command = "<PROJECT_ROOT>/.venv/Scripts/python.exe"
type = "stdio"
enabled = true
args = ["-m", "mcp_browser", "serve"]

[mcp_servers.mcp-browser.env]
PYTHONUTF8 = "1"
PYTHONPATH = "<PROJECT_ROOT>/src"
```

### VSCode (`../.vscode/mcp.json`)

```json
{
  "servers": {
    "mcp-browser": {
      "type": "stdio",
      "command": "<PROJECT_ROOT>/.venv/Scripts/python.exe",
      "args": ["-m", "mcp_browser", "serve"],
      "env": {
        "PYTHONUTF8": "1",
        "PYTHONPATH": "<PROJECT_ROOT>/src"
      }
    }
  }
}
```

Replace `<PROJECT_ROOT>` with absolute path to `mcp_browser_super_plan`.
Or run: `uv run mcp-browser setup all`

## Adapter Selection

Prefer selecting adapters from `configs/launch.yml`.

Chromium/CDP example:

```json
{
  "adapter": "chromium",
  "executable_path": "<CHROME_EXECUTABLE_PATH>",
  "profile_dir": "<CHROME_USER_DATA_DIR>",
  "extra_args": ["--profile-directory=<CHROME_PROFILE_NAME>"],
  "remote_debugging_port": 9222
}
```

CloakBrowser example:

```json
{
  "adapter": "cloakbrowser",
  "profile_dir": "<PROJECT_ROOT>/.runtime/profiles/cloak-default",
  "headless": false,
  "humanize": true,
  "human_preset": "default",
  "debug_cursor": false,
  "locale": "<BROWSER_LOCALE>",
  "timezone": "<BROWSER_TIMEZONE>"
}
```

Extension/CDP example:

```json
{
  "adapter": "extension",
  "executable_path": "<CHROME_EXECUTABLE_PATH>",
  "profile_dir": "<CHROME_USER_DATA_DIR>",
  "extra_args": ["--profile-directory=<CHROME_PROFILE_NAME>"],
  "extension_path": "<PROJECT_ROOT>/extension",
  "load_extension": true,
  "remote_debugging_port": 9223
}
```

Use `cloakbrowser` when the task needs the official CloakBrowser package path.
The adapter launches `cloakbrowser.launch_persistent_context_async()` and the
package downloads its patched Chromium into a runtime cache on first real
launch. Do not pass Chrome as `executable_path` for this adapter.

Use a dedicated CloakBrowser `profile_dir`. Do not expect CloakBrowser to mutate
or patch an already-running stock Chrome profile. If a normal Chrome profile
leaf is passed, the adapter maps it to a separate project-local CloakBrowser
profile to avoid locks and mixed browser state.

`humanize=true` enables CloakBrowser's mouse/keyboard behavior layer.
`human_preset` currently supports `default` and `careful`. Use `default` for
normal automation, `careful` only when slower deliberate interaction is useful,
and `humanize=false` when speed matters more than humanized actions.

`debug_cursor=true` is visual debug only. It injects a red in-page cursor that
follows real Playwright/Cloak mouse events. Keep it `false` for production.

## CloakBrowser Stealth

CloakBrowser auto-bypasses:
- Cloudflare Turnstile
- reCAPTCHA v3 (score ≥ 0.9)
- reCAPTCHA v2 Invisible

Humanize presets: `default` (natural pace), `careful` (slower), `false` (max speed).

## Multi Session And Multi Tab

When more than one browser session is active, always pass `session_id`.
Otherwise MCP calls can fail with `SES_AMBIGUOUS_DEFAULT`.

When more than one tab exists in a session, always pass `tab_id` for tab-scoped
operations. Use these calls:

```text
browser(action=launch)   -> returns session_id and default_tab_id
browser(action=list)     -> inspect active sessions
browser(action=set_default) -> set implicit session only when useful
tabs(action=new)         -> create a tab and capture tab_id
tabs(action=list)        -> inspect tabs in one session
tabs(action=switch)      -> change the default tab inside one session
page/capture/interact/extract -> pass session_id and tab_id explicitly
```

## Workflow Pattern

For a workflow file:

```text
1. Read configs/launch.yml.
2. Select active_profile or the user-requested launch profile.
3. Resolve placeholders for this machine and task.
4. Call browser(action=launch) with resolved args.
5. Save session_id and default_tab_id from the result.
6. Resolve each ref from the previous MCP result before the next tool call.
7. Close the browser with browser(action=close) in a finally step.
```

For ad hoc tasks, use the same MCP-only pattern without needing a workflow file.

## Runtime Structure

```
.runtime/               (gitignored)
├── profiles/            Persistent CloakBrowser profiles
├── recordings/          Video recordings
├── screenshots/         Timestamped PNGs
├── snapshot/            Latest snapshot output
├── hars/                HAR network logs
└── test_logs/           Test execution logs + artifact summary
```

## Unicode And Windows Paths

Always preserve non-ASCII paths as UTF-8. In PowerShell, force UTF-8 before
printing or reading config/profile paths:

```powershell
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
```

For Chrome-family browsers there are two different values:

```text
profile_dir       = <browser user-data root>
profile_directory = <profile folder name>
```

To find them for an existing Chrome profile:

```text
1. Open Chrome with the target profile.
2. Navigate to chrome://version.
3. Copy Profile Path.
4. Use the parent User Data folder as profile_dir.
5. Use the final folder name as --profile-directory=<name>.
```

Do not hard-code one user's profile. If the user wants a different Chrome
profile, use that profile's own `Profile Path`.

## Extension Tokens

For local single-user use, token can be disabled. If no
`MCP_BROWSER_EXTENSION__TOKEN` is configured, leave the extension popup token
blank.

For shared machines or remote access, configure a token in the MCP server env:

```text
MCP_BROWSER_EXTENSION__TOKEN=<local-secret>
```

Then enter the same token in the extension popup.

## batch_execute

For small realtime batches only:

```json
{"actions": [
  {"tool": "extract", "args": {"type": "url", "tab_id": "1"}},
  {"tool": "capture", "args": {"type": "snapshot", "tab_id": "1"}}
]}
```

Do not encode full workflows as batches. Use `workflow` tool instead.
