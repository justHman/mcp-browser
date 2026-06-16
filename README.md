<div align="center">

<img src="assets/logo.png" alt="MCP Browser" width="180" />

# MCP Browser

**Stealth browser automation for AI agents — over the Model Context Protocol.**

Drive a real, fingerprint-resistant Chromium from Claude, Codex, VS Code Copilot, or any MCP client.
16 consolidated tools. N parallel sessions. Video, snapshots, and replayable workflows out of the box.

[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab.svg)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/Model%20Context%20Protocol-1.27%2B-6d28d9.svg)](https://modelcontextprotocol.io/)
[![Playwright](https://img.shields.io/badge/Playwright-1.49%2B-2ead33.svg)](https://playwright.dev/)
[![Tests](https://img.shields.io/badge/tests-46%20passing-22c55e.svg)](tests/)

</div>

---

## Demo

> 46 tools driven end-to-end against a real CloakBrowser window — launch, snapshot, fill, click, extract, multi-session, recorded live.

<div align="center">

<a href="https://github.com/justHman/mcp-browser/raw/main/assets/demo.mp4"><img src="assets/demo.gif" alt="MCP Browser demo — 46 tools driven live against a real CloakBrowser window" width="720" /></a>

<sub>Click the GIF for the <a href="https://github.com/justHman/mcp-browser/raw/main/assets/demo.mp4">full-resolution MP4</a>.</sub>

</div>

---

## Why MCP Browser

Most browser MCP servers wrap vanilla Playwright or Puppeteer. They work great — until the target site runs bot detection. Then your agent hits a wall: Cloudflare interstitials, fingerprint blocks, reCAPTCHA score gates.

MCP Browser is built on **[CloakBrowser](https://github.com/CloakHQ/CloakBrowser)**, a source-patched stealth Chromium, so the same agent that automates your internal QA flows can also drive **bot-protected sites** that vanilla automation can't reach. No cloud account, no per-action billing — it runs locally with your own profiles.

| | MCP Browser | playwright-mcp | mcp-playwright | browserbase | browser-tools-mcp |
|---|:---:|:---:|:---:|:---:|:---:|
| GitHub stars | _new_ | 34k | 5.6k | 3.4k | 7.2k |
| **Local stealth Chromium** (anti-bot / anti-fingerprint) | ✅ | ❌ | ❌ | ☁️ cloud | ❌ |
| **Parallel multi-session** (N isolated browsers) | ✅ | ⚠️ single | ⚠️ single | ✅ | ❌ |
| **Video recording** (ffmpeg) | ✅ | ❌ | ⚠️ trace | ✅ | ❌ |
| **Record / replay workflows** | ✅ | ❌ | ❌ | ⚠️ | ❌ |
| **Humanized input** (real cursor paths, char-by-char typing) | ✅ | ❌ | ❌ | ⚠️ | ❌ |
| Captcha detect + pluggable solver | ✅ | ❌ | ❌ | ⚠️ | ❌ |
| Semantic snapshot with `@eN` refs | ✅ | ✅ | ⚠️ | ✅ | ❌ |
| Runs 100% local / self-hosted | ✅ | ✅ | ✅ | ❌ paid | ✅ |
| Language | Python | TS | TS | TS | JS |

> Stars sourced from GitHub on 2026-06-16. `⚠️` = partial / requires extra setup. `☁️` = cloud-only.

**The gap we fill:** no other open MCP server bundles *local stealth + humanized input + parallel sessions + native video + replayable workflows* in one package. Each competitor has one or two of these — MCP Browser ships all five.

---

## Quick Start

```powershell
# 1. Install dependencies
uv sync --project .

# 2. Health check (Python, CloakBrowser, Playwright, ffmpeg)
uv run mcp-browser doctor

# 3. Wire it into your AI client (writes the MCP config)
uv run mcp-browser setup all          # antigravity + codex + vscode
#  or pick one:
uv run mcp-browser setup vscode        # <workspace>/.vscode/mcp.json
uv run mcp-browser setup codex         # ~/.codex/config.toml
uv run mcp-browser setup antigravity   # ~/.gemini/antigravity/mcp_config.json

# 4. Start the server (stdio — the default MCP transport)
uv run mcp-browser serve
```

Then, from your agent:

```
browser(action=launch)
page(action=navigate, url="https://example.com")
capture(type=snapshot)          # → interactive @eN element refs
interact(action=click, ref="@e0")
extract(type=text, reader_mode=true)
```

---

## CLI

| Command | Description |
|---|---|
| `mcp-browser serve` | Start the MCP server (default, `--transport stdio\|http\|sse`) |
| `mcp-browser tools` | List all 16 registered tools |
| `mcp-browser config` | Print active configuration as JSON |
| `mcp-browser setup <target>` | Configure MCP for `antigravity` / `codex` / `vscode` / `all` (`--dry-run` to preview) |
| `mcp-browser doctor` | Check Python, CloakBrowser, Playwright, readability, ffmpeg |
| `mcp-browser --version` | Show version |

---

## The 16 Tools

Tools are **consolidated by domain** — one tool, many actions — so the agent's tool list stays short and legible.

| Tool | What it does |
|---|---|
| `browser` | Session lifecycle: `launch`, `close`, `status`, `list`, `set_default` — N parallel browsers |
| `tabs` | `new`, `close`, `switch`, `list` tabs within a session |
| `page` | `navigate`, `back`, `forward`, `reload` |
| `viewport` | `get` / `set` viewport dimensions |
| `capture` | `snapshot` (interactive `@eN` refs) or `screenshot` (→ file path, never base64) |
| `interact` | `click`, `fill`, `hover`, `check`, `select`, `key`, `scroll`, `focus`, `upload`, `coordinate_click` |
| `extract` | `text` (innerText / Reader Mode), `html`, `value`, `url` — single, batch, or full page |
| `javascript` | `run` page JS or inject an `init_script` |
| `wait` | Wait for a selector with state + timeout |
| `diagnostics` | `console_errors`, `har` network capture |
| `storage` | Cookies + localStorage (`get` / `set` / `list` / `delete`) |
| `challenge` | `detect` / `click` captchas — reCAPTCHA v2/v3, Turnstile, hCaptcha |
| `visual` | Find an element via screenshot analysis |
| `workflow` | `record` / `replay` / `inspect` / `repair` interaction sequences |
| `recording` | Context-level video recording (ffmpeg) |
| `batch_execute` | Dispatch a small sequence of tools in one call |

> Every tool accepts an optional `session_id`. With a single active session it auto-resolves, so simple flows stay simple.

Full signatures and return shapes: **[docs/tools_reference.md](docs/tools_reference.md)**.

---

## Stealth, honestly

CloakBrowser is a patched Chromium designed to look like an ordinary human browser. In practice that means MCP Browser can automate sites that block vanilla Playwright:

- Cloudflare Turnstile interstitials
- reCAPTCHA v3 score gates
- FingerprintJS-style detection

Humanized interaction presets control pacing: `default` (natural), `careful` (slower, deliberate), or `false` (max speed for trusted/internal targets).

The `challenge` tool **detects** captchas and can drive a solver. A solver provider (e.g. CaptchaAI) is **optional and disabled by default** — wire it up via `CAPTCHAAI_API_KEY` only if your workflow legitimately needs automated captcha solving (e.g. testing your own captcha integration). Without a key, `challenge` simply reports the captcha and hands control back to the agent or human.

**Use it responsibly.** This is a tool for QA, testing, monitoring, and automating *your own* or *authorized* targets. Respect every site's Terms of Service, `robots.txt`, and applicable law. Don't use it for mass account creation, spam, or evading protections you're not authorized to bypass.

---

## Configuration

Settings load from a TOML file and/or `MCP_BROWSER_*` environment variables (nested with `__`). Defaults live in `src/mcp_browser/config.py`.

```python
browser.headless          = False              # show the window
browser.humanize          = True               # humanized pointer + typing
browser.human_preset      = "default"          # default | careful | false
browser.viewport_width    = 960
browser.viewport_height   = 540
recording.video_enabled   = False              # set True + ffmpeg for video
recording.har_enabled     = True
sessions.max_sessions     = 10
security.run_js_enabled   = True
```

Copy `configs/launch.example.yml` to `configs/launch.yml` and fill in your local paths to use launch profiles (`cloak_default`, `cloak_careful`, `cloak_debug`, `cloak_speed`, `chromium_profile`, `extension_profile`).

---

## Testing

```powershell
# 46 real-browser tests — opens an actual CloakBrowser window
uv run pytest tests/test_all_tools_real.py -v -s
```

No mocks: every test hits a live browser against a local fixture page. To record the run as video (the demo above), set `recording.video_enabled = true` and install Playwright's ffmpeg:

```powershell
uv run playwright install ffmpeg
```

Artifacts (snapshots, screenshots, recorded workflows, video, logs) land in `.runtime/` and are summarized at the end of each session.

---

## Project Structure

```
mcp_browser_super_plan/
├── src/mcp_browser/
│   ├── __main__.py            # CLI entry point
│   ├── config.py              # Pydantic settings (AppConfig)
│   ├── mcp_app.py             # FastMCP server — registers 16 tools
│   ├── services/browser.py    # Tool handlers
│   ├── transport/             # PlaywrightRuntime (CloakBrowser adapter)
│   ├── sessions/              # Multi-session registry + queue
│   ├── workflow/              # Record / replay engine
│   ├── recording/             # Video finalize (ffmpeg)
│   └── captcha/               # Pluggable solver providers
├── tests/                     # 46 real-browser tests
├── configs/                   # launch.example.yml profiles
├── docs/                      # tools_reference.md + setup guides
├── workflows/                 # Example agent runbooks
└── assets/                    # logo + demo
```

---

## Requirements

- **Python 3.11+**
- **[uv](https://docs.astral.sh/uv/)** for dependency + environment management
- **ffmpeg** (optional) — only needed for video recording
- **CloakBrowser** — installed automatically as a dependency

Built on [CloakBrowser](https://github.com/CloakHQ/CloakBrowser) · [Playwright](https://playwright.dev/) · [Model Context Protocol](https://modelcontextprotocol.io/).

---

## License

[MIT](LICENSE) © justHman
