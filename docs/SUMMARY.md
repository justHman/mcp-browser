# MCP Browser Super Plan - Summary

## Tóm Tắt Nhanh

`mcp_browser_super_plan` là một MCP browser server local-first cho agent điều
khiển browser thật qua Model Context Protocol. Project hiện đã có nền tảng
Phase 0 đến Phase 1i: chạy bằng `uv`, expose 16 grouped public MCP tools, hỗ trợ nhiều session,
nhiều tab, Chromium CDP, Extension rendezvous/CDP, CloakBrowser thật qua
Playwright persistent context, workflow record/replay, challenge detect/assist,
batch execution và video recording contract.

Mục tiêu đúng của project là browser automation hợp pháp, kiểm thử, vận hành
agent local và profile-preserving workflows. Project không phải generic scraper
và không claim universal CAPTCHA bypass.

## Hiện Trạng Đã Đạt

- Standalone uv project trong `mcp_browser_super_plan/`, không phụ thuộc root
  workspace.
- Python 3.11+, FastMCP, Pydantic settings, structured error payloads.
- MCP stdio server chạy được cho VS Code, Codex, Antigravity hoặc client MCP
  tương thích.
- Public tool inventory: 16 grouped tools (`browser`, `tabs`, `page`,
  `viewport`, `capture`, `interact`, `extract`, `javascript`, `wait`,
  `diagnostics`, `storage`, `challenge`, `visual`, `workflow`,
  `batch_execute`, `recording`). Legacy Phase 1 names remain dispatchable
  internally for migration.
- Chromium adapter:
  - launch Chrome/Chromium bằng executable path thật;
  - attach qua `ws://.../devtools/browser/...` hoặc `http://host:port/json/version`;
  - hỗ trợ profile thật bằng `--user-data-dir` và `--profile-directory`.
- CloakBrowser adapter:
  - dùng package `cloakbrowser` chính thức;
  - dùng `cloakbrowser.launch_persistent_context_async(...)`;
  - dùng Playwright `BrowserContext` và `Page` thật;
  - cache binary patched Chromium ở `mcp_browser_super_plan/.runtime/cloakbrowser-cache`;
  - không tìm `CloakBrowser.exe`; trên Windows binary cache là `chrome.exe`.
- Extension adapter:
  - có unpacked MV3 extension trong `extension/`;
  - hỗ trợ rendezvous local qua `http://127.0.0.1:9009/extension/rendezvous`;
  - hỗ trợ token optional;
  - full page control nên dùng CDP-backed attach, không dựa vào reduced relay.
- Session model:
  - nhiều browser sessions;
  - nhiều tabs trong mỗi session;
  - khi nhiều active sessions thì yêu cầu `session_id` hoặc set default;
  - khi nhiều tabs thì nên truyền rõ `tab_id`.
- Workflow:
  - record successful actions;
  - replay;
  - repair proposal;
  - manual continuation states.
- Safety/security:
  - `run_js` và `inject_init_script` mặc định disabled;
  - upload bị khóa cho tới khi cấu hình allowed roots;
  - extension token optional cho local single-user, nên bật token khi máy dùng chung.

## Stack Chính

| Layer | Stack |
|---|---|
| Runtime | Python 3.11+ |
| Package manager | `uv` |
| MCP | FastMCP từ package `mcp` |
| Browser low-level | Chrome DevTools Protocol qua WebSocket |
| Browser high-level | Playwright cho CloakBrowser |
| Anti-detect browser | `cloakbrowser>=0.3.25` |
| Validation/config | Pydantic v2, `pydantic-settings` |
| Async/network | `asyncio`, `httpx`, `websockets` |
| Storage planned/current config | SQLite path qua settings |
| Tests | `pytest`, `pytest-asyncio` |

## Adapter Matrix

| Adapter | Best For | Control Path | Profile Policy | Notes |
|---|---|---|---|---|
| `chromium` | Chrome/Chromium thật, debugging, real profile workflows | CDP | Có thể dùng Chrome `User Data` root + `--profile-directory=...` | Không phải anti-detect browser riêng |
| `cloakbrowser` | Fingerprint-consistent legitimate automation/testing | Official CloakBrowser package + Playwright persistent context | Dùng dedicated CloakBrowser profile; không reuse trực tiếp normal Chrome profile leaf | Tối ưu nhất hiện tại cho anti-detect trong phạm vi project |
| `extension` | Browser thật có extension UI/rendezvous, visibility, attach convenience | CDP hoặc reduced extension relay | Profile thật hoặc dedicated profile | Reduced relay không phải full page-control path |

## Public MCP Tools

Nhóm browser/session:

```text
browser_launch, browser_attach, browser_close, browser_status, browser_list,
browser_set_default
```

Nhóm tab/frame/navigation/viewport:

```text
tab_new, tab_close, tab_switch, tab_list, frame_list,
navigate, back, forward, reload,
get_viewport_size, set_viewport_size
```

Nhóm capture/interaction/extraction:

```text
snapshot, screenshot,
click, fill, scroll, hover, check, uncheck, select_option, upload, focus,
press_key, click_coordinates,
get_text, get_html, get_value, get_url, wait_for_selector
```

Nhóm JS/debug/storage/cookie:

```text
run_js, inject_init_script,
get_page_errors, get_har,
local_storage_get, local_storage_set, local_storage_delete,
cookie_get, cookie_set, cookie_list, cookie_delete
```

Nhóm challenge/visual/workflow/batch/recording:

```text
challenge_detect, challenge_solve, challenge_click_checkbox,
challenge_wait_cleared, find_element_visual,
workflow_record_start, workflow_record_stop, workflow_replay_start,
workflow_replay_status, workflow_replay_cancel, workflow_replay_continue,
workflow_repair_step, workflow_apply_patch,
batch_execute, record_video_start, record_video_stop
```

## Setup Cơ Bản

Chạy từ repo root của project:

```powershell
Set-Location <REPO_ROOT>
$env:UV_CACHE_DIR = "$PWD\mcp_browser_super_plan\.uv-cache"
uv sync --project .\mcp_browser_super_plan
uv run --project .\mcp_browser_super_plan python main.py --list-tools
uv run --project .\mcp_browser_super_plan pytest -q
```

Kết quả mong đợi:

```text
16 grouped public tools
pytest pass
```

## Setup MCP Cho Agent

Entry MCP nên chạy bằng `uv run --project ... python ... main.py --stdio`.

Ví dụ config dạng JSON:

```json
{
  "command": "uv",
  "args": [
    "run",
    "--project",
    "<PROJECT_ROOT>",
    "python",
    "<PROJECT_ROOT>/main.py",
    "--stdio"
  ],
  "env": {
    "UV_CACHE_DIR": "<PROJECT_ROOT>/.uv-cache",
    "PYTHONUTF8": "1",
    "PYTHONIOENCODING": "utf-8"
  }
}
```

Nếu dùng extension token trên máy dùng chung:

```json
{
  "env": {
    "UV_CACHE_DIR": "<PROJECT_ROOT>/.uv-cache",
    "PYTHONUTF8": "1",
    "MCP_BROWSER_EXTENSION__TOKEN": "local-dev-token"
  }
}
```

## Cách Lấy Và Dùng Chrome Profile Thật

Với Chrome/Chromium/extension CDP:

1. Mở Chrome bằng profile cần dùng.
2. Vào `chrome://version`.
3. Copy `Profile Path`.
4. Tách thành:
   - `profile_dir`: thư mục `User Data`;
   - `profile_directory`: tên folder profile, ví dụ `Default`, `Profile 1`, hoặc profile khác trên máy đó.

Ví dụ:

```text
Profile Path:
<HOME>\AppData\Local\Google\Chrome\User Data\<ProfileName>

profile_dir:
<HOME>\AppData\Local\Google\Chrome\User Data

extra_args:
["--profile-directory=<ProfileName>"]
```

Không launch thêm một Chrome process bằng profile đang mở sẵn, trừ khi đang
attach vào CDP endpoint của browser đã chạy. Nếu cần test lặp lại, dùng
dedicated profile trong `.runtime/profiles/`.

## Setup Anti-Detect Tối Ưu Trong Project

Thiết lập tối ưu hiện tại là dùng `cloakbrowser` adapter, không dùng Chrome
thường giả làm CloakBrowser.

### Nguyên Tắc

- Dùng `adapter: "cloakbrowser"` cho workflow cần fingerprint consistency.
- Dùng dedicated profile riêng cho từng identity/session:
  `mcp_browser_super_plan\.runtime\profiles\cloakbrowser-<name>`.
- Không reuse trực tiếp normal Chrome profile như
  `...\Google\Chrome\User Data\<ProfileName>` trong CloakBrowser.
- Không mở hai session cùng một `profile_dir`; server sẽ reject exact active
  reuse để tránh profile lock và mixed state.
- Chạy headed (`headless: false`) cho smoke/production-like runs.
- Giữ `locale`, `timezone`, proxy/IP và WebRTC behavior nhất quán.
- Bật `humanize: true`; dùng `human_preset: "careful"` cho flow cần thao tác
  chậm và ổn định hơn.
- Dùng viewport/window size thực tế, ổn định, không thay đổi bất thường giữa
  các lần chạy.
- Giữ cookies/localStorage/cache bằng persistent profile; đừng wipe profile
  liên tục nếu mục tiêu là hành vi giống user dài hạn.
- Dùng extension chỉ như convenience/rendezvous/visibility layer; full control
  của CloakBrowser vẫn đi qua Playwright pages.
- Không claim CAPTCHA bypass. Challenge handling là detect/assist/provider/manual
  fallback.

### Launch Args Khuyến Nghị

```json
{
  "adapter": "cloakbrowser",
  "profile_dir": "<PROJECT_ROOT>\\.runtime\\profiles\\cloakbrowser-main",
  "headless": false,
  "locale": "<BROWSER_LOCALE>",
  "timezone": "<BROWSER_TIMEZONE>",
  "geoip": false,
  "humanize": true,
  "human_preset": "careful",
  "width": 1366,
  "height": 768,
  "url": "https://www.youtube.com"
}
```

Nếu dùng proxy, phải đồng bộ IP với timezone/locale:

```json
{
  "adapter": "cloakbrowser",
  "profile_dir": "<PROJECT_ROOT>\\.runtime\\profiles\\cloakbrowser-proxy",
  "headless": false,
  "proxy": {
    "server": "http://127.0.0.1:8888"
  },
  "locale": "<BROWSER_LOCALE>",
  "timezone": "<BROWSER_TIMEZONE>",
  "geoip": false,
  "humanize": true,
  "human_preset": "careful"
}
```

Nếu proxy có geo IP đáng tin và đã cài optional geoip dependency của
CloakBrowser, có thể dùng `geoip: true`. Nếu không chắc, set thủ công
`locale` và `timezone` để tránh mismatch.

### Load Extension Trong CloakBrowser

Khi cần popup/rendezvous cùng CloakBrowser:

```json
{
  "adapter": "cloakbrowser",
  "profile_dir": "<PROJECT_ROOT>\\.runtime\\profiles\\cloakbrowser-ext",
  "load_extension": true,
  "headless": false,
  "locale": "<BROWSER_LOCALE>",
  "timezone": "<BROWSER_TIMEZONE>",
  "humanize": true
}
```

Server sẽ thêm:

```text
--disable-extensions-except=<project extension path>
--load-extension=<project extension path>
```

## Recommended Adapter Usage

Use `chromium` khi:

- cần dùng Chrome đã cài sẵn;
- cần một profile Chrome thật do user chọn;
- cần attach CDP tới browser đã mở;
- không cần CloakBrowser patched binary.

Use `cloakbrowser` khi:

- cần fingerprint consistency cao hơn stock Chrome;
- cần Playwright persistent context;
- cần humanized Playwright actions;
- chấp nhận download/cache patched Chromium ở project-local runtime.

Use `extension` khi:

- cần UI popup, connect/disconnect, session ID nhìn được trong browser;
- cần attach vào Chrome profile thật có extension;
- muốn CDP-backed browser control với extension loaded.

## Test Và Smoke

Unit/regression:

```powershell
$env:UV_CACHE_DIR = "$PWD\mcp_browser_super_plan\.uv-cache"
uv run --project .\mcp_browser_super_plan pytest -q
```

Tool inventory:

```powershell
uv run --project .\mcp_browser_super_plan python main.py --list-tools
```

Smoke qua MCP config mẫu:

```powershell
$cfg = "<MCP_CLIENT_CONFIG_PATH>"
$env:UV_CACHE_DIR = "$PWD\mcp_browser_super_plan\.uv-cache"
uv run --project .\mcp_browser_super_plan python scripts\smoke_vscode_mcp_youtube.py --config $cfg --server mcp-browser --adapter chromium --query "<SEARCH_QUERY>"
```

CloakBrowser real smoke sẽ download patched Chromium ở lần đầu. Chỉ chạy khi
đã chấp nhận download binary:

```powershell
$cfg = "<MCP_CLIENT_CONFIG_PATH>"
$profile = "$PWD\mcp_browser_super_plan\.runtime\profiles\cloakbrowser-main"
$env:UV_CACHE_DIR = "$PWD\mcp_browser_super_plan\.uv-cache"
uv run --project .\mcp_browser_super_plan python scripts\smoke_vscode_mcp_youtube.py --config $cfg --server mcp-browser --adapter cloakbrowser --profile-dir $profile --query "<SEARCH_QUERY>" --keep-profile
```

## Limitations Hiện Tại

- Phase 1 reduced extension relay chưa phải full real-page command router.
- `run_js` và `inject_init_script` bị disabled theo mặc định vì lý do security.
- Video recording hiện là contract/metadata path; cần `ffmpeg` cho real encoder.
- Challenge tools không giải quyết mọi CAPTCHA; chỉ detect/assist/provider/manual.
- CloakBrowser first real run cần network để download patched Chromium binary.
- Full production hardening cho persistence, queue durability, HTTP/SSE transport
  và richer observability thuộc các phase sau.

## File Quan Trọng

```text
mcp_browser_super_plan/SUPER_PLAN.md
mcp_browser_super_plan/README.md
mcp_browser_super_plan/SKILL.md
mcp_browser_super_plan/docs/ADAPTER_RESEARCH_PLAYWRIGHT_CLOAKBROWSER.md
mcp_browser_super_plan/docs/VS_CODE_MCP_SETUP.md
mcp_browser_super_plan/src/mcp_browser/server.py
mcp_browser_super_plan/src/mcp_browser/services/browser.py
mcp_browser_super_plan/src/mcp_browser/adapters/chromium.py
mcp_browser_super_plan/src/mcp_browser/adapters/cloakbrowser.py
mcp_browser_super_plan/src/mcp_browser/adapters/extension.py
mcp_browser_super_plan/src/mcp_browser/transport/playwright_runtime.py
mcp_browser_super_plan/src/mcp_browser/tools/registry.py
mcp_browser_super_plan/extension/
```

## Kết Luận

Project hiện đã vượt qua mức plan/scaffold: nó có MCP server thực, tool surface
ổn định, adapter Chromium/CDP, extension rendezvous, CloakBrowser thật qua
Playwright, multi-session/multi-tab semantics, workflow/batch/recording
contracts và docs vận hành. Cấu hình anti-detect tối ưu trong phạm vi hiện tại
là CloakBrowser adapter + dedicated persistent profile + headed mode + locale,
timezone, proxy và behavior nhất quán + humanize, với ranh giới rõ ràng rằng
đây không phải hệ thống bypass CAPTCHA phổ quát.

## Changelog / Bug Fixes

### 2026-05-08 — Fix `javascript` tool

**File:** `src/mcp_browser/services/browser.py` → `_tool_javascript`

**Bug 1 — Param dispatch mismatch:**
Handler đọc `args.get("mode")` thay vì `args.get("action")` — không nhất quán
với toàn bộ 15 tools còn lại đều dùng `action`. Gọi tool với `action="run"` sẽ
fallback về default `"run"` vô tình, nhưng vẫn có thể fail tùy arg tiếp theo.

**Bug 2 — Code param name mismatch:**
MCP tool schema expose param là `code` nhưng handler bắt buộc `args["expression"]`
(KeyError nếu truyền `code`). Gọi `javascript(action="run", code="...")` sẽ fail
với `Tool dispatch failed: javascript`.

**Fix:**
- `action` là canonical (đồng nhất với registry). `mode` vẫn được chấp nhận như legacy alias.
- `code` là primary param cho `run`. `expression` vẫn được chấp nhận như legacy alias.
- `script` là primary param cho `init_script`. `code` cũng work.
- Thêm error message rõ ràng khi thiếu cả `code` và `expression`.

**Verified (7 test cases):**

| # | Call | Result |
|---|------|--------|
| 1 | `action=run, code="document.title"` | ✅ `"Example Domain"` |
| 2 | `action=run, expression="document.title"` | ✅ backward compat OK |
| 3 | `action=run, code="JSON.stringify({...})"` | ✅ complex object |
| 4 | `action=run, code="Array.from(...)"` | ✅ array return |
| 5 | `action=run, code="2+2"` | ✅ `4` |
| 6 | `action=run` (no code) | ✅ error message rõ ràng |
| 7 | `mode=run, expression="..."` | ✅ legacy alias OK |

