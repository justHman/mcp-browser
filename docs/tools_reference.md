# MCP Browser — Tools Reference

Complete reference for all 16 tools. Each tool is called via `dispatch(tool_name, args)`.

> **All tools** accept optional `session_id`. When only 1 session is active, it auto-resolves.

---

## 1. browser

Manage browser sessions.

| Action        | Args                           | Returns                                      |
|---------------|--------------------------------|----------------------------------------------|
| `launch`      | `url?, profile_dir?`           | `{session_id, default_tab_id, launched}`      |
| `close`       | `session_id?`                  | `{closed: true}`                              |
| `status`      | `session_id?`                  | `{launched: bool, session_id}`                |
| `list`        | —                              | `{sessions: [{id, launched, tabs}], default}` |
| `set_default` | `session_id`                   | `{default: session_id}`                       |

Each `launch` creates an independent CloakBrowser instance with its own profile.
Close without `session_id` closes all sessions.

---

## 2. tabs

Manage tabs within a session.

| Action   | Args               | Returns                           |
|----------|---------------------|-----------------------------------|
| `new`    | `url?`              | `{tab_id}`                        |
| `close`  | `tab_id`            | `{closed: true}`                  |
| `switch` | `tab_id`            | `{switched: tab_id}`              |
| `list`   | —                   | `{tabs: [...], count}`            |

---

## 3. page

Navigate page history.

| Action    | Args             | Returns         |
|-----------|------------------|-----------------|
| `navigate`| `url, tab_id`    | `{url}`         |
| `back`    | `tab_id`         | `{url}`         |
| `forward` | `tab_id`         | `{url}`         |
| `reload`  | `tab_id`         | `{url}`         |

---

## 4. viewport

Get or set viewport dimensions.

| Action | Args                       | Returns              |
|--------|----------------------------|----------------------|
| `get`  | `tab_id`                   | `{width, height}`    |
| `set`  | `tab_id, width, height`    | `{width, height}`    |

---

## 5. capture

Capture semantic snapshots or screenshots.

| `snapshot`   | `tab_id`  | `{url, title, nodes: [{ref, role, name, selector}], meta}` |
| `screenshot` | `tab_id, full_page?`  | `{path: "/abs/path.png", format: "png"}`         |

Snapshot returns interactive elements with `@eN` refs.
Screenshot saves PNG to `.runtime/screenshots/` and returns **file path** (no base64).

---

## 6. interact

Interact with page elements. All actions accept `tab_id`.

| Action             | Args                              | Returns                  |
|--------------------|-----------------------------------|--------------------------|
| `click`            | `selector`                        | `{clicked: selector}`    |
| `fill`             | `selector, value`                 | `{filled: selector}`     |
| `hover`            | `selector`                        | `{hovered: selector}`    |
| `check`            | `selector, checked?`              | `{checked: selector}`    |
| `select`           | `selector, value`                 | `{selected: value}`      |
| `key`              | `key`                             | `{pressed: key}`         |
| `scroll`           | `delta_y, selector?`              | `{scrolled: true}`       |
| `focus`            | `selector`                        | `{focused: selector}`    |
| `upload`           | `selector, files: [...]`          | `{uploaded: [...]}`      |
| `coordinate_click` | `x, y`                            | `{clicked: {x, y}}`     |

---

## 7. extract

Extract content from page. Supports `null` (full page), `ref` (single), `refs` (batch).

### type: `text`

| Ref    | Behavior                                                   | Returns                                            |
|--------|------------------------------------------------------------|----------------------------------------------------|
| null   | `body.innerText` — all visible text                        | `{text, scope: "full_page"}`                       |
| null   | `reader_mode=true` — Readability article extraction       | `{text, scope: "full_page", mode: "reader_mode"}`  |
| single | Element `textContent`, outerHTML→markdownify fallback      | `{ref, text}`                                      |
| batch  | Per-element textContent                                    | `{results: [{ref, text}, ...], scope: "batch"}`    |

### type: `html`

| Ref    | Behavior                     | Returns                                            |
|--------|------------------------------|----------------------------------------------------|
| null   | Full `document.content()`    | `{html: "<!DOCTYPE..."}`                           |
| single | Element `outerHTML`          | `{ref, html}`                                      |
| batch  | Per-element outerHTML        | `{results: [{ref, html}, ...], scope: "batch"}`    |

### type: `value`

| Ref       | Behavior                  | Returns                                            |
|-----------|---------------------------|----------------------------------------------------|
| null      | By `selector`             | `{value}`                                          |
| single    | Element `input_value()`   | `{ref, value}`                                     |
| batch     | Per-element value         | `{results: [{ref, value}, ...], scope: "batch"}`   |

### type: `url`

Returns `{url}` — no ref support.

---

## 8. javascript

Run page JavaScript or inject init scripts.

| Action        | Primary Args          | Returns              |
|---------------|-----------------------|----------------------|
| `run`         | `code, tab_id`        | `{result: ...}`      |
| `init_script` | `script, tab_id`      | `{injected: true}`   |

> **Param aliases (backward-compat):**
> - `action` is canonical. `mode` is accepted as a legacy alias.
> - `code` is the primary param for `run`. `expression` is accepted as a legacy alias.
> - `script` is the primary param for `init_script`. `code` also works.

Requires `security.run_js_enabled` / `security.init_script_enabled` in config.

**Examples:**

```json
{ "action": "run", "code": "document.title" }
{ "action": "run", "code": "Array.from(document.querySelectorAll('a')).map(a => a.href)" }
{ "action": "run", "code": "JSON.stringify({url: location.href, title: document.title})" }
{ "action": "init_script", "script": "window.__test = true;" }
```

**Error:** Missing `code`/`expression` returns:
```
javascript(action=run) requires 'code' or 'expression' parameter
```

---

## 9. wait

Wait for page conditions.

| Args                           | Returns                        |
|--------------------------------|--------------------------------|
| `selector, tab_id, state?, timeout_s?` | `{selector, found: bool}` |

States: `visible` (default), `hidden`, `attached`, `detached`.

---

## 10. diagnostics

Read console errors or HAR data.

| Type             | Args     | Returns                  |
|------------------|----------|--------------------------|
| `console_errors` | `tab_id` | `{errors: [...]}`        |
| `har`            | —        | `{har: {...}}`           |

---

## 11. storage

Manage cookies and localStorage.

### scope: `cookies`

| Action   | Args                     | Returns                   |
|----------|--------------------------|---------------------------|
| `list`   | `tab_id`                 | `{cookies: [...]}`        |
| `get`    | `name, tab_id`           | `{cookies: [...]}`        |
| `set`    | `cookie: {...}`          | `{set: true}`             |
| `delete` | `name, tab_id`           | `{deleted: true}`         |

### scope: `local_storage`

| Action   | Args                     | Returns                   |
|----------|--------------------------|---------------------------|
| `get`    | `key, tab_id`            | `{key, value}`            |
| `set`    | `key, value, tab_id`     | `{set: true}`             |
| `delete` | `key, tab_id`            | `{deleted: true}`         |
| `list`   | `tab_id`                 | `{items: {...}}`          |

---

## 12. challenge

Detect and assist captcha bypass.

| Action   | Args     | Returns                           |
|----------|----------|-----------------------------------|
| `detect` | `tab_id` | `{detected: bool, captcha_type}`  |
| `click`  | `tab_id` | `{clicked: bool}`                 |

Supported types: reCAPTCHA v2/v3, Cloudflare Turnstile, hCaptcha.

---

## 13. visual

Find elements via screenshot analysis.

| Args     | Returns                         |
|----------|---------------------------------|
| `tab_id` | `{path: "...png", format, note}` |

---

## 14. workflow

Record, replay, and manage interaction workflows.

| Action          | Args         | Returns                            |
|-----------------|--------------|-------------------------------------|
| `record_start`  | `name`       | `{recording: true}`                |
| `record_stop`   | —            | `{stopped: true, yaml: {...}}`     |
| `replay_start`  | `workflow`   | `{replaying: true}`                |
| `inspect`       | `name`       | `{workflow: {...}}`                |
| `repair`        | `name, fix`  | `{repaired: true}`                 |

---

## 15. recording

Video recording (context-level).

| Action  | Args | Returns           |
|---------|------|-------------------|
| `start` | —    | `{status: "..."}` |
| `stop`  | —    | `{status: "..."}` |

Requires `recording.video_enabled = true` in config and `ffmpeg` on PATH.

---

## 16. batch_execute

Execute multiple tools sequentially.

```json
{
  "actions": [
    {"tool": "extract", "args": {"type": "url", "tab_id": "1"}},
    {"tool": "capture", "args": {"type": "snapshot", "tab_id": "1"}}
  ]
}
```

Returns `{results: [{index, result}, ...]}`.

Use for small batches (2-5 tools). Do not encode full workflows as batches.
