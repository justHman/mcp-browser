# MCP Browser

Production-ready MCP server for browser automation via **CloakBrowser** (stealth Chromium).
16 consolidated tools cover the full browser lifecycle: launch, navigate, interact, extract, and close.
Multi-session architecture — run N independent browser sessions in parallel.

## Quick Start

```powershell
# Install dependencies
uv sync --project .

# Health check
uv run mcp-browser doctor

# Start MCP server (stdio — default)
uv run mcp-browser serve

# Configure for your AI client
uv run mcp-browser setup all          # antigravity + codex + vscode
uv run mcp-browser setup antigravity  # ~/.gemini/antigravity/mcp_config.json
uv run mcp-browser setup codex        # ~/.codex/config.toml
uv run mcp-browser setup vscode       # ../.vscode/mcp.json
```

## CLI Commands

| Command                  | Description                                    |
|--------------------------|------------------------------------------------|
| `mcp-browser serve`      | Start MCP server (default, `--transport stdio`) |
| `mcp-browser tools`      | List all 16 registered tools                   |
| `mcp-browser config`     | Show active configuration as JSON              |
| `mcp-browser setup <t>`  | Configure MCP for antigravity/codex/vscode/all |
| `mcp-browser doctor`     | Check Python, CloakBrowser, Playwright, ffmpeg |
| `mcp-browser --version`  | Show version                                   |

## 16 Tools

```
browser       Launch, close, status, list, set_default — multi-session (s1, s2, ...)
tabs          New, close, switch, list tabs
page          Navigate, back, forward, reload
viewport      Get/set viewport dimensions
capture       Snapshot (interactive @eN refs) / screenshot (→ file path, not base64)
interact      Click, fill, hover, check, select, key, scroll, focus, upload, coordinate_click
extract       Text (innerText default, reader_mode opt-in), HTML (outerHTML), value, URL
javascript    Run JS (action=run, code=...) / inject init script (action=init_script, script=...)
wait          Wait for selector with state + timeout
diagnostics   Console errors, HAR data
storage       Cookies (get/set/list/delete) + localStorage (get/set/delete/list)
challenge     Detect/click captchas (reCAPTCHA, Turnstile, hCaptcha)
visual        Find element via screenshot (→ file path)
workflow      Record/replay/inspect/repair interaction sequences
recording     Video recording (context-level, ffmpeg required)
batch_execute Sequential multi-tool dispatch

All tools accept `session_id` (optional when only 1 session active).
```

## Extract Modes

| Ref      | text (default)              | text (reader_mode=true) | html         | value          |
|----------|-----------------------------|-----------------------|--------------|----------------|
| `null`   | `body.innerText` (all text) | Readability article   | Full page    | By selector    |
| single   | Element `textContent`       | —                     | `outerHTML`  | Element value  |
| batch    | Per-element `textContent`   | —                     | Per-element  | Per-element    |

**Screenshot** returns `{path, format}` — saved as PNG to `.runtime/screenshots/`. No base64.

## Project Structure

```
mcp_browser_super_plan/
├── src/mcp_browser/           # Core package
│   ├── __main__.py            # CLI entry point
│   ├── config.py              # Pydantic settings (AppConfig)
│   ├── services/browser.py    # 16 tool handlers
│   ├── transport/             # PlaywrightRuntime (CloakBrowser adapter)
│   └── mcp_app.py             # FastMCP server setup
├── tests/
│   ├── conftest.py            # Real browser fixtures, run_tool helper, artifact tracking
│   ├── fixtures/              # test_page.html, dummy_upload.txt
│   ├── test_all_tools_real.py # 46 real-browser tests (incl. multi-session)
│   └── test_captcha_bypass.py # 16 captcha verification tests (AUTO + ACTION)
├── configs/                   # launch.yml profiles
├── docs/                      # SKILL.md, prompt.md, research docs
├── workflows/                 # Recorded workflow YAMLs
└── .runtime/                  # (gitignored) Session artifacts
    ├── profiles/              # CloakBrowser persistent profiles
    ├── recordings/            # Video recordings
    ├── screenshots/           # Timestamped PNGs
    ├── snapshot/              # Latest snapshot output
    ├── hars/                  # HAR network logs
    └── test_logs/             # Test execution logs + artifact summary
```

## Running Tests

```powershell
# Full 46-test suite (opens real CloakBrowser window)
uv run pytest tests/test_all_tools_real.py -v -s

# Captcha bypass verification (16 sites)
uv run pytest tests/test_captcha_bypass.py -v -s

# Adjust observation speed in tests/conftest.py:
# TOOL_SLEEP = 0.5  (default — comfortable for eye-tracking)
# TOOL_SLEEP = 0.0  (max speed for CI)
```

Test artifacts are saved to `.runtime/` and summarized at the end of each session:

```
============================================================
  ARTIFACTS SUMMARY
============================================================
  [snapshot      ] .runtime/snapshot/outputs.txt
  [screenshot    ] .runtime/screenshots/screenshot_20260501_021323.png
  [workflow      ] workflows/workflow_20260501_021408.yml
  [video_dir     ] .runtime/recordings
  [test_log      ] .runtime/test_logs/log_20260501_021307.txt
  [profile_dir   ] .runtime/profiles/test
============================================================
```

## CloakBrowser Stealth

CloakBrowser is a source-patched Chromium that passes:
- Cloudflare Turnstile (auto-bypass)
- reCAPTCHA v3 (score ≥ 0.9)
- reCAPTCHA v2 Invisible (auto-bypass)
- FingerprintJS detection

Humanize presets: `default` (natural pace), `careful` (slower), `false` (max speed).

## License

Private — internal use only.
"# mcp-browser" 
