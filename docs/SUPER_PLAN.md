# SUPER_PLAN.md - Stealth MCP Browser

> Authoritative implementation plan synthesized from the original prompt, 27 reviewer/answerer rounds, `SUMMARY.md`, `ARCHITECTURE.md`, `gap_analysis.md`, Antigravity brain context, and the Codex rollout context.  
> Status: Code-ready planning artifact.  
> Scope: local-first Python MCP browser server for real Chromium-based browser automation with profile preservation, extension-assisted attach, stealth controls, workflow replay, and challenge handling.

---

## 1. Provenance and Source-of-Truth Rules

### Inputs

- Original requirement: `discuss/prompt.md`
- Reviewer/questioner: `discuss/claude_sonet_4.6_questioner/question_01.md` through `question_27.md`
- Answerer: `discuss/gpt_5.5_answerer/answer_01.md` and `anwser_02.md` through `anwser_27.md`
- Reviewer summaries: `discuss/SUMMARY.md`, `discuss/ARCHITECTURE.md`, `discuss/gap_analysis.md`
- Old plan anti-reference: `temp/SUPER_PLAN.md`
- External context: local reviewer/answerer context paths from the original synthesis request. Exact user-specific paths are intentionally omitted from this production-facing copy.

### Precedence

Later rounds override earlier rounds when they intentionally refine a contract. `ARCHITECTURE.md` is the strongest code contract, but this document overrides it where a prompt requirement was accidentally dropped and later accepted elsewhere. The original Phase 1 override restored viewport tooling (`get_viewport_size` and `set_viewport_size`) so the complete legacy contract had 62 tool names rather than 60. The current agent-facing surface groups those names into 16 public tools while keeping the 62 legacy names dispatchable internally for migration.

### Product Position

This is not a generic scraper and not a universal CAPTCHA bypass product. It is a local MCP browser control layer for AI agents. It uses real browser profiles, CDP, optional extension rendezvous, humanized interaction, bounded challenge detection, optional provider adapters, and manual user continuation when automation is not reliable or appropriate.

---

## 2. Vision, Boundaries, and Non-Goals

### Goal

Build a Python MCP browser server that lets AI agents drive real Chromium-family browsers through CDP or extension-assisted attach while preserving real profiles, minimizing token-heavy page context, and supporting reusable workflows.

### Core Outcomes

- Connect to launched or already-running browser sessions with preserved cookies, profile state, extensions, and anti-detect browser settings.
- Provide an agent-friendly AX+DOM snapshot instead of raw HTML.
- Support deterministic, serial per-session execution so tools do not race through the same browser.
- Record successful browser actions into reusable workflow YAML and replay with repair/manual-continuation hooks.
- Support challenge detection and solver-provider integration without promising guaranteed bypass.
- Keep Windows local development first-class.

### Non-Goals

- No raw Selenium/WebDriver dependency as the core transport.
- No claim of universal CAPTCHA bypass or universal bot-detection bypass.
- No TLS/JA3 patching for stock Chrome without an adapter or browser that can actually control TLS behavior.
- No guaranteed full support for Firefox/Camoufox in Phase 1; Chromium-family CDP is the implementation baseline.
- No remote multi-tenant HTTP service in Phase 1; stdio MCP is the secure local MVP transport.

---

## 3. Final Tech Stack

| Layer | Decision |
|---|---|
| Language | Python 3.11+ |
| Package/runtime | uv-managed standalone project |
| MCP framework | FastMCP from the Python `mcp` package |
| Transport | MCP stdio in Phase 1; HTTP/SSE later |
| Browser protocol | Native async CDP client over WebSocket |
| Async runtime | `asyncio`, single event loop, per-session serialized queue |
| WebSocket | `websockets` |
| Validation | Pydantic v2 models for tool params/results |
| Settings | `pydantic-settings`, TOML, env prefix `MCP_BROWSER_` |
| Persistence | SQLite via `aiosqlite`, WAL mode |
| Process health | `psutil` with PID and create-time checks |
| Screenshots | CDP `Page.captureScreenshot`, Pillow only where post-processing is required |
| Workflow files | YAML with full field names, not short aliases |
| Video | CDP screencast frames piped to `ffmpeg` |
| Browser adapters | `ChromiumAdapter`, `CloakBrowserAdapter`, `ExtensionAdapter` |
| Tests | `pytest`, `pytest-asyncio`, fake CDP fixtures, real Chrome integration marks |

---

## 4. Architecture

```text
AI Agent
  |
  | MCP stdio
  v
McpBrowserServer
  |
  +-- ToolRegistry
  +-- Middleware Chain
  |     Validate -> Security -> ResolveSession -> ResolveTab
  |     -> SnapshotRefresh -> RecorderIntercept -> Enqueue -> Execute
  |
  +-- SessionRegistry
  |     ChromiumSession | CloakBrowserSession | ExtensionSession
  |     Per-session FIFO queue, maxsize=100
  |
  +-- Adapter Layer
  |     ChromiumAdapter | CloakBrowserAdapter | ExtensionAdapter
  |
  +-- Transport Layer
  |     CdpConnection | TargetManager | Extension rendezvous server
  |
  +-- Snapshot / Workflow / Storage / Challenge / Recording subsystems
  |
  v
Real Chromium-family browser process or extension-connected browser
```

### Module Layout

```text
src/mcp_browser/
├── __init__.py
├── __main__.py
├── server.py
├── config.py
├── errors.py
├── db.py
├── sessions/
│   ├── registry.py
│   ├── models.py
│   └── queue.py
├── adapters/
│   ├── base.py
│   ├── chromium.py
│   ├── cloakbrowser.py
│   └── extension.py
├── transport/
│   ├── cdp_connection.py
│   ├── target_manager.py
│   └── rendezvous.py
├── snapshot/
│   ├── builder.py
│   ├── cache.py
│   ├── locator.py
│   └── screenshot.py
├── tools/
│   ├── browser.py
│   ├── tab.py
│   ├── frame.py
│   ├── navigate.py
│   ├── viewport.py
│   ├── capture.py
│   ├── interact.py
│   ├── extract.py
│   ├── js.py
│   ├── wait.py
│   ├── storage.py
│   ├── debug.py
│   ├── challenge.py
│   ├── visual_ai.py
│   ├── workflow.py
│   ├── batch.py
│   └── recording.py
├── middleware/
│   └── chain.py
├── workflow/
│   ├── models.py
│   ├── registry.py
│   ├── recorder.py
│   ├── replayer.py
│   ├── repairer.py
│   └── codec.py
├── humanize/
│   ├── mouse.py
│   └── keyboard.py
├── stealth/
│   ├── persona.py
│   ├── fingerprint.py
│   └── tls.py
├── captcha/
│   └── providers.py
├── recording/
│   └── video.py
└── storage/
    ├── sqlite_repository.py
    └── migrations.py
```

### Extension Bundle

```text
extension/
├── manifest.json
├── background.js
├── popup.html
├── popup.js
└── content.js
```

The extension is a convenience attach path, not the only control path. It targets Chromium-compatible browsers that can install MV3 extensions. Capabilities depend on the host browser: browser-level CDP attach is best when a CDP endpoint is available; otherwise the extension can provide a reduced tab-scoped relay through extension APIs.

---

## 5. Public MCP Tool Inventory

The original Phase 1 contract exposed 62 tool names. The current agent-facing MCP surface exposes 16 grouped public tools to reduce agent prompt noise, and the 62 original names remain internal/legacy aliases so older workflow drafts can still be dispatched during migration. `file_upload` is still not public; upload is represented by `interact(action="upload")`, and the adapter method remains `file_upload`.

### Grouped Public Surface (16)

```text
browser
tabs
page
viewport
capture
interact
extract
javascript
wait
diagnostics
storage
challenge
visual
workflow
batch_execute
recording
```

### Legacy Phase 1 Aliases (62)

### Browser Lifecycle (6)

```text
browser_launch
browser_attach
browser_close
browser_status
browser_list
browser_set_default
```

### Tab and Frame (5)

```text
tab_new
tab_close
tab_switch
tab_list
frame_list
```

### Navigation (4)

```text
navigate
back
forward
reload
```

### Viewport (2)

```text
get_viewport_size
set_viewport_size
```

`get_viewport_size` uses CDP layout/device metrics. `set_viewport_size` uses CDP emulation/window sizing where supported and returns the applied viewport, device scale factor, and any adapter limitation.

### Visual Capture (2)

```text
snapshot
screenshot
```

`snapshot` returns semantic AX+DOM JSON. `screenshot` returns a visual artifact for viewport, full page, selector, ref, or clip where supported.

### Interaction (11)

```text
click
fill
scroll
hover
check
uncheck
select_option
upload
focus
press_key
click_coordinates
```

`drag_and_drop` and `double_click` are deferred unless a later implementation ticket explicitly promotes them.

### Extraction (4)

```text
get_text
get_html
get_value
get_url
```

### JavaScript (2)

```text
run_js
inject_init_script
```

Both are privileged. `inject_init_script` is disabled by default. `run_js` is guarded by config and audit logging.

### Wait (1)

```text
wait_for_selector
```

### Debug and Storage (9)

```text
get_page_errors
get_har
local_storage_get
local_storage_set
local_storage_delete
cookie_get
cookie_set
cookie_list
cookie_delete
```

`get_har` returns buffered HAR-like network entries. Network recording is enabled lazily when debug tooling first needs it or when config enables it.

### Challenge and CAPTCHA (4)

```text
challenge_detect
challenge_solve
challenge_click_checkbox
challenge_wait_cleared
```

`challenge_click_checkbox` covers visible checkbox-style Turnstile/hCaptcha flows. Managed interstitials and image grids may require provider or manual continuation.

### Visual AI (1)

```text
find_element_visual
```

The default provider mode can be `agent`, returning a screenshot artifact plus coordinate contract for the calling agent to decide.

### Workflow (8)

```text
workflow_record_start
workflow_record_stop
workflow_replay_start
workflow_replay_status
workflow_replay_cancel
workflow_replay_continue
workflow_repair_step
workflow_apply_patch
```

Workflow state tools are not allowed inside `batch_execute`.

### Batch (1)

```text
batch_execute
```

`batch_execute` is the canonical replacement for separate compound public tools such as `click_and_snapshot` or `navigate_and_snapshot`. Those patterns are recipes encoded as batch action lists rather than additional public tools.

### Video Recording (2)

```text
record_video_start
record_video_stop
```

---

## 6. Core Contracts

### CdpConnection

- One browser WebSocket in flat mode.
- Monotonic command IDs from `itertools.count()`.
- `_pending: dict[int, Future]` maps command responses to awaiting callers.
- Events fan out through bounded subscriber queues.
- Reader task closes by closing WebSocket first, then cancelling the reader.
- Sequentially enable domains needed for baseline control: `Target`, `Page`, `Runtime`, `DOM`, `Network`, `Accessibility`.
- Default timeouts: action 10s, navigation 30s, snapshot 15s, video/download longer by config.

### Target and Frame Handling

- `TargetManager` owns browser target, page target, OOPIF/service worker awareness, and tab mappings.
- Phase 1 goal is reliable top-level tabs plus best-effort iframe/OOPIF support.
- Cross-origin iframe visual clicks use top-level composited viewport coordinates when semantic DOM access is blocked.
- `frame_list` exposes frame IDs, URLs, hierarchy, same-origin status where discoverable, and target/session mapping.

### SessionRegistry and SessionQueue

- `SessionRegistry` stores polymorphic `BrowserSession` objects under an `asyncio.Lock`.
- First active session auto-becomes default. If more than one active session exists and no default is set, calls without `session_id` fail with `SES_AMBIGUOUS_DEFAULT`.
- Each session has one FIFO queue, maxsize 100. Per-tab parallel queues are Phase 2.
- Queue worker executes tool calls serially and maps cancellation/timeouts to structured MCP errors.

### BrowserSession and TabSession

```text
BrowserSession.state:
idle -> active -> crashed -> stale

TabSession.state:
creating -> active -> navigating -> crashed -> closed
```

IDs use stable prefixes:

```text
session_id: sess_<hex>
tab_id: tab_<hex>
request_id: req_<12 hex>
screenshot_id: shot_<12 hex>
recording_id: rec_<12 hex>
replay_id: replay_<12 hex>
```

### Adapter Layer

- `BaseAdapter` is the narrow public protocol used by tools.
- `ChromiumAdapter` launches/attaches ordinary Chromium-family browsers through CDP.
- `CloakBrowserAdapter` is first-class, not a flag on Chromium. It owns TLS profile validation and anti-detect-specific launch/attach semantics.
- `ExtensionAdapter` represents browser sessions registered through local extension rendezvous or extension relay.
- Tool layer checks `AdapterCapabilities` before invoking optional features and maps unsupported operations to specific structured errors.

### Middleware Chain

Order is fixed:

```text
Validate
Security
ResolveSession
ResolveTab
SnapshotRefresh
RecorderIntercept
Enqueue
Execute
```

`batch_execute` uses a direct dispatch path for child actions after the outer call has entered the session queue, preventing nested queue deadlocks while still applying validation and security checks to each child action.

### Snapshot and Screenshot

- `snapshot` is semantic. It builds AX tree plus DOM enrichment: bounds, backend node ID, role/name/value, locator hints, and interactivity.
- Snapshot refs use `@eN` per snapshot lineage.
- Snapshot cache is per tab with TTL/LRU defaults: 500 entries, 3600s.
- Cache invalidates on navigation and mutating operations such as click, fill, focus, check, uncheck, select, upload, and script injection.
- `screenshot` is visual. It stores metadata in a per-session screenshot registry so screenshot pixels can map back to CSS viewport coordinates.
- Canonical coordinate space for `click_coordinates` is CSS viewport pixels. `coordinate_space="screenshot"` requires `screenshot_id`.

### Workflow

- Recorder intercepts successful mutating tools.
- For ref-based actions, recorder pre-captures semantic locator data before execution and appends only after success.
- Workflow YAML uses full field names, not compact aliases.
- Replay is strict by default. Supported failure modes are stop, skip, repair, and wait-for-agent depending on workflow config.
- `workflow_replay_continue` resumes a replay that is waiting for manual/agent action. It has no arbitrary `result` payload in Phase 1.
- `workflow_apply_patch` applies validated patches to workflow definitions and records the repair reason.

### Batch

- Public shape: list of validated actions, optional `stop_on_error`, optional inline result controls.
- Nested batch is rejected.
- Child actions execute through direct dispatch to avoid per-session queue deadlock.
- Security middleware is applied to each child action.
- Recorder records the logical child actions, not an opaque batch blob, unless a future config explicitly asks for batch-level recording.

### Challenge and CAPTCHA

- `challenge_detect` uses DOM signatures, known iframe/script URLs, title/body heuristics, and optional screenshot hints.
- `challenge_solve` runs detect -> screenshot/context -> provider or agent -> apply token/click/fill -> verify cleared where possible.
- Providers are adapters, for example 2captcha, CapSolver, `agent`, or `none`.
- `NullCaptchaProvider` is the default safe provider.
- Manual fallback is part of the design: the server can return a structured action request and the agent/user can resume with `workflow_replay_continue`.
- Sensitive challenge contexts redact passwords, cookies, tokens, and large text.

### Visual AI

- `find_element_visual` works from screenshot artifacts and returns coordinate candidates plus confidence and rationale.
- With provider `agent`, the MCP server returns enough artifact metadata for the calling agent to decide the click.
- Pixel-to-viewport mapping uses screenshot metadata: CSS size, device scale factor, clip origin, scroll offsets, and coordinate space.

### Video Recording

- `record_video_start` starts `Page.startScreencast` and an encoding pipeline.
- Frames are buffered in a bounded async queue, default maxsize 200, dropping oldest on overflow with metrics.
- `ffmpeg` writes MP4/H.264. If missing, the tool returns a structured dependency error and does not silently record a broken artifact.
- `record_video_stop` stops screencast, flushes frames, closes encoder stdin, waits for process, and returns path, duration, size, and frame count.
- Recording stops on explicit stop, tab close, or session close.

### Extension Rendezvous

- MCP server opens a localhost rendezvous endpoint, default port 9009.
- Server prints a one-time token to stderr/log for local agent verification.
- Extension registers a browser/session candidate with token, browser metadata, and either CDP endpoint metadata or extension relay capability.
- Extension protocol includes handshake, heartbeat, reconnect, and tab event relay.
- Extension support is a Phase 1 feature, but its capability matrix is explicit: some browser operations require browser-level CDP and may be unavailable in reduced extension relay mode.

### Storage and Security

- SQLite uses WAL and a migrations table.
- Tables: sessions, tabs, workflows, replay_jobs, recordings, plus schema migrations as needed by implementation.
- Config hierarchy: CLI > environment > TOML > defaults.
- File upload validates resolved paths against configured allowed roots before adapter invocation.
- Local storage response size is capped; large responses return truncation metadata.
- Cookie and storage mutation tools are privileged and audit-logged.
- Remote browser sessions cannot upload local files unless the adapter proves local filesystem compatibility.

---

## 7. Conflict Ledger

| Conflict | Final Decision |
|---|---|
| Extension treated as optional in early rounds | Phase 1 includes extension rendezvous/relay because the original prompt and gap analysis made it core UX. |
| Batch compound tools listed in prompt | Implement one public `batch_execute`; document recipes for `click_and_snapshot`, `navigate_and_snapshot`, `fill_form`, and similar flows. |
| `SUMMARY.md` says 60 tools | Restore viewport tools from prompt and round 12 in the legacy contract, then group the agent-facing public surface into 16 tools while keeping 62 legacy names dispatchable internally. |
| `upload` vs `file_upload` naming | `upload` is public MCP tool; `file_upload` is internal adapter method. |
| YAML alias table vs full fields | Use full YAML field names for agent readability. Aliases are not the default. |
| `workflow_replay_continue` added late | Keep it in Phase 1 and mark workflow state tools as disallowed inside batch. |
| CAPTCHA bypass language | Use detect/assist/provider/manual fallback wording; do not promise universal bypass. |
| CloakBrowser as Chromium variant | Keep `CloakBrowserAdapter` and `CloakBrowserSession` first-class. |
| Firefox/Camoufox support | Defer to Phase 2; Phase 1 is Chromium-family CDP. |
| `drag_and_drop` and `double_click` | Defer unless a later task explicitly promotes them. |
| SKILL.md requirement | Include as a documentation deliverable for workflow reuse; not created by this synthesis task. |

---

## 8. Development Phases & Tests

### Phase 0 - Project Scaffold

Deliver:

- `pyproject.toml`, uv lock, package layout, config skeleton, test layout.
- `mcp_browser.__main__` entrypoint.
- Basic logging to stderr suitable for MCP stdio.

Tests:

- `uv run python -m mcp_browser --help`
- import smoke test for all packages.
- config load with defaults and env overrides.

### Phase 1a - Core CDP Foundation

Deliver:

- `CdpConnection`, command routing, event fan-out, timeouts, disconnect cleanup.
- `TargetManager` with page target discovery.
- `SessionRegistry`, session models, tab models, per-session FIFO queue.
- SQLite migrations and repository.

Tests:

- fake WebSocket CDP response routing.
- subscriber queue cleanup and reader crash behavior.
- queue serial ordering and cancellation.
- migration idempotency and WAL enabled.

### Phase 1b - Launch, Attach, Navigation, Snapshot

Deliver:

- `ChromiumAdapter.launch`, `browser_attach`, `browser_close`, `browser_status`, `browser_list`, `browser_set_default`.
- `tab_new`, `tab_close`, `tab_switch`, `tab_list`, `frame_list`.
- `navigate`, `back`, `forward`, `reload`.
- `snapshot`, `screenshot`, `get_viewport_size`, `set_viewport_size`.

Tests:

- real Chrome launch integration on Windows.
- attach to a known CDP endpoint.
- navigate -> snapshot returns interactive refs.
- screenshot metadata maps viewport dimensions correctly.
- viewport set/get round trip.

### Phase 1c - Interaction and Extraction

Deliver:

- click/fill/scroll/hover/focus/check/uncheck/select/upload/press_key/click_coordinates.
- get_text/get_html/get_value/get_url.
- wait_for_selector.
- stale ref detection and snapshot refresh behavior.

Tests:

- local fixture page covering forms, buttons, selects, checkboxes, file inputs, and scrolling.
- ref-based action succeeds after snapshot.
- stale refs return structured errors.
- upload rejects paths outside allowed roots.
- coordinate click maps screenshot pixels to CSS viewport coordinates.

### Phase 1d - Security, JS, Storage, Debug

Deliver:

- `run_js`, `inject_init_script` with config gates.
- cookie and local storage tools.
- `get_page_errors`, `get_har`.
- audit records for privileged actions.

Tests:

- disabled privileged tool returns security error.
- storage caps large payloads.
- HAR buffer starts lazily and returns bounded entries.
- page error capture catches runtime exceptions.

### Phase 1e - Humanize and Stealth Adapter

Deliver:

- humanized mouse path and keyboard typing.
- fill modes: humanized, paste, instant.
- persona model for coherent locale/timezone/screen/user-agent settings.
- `CloakBrowserAdapter` with capability reporting and TLS profile validation.

Tests:

- mouse path clamps to viewport and ends on target.
- keyboard timing excludes unsafe typo simulation for password fields.
- adapter capability checks map to structured errors.
- persona serialization is stable across restart.

### Phase 1f - Extension Rendezvous

Deliver:

- localhost rendezvous server.
- token handshake, heartbeat, reconnect, tab event relay.
- MV3 extension skeleton.
- `ExtensionAdapter` with explicit capability matrix.

Tests:

- handshake rejects missing/invalid token.
- heartbeat timeout marks extension session stale.
- reconnect preserves or replaces session according to PID/browser identity.
- reduced extension relay returns unsupported for browser-level-only features.

### Phase 1g - Challenge, CAPTCHA, Visual AI

Deliver:

- `challenge_detect`, `challenge_click_checkbox`, `challenge_wait_cleared`, `challenge_solve`.
- `CaptchaProvider` protocol plus null/agent/provider adapters.
- `find_element_visual`.
- screenshot artifact metadata for provider/agent flows.

Tests:

- fixture pages for Turnstile-like checkbox, hCaptcha-like iframe, and generic managed challenge marker.
- null provider returns manual-action request.
- provider timeout and retry policy returns structured result.
- visual coordinate mapping is deterministic with DPR and clip offsets.

### Phase 1h - Workflow Record, Replay, Repair

Deliver:

- recorder pre-capture and success-only append.
- YAML codec with full fields.
- replay job registry and state machine.
- replay status/cancel/continue.
- repair step proposal and workflow patch apply.
- SKILL.md content plan for agents using `*_workflow.yml`.

Tests:

- recorded workflow can replay against same fixture.
- failed locator can enter repair or waiting-for-agent state.
- `workflow_replay_continue` resumes only matching waiting job.
- patch application validates schema and preserves versioning.

### Phase 1i - Batch and Video

Deliver:

- `batch_execute` direct-dispatch child path.
- nested batch rejection.
- video recording pipeline using CDP screencast and `ffmpeg`.

Tests:

- batch click -> wait -> snapshot completes without queue deadlock.
- `stop_on_error=false` aggregates failures and continues safe actions.
- video start/stop returns metadata and closes encoder.
- missing `ffmpeg` returns structured dependency error.

### Phase 2 - Future Expansion

Deliver candidates:

- HTTP/SSE transport with auth.
- per-tab queues and parallel tab operations.
- Firefox/Camoufox or BiDi adapter.
- IndexedDB/sessionStorage export/import.
- full drag-and-drop and double-click tools.
- richer workflow conditionals, loops, and multi-tab workflows.
- hardened extension UX with popup diagnostics.

Tests:

- auth and origin tests for HTTP/SSE.
- cross-browser adapter contract suite.
- migration tests for workflow schema upgrades.
- concurrency tests for per-tab queues.

---

## 9. Acceptance Criteria

- The project can be installed with uv in a standalone folder without joining the root workspace.
- MCP stdio server starts without opening browser processes.
- Browser launch/attach can create one active session and default tab.
- Agent can call navigate -> snapshot -> click/fill -> snapshot on a local test page.
- Snapshot output is materially smaller and more agent-friendly than raw HTML.
- File upload, JS execution, cookies, local storage, and extension attach are gated by security/config checks.
- Challenge tooling detects common challenge pages and either assists with a provider/agent path or requests manual continuation.
- Workflow record/replay works for a stable fixture and emits readable YAML.
- `batch_execute` handles common multi-step patterns without deadlocking the session queue.
- Video recording either produces MP4 metadata or a precise dependency error.
- Test suite separates unit, integration, e2e, stealth, extension, challenge, and video marks.

---

## 10. Implementation Readiness Checklist

- Use Python 3.11 and uv.
- Keep browser automation transport CDP-first.
- Keep all public tool params/results as Pydantic models.
- Keep one session queue per browser session in Phase 1.
- Keep snapshot refs scoped to snapshot lineage and tab cache.
- Keep extension capabilities explicit instead of assuming full CDP in every browser.
- Keep challenge language and behavior bounded: detect, assist, provider, manual fallback.
- Keep workflow YAML readable by agents; prefer full names over compressed aliases.
- Keep structured error codes and hints at the MCP boundary.
- Keep Windows path handling strict for upload roots and profile directories.
- Keep implementation phases testable independently; do not merge Phase 2 concurrency complexity into Phase 1.

