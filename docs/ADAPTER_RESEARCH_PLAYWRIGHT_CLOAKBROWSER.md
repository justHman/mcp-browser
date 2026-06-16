# Adapter Research: Playwright And CloakBrowser

## Scope

This note resolves the adapter question for `mcp_browser_super_plan`: whether
the project can interact well with browsers without Playwright, what
CloakBrowser actually launches, and how the `cloakbrowser` adapter should be
implemented.

The implementation decision is:

- keep the existing MCP server, session registry, tool names, and extension
  rendezvous;
- keep Chromium and extension adapters on CDP;
- implement the CloakBrowser adapter through the official Python
  `cloakbrowser` package and Playwright persistent contexts;
- use the extension only as a convenience surface for visibility/rendezvous
  when CloakBrowser is launched with the unpacked extension;
- avoid any wording that promises guaranteed CAPTCHA or bot-check success.

## Verified Findings

Your statement was half correct.

CloakBrowser is not a Chrome extension and it does not install a standalone
application named `CloakBrowser.exe`. On Windows, the downloaded executable is
named `chrome.exe`, because it is a Chromium build. The important correction is
that it is not merely the normal installed Chrome pretending to be
CloakBrowser. The current Python package resolves a patched Chromium binary,
then launches it through Playwright.

The installed `cloakbrowser` package confirms the flow:

1. `ensure_binary()` checks `CLOAKBROWSER_BINARY_PATH`, otherwise resolves the
   platform cache.
2. On Windows, the expected binary path is
   `<cache>/chromium-<version>/chrome.exe`.
3. `launch()` and `launch_persistent_context()` call Playwright with
   `executable_path=<patched Chromium binary>`.
4. Default Playwright automation flags such as `--enable-automation` are
   suppressed by the package.
5. `launch_persistent_context_async()` returns a Playwright `BrowserContext`,
   which is the correct object for persistent profiles and multi-tab control.

PyPI currently publishes `cloakbrowser 0.3.25` and states that first run
downloads a cached stealth Chromium binary. The package metadata declares
`playwright>=1.40` and `httpx>=0.24`, so Playwright is a core dependency rather
than an optional implementation detail.

## CDP Versus Playwright

Direct CDP control is legitimate and remains useful for the `chromium` and
browser-level `extension` adapters. Chrome exposes `/json/version`, target
lists, and `webSocketDebuggerUrl`, and clients can send JSON CDP messages over
WebSocket.

That is still not equivalent to a Playwright runtime:

- CDP is lower level.
- Playwright adds page/context lifecycle management, locators, auto-waiting,
  keyboard/mouse helpers, persistent context helpers, and browser-specific
  compatibility handling.
- Playwright's own Python docs say `connect_over_cdp` is Chromium-only and
  lower fidelity than Playwright protocol control.

For normal Chrome or extension-launched Chrome, the current CDP path is
acceptable for the Phase 1 surface. For CloakBrowser-grade behavior, the
adapter should use the package's Playwright API so it actually receives the
patched Chromium binary and humanized interaction hooks.

## Current Project Gap

Before this implementation, `CloakBrowserAdapter` was not a real CloakBrowser
adapter. It inherited the Chromium CDP launcher, accepted synthetic
`tls_profile` values, appended a fake `--tls-profile=...` argument, and launched
whatever executable path was passed by the caller. It also had no dependency on
`cloakbrowser` or `playwright`.

That meant:

- passing Chrome to the old CloakBrowser adapter only exercised a CDP launch
  path;
- there was no patched Chromium binary;
- there was no Playwright persistent context;
- there was no CloakBrowser humanize layer;
- profile handling was indistinguishable from normal Chromium launching.

## Implemented Adapter Direction

The adapter now uses the official Python package:

```text
MCP browser_launch(adapter="cloakbrowser")
  -> CloakBrowserAdapter.launch()
  -> cloakbrowser.launch_persistent_context_async(...)
  -> Playwright BrowserContext
  -> PlaywrightRuntimeSession
  -> existing MCP tools
```

The runtime bridge keeps the public MCP tool surface unchanged. It maps MCP
`session_id` and `tab_id` values to Playwright `BrowserContext` and `Page`
objects. Core page tools route through Playwright when the session is
CloakBrowser-backed:

- `navigate`
- `get_url`
- `snapshot`
- `wait_for_selector`
- `click`
- `fill`
- `press_key`
- `tab_new`
- `tab_close`
- `tab_switch`
- `tab_list`

This preserves the existing `McpBrowserServer`, `SessionRegistry`, and tool
registry while giving the CloakBrowser adapter a real Playwright runtime.

## Profile Policy

CloakBrowser sessions must use dedicated CloakBrowser user-data directories.
Do not directly reuse a normal Chrome profile such as:

```text
<HOME>\AppData\Local\Google\Chrome\User Data\<ProfileName>
```

Reasons:

- Chrome profiles can be locked by an already running Chrome process.
- Mixing normal Chrome and patched Chromium state makes test results harder to
  interpret.
- Chrome remote debugging guidance recommends custom user-data dirs for
  debugging and automation isolation.

If a normal Chrome profile path is passed, the adapter derives a separate
project-local path under:

```text
mcp_browser_super_plan\.runtime\profiles\
```

Exact active reuse of a CloakBrowser profile is rejected with a profile-lock
style validation error. Multiple sessions should use explicit separate
`profile_dir` values.

## Extension Policy

The existing unpacked extension can be loaded into CloakBrowser by passing
Chromium args:

```text
--disable-extensions-except=<extension path>
--load-extension=<extension path>
```

The extension remains a convenience and visibility layer. Reduced
`extension://relay/<id>` sessions are not the authority for full page control.
For CloakBrowser, full control comes from Playwright pages.

## CAPTCHA And Challenge Boundary

Do not promise guaranteed challenge success. CloakBrowser may improve browser
fingerprint consistency and interaction realism for legitimate automation and
testing, but the MCP server's challenge model remains:

- detect;
- assist;
- call a configured provider when allowed;
- request manual continuation when automation is not reliable or appropriate.

The product must not present CloakBrowser as a guaranteed CAPTCHA solver.

## Dependency Decision

Use PyPI dependencies through `uv`, not vendored GitHub source:

```powershell
uv add cloakbrowser playwright --project mcp_browser_super_plan
```

Runtime cache policy:

```text
CLOAKBROWSER_CACHE_DIR=mcp_browser_super_plan\.runtime\cloakbrowser-cache
```

The cache stays project-local so the binary download, checksum files, and
updates do not pollute global user state.

## Sources

- CloakBrowser PyPI: https://pypi.org/project/cloakbrowser/
- CloakBrowser `browser.py`: https://raw.githubusercontent.com/CloakHQ/CloakBrowser/main/cloakbrowser/browser.py
- CloakBrowser `pyproject.toml`: https://raw.githubusercontent.com/CloakHQ/CloakBrowser/main/pyproject.toml
- Playwright Python `BrowserType`: https://playwright.dev/python/docs/api/class-browsertype
- Chrome DevTools Protocol: https://chromedevtools.github.io/devtools-protocol/
- Chrome remote debugging profile guidance: https://developer.chrome.com/blog/remote-debugging-port
