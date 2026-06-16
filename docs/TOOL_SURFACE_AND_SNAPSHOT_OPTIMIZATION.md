# Tool Surface And Snapshot Optimization

## Goal

Reduce the MCP tool surface that agents must read while preserving the existing
browser capabilities. The public surface is optimized for agents; legacy tool
names remain dispatchable inside the server so existing workflow drafts and
small `batch_execute` calls can keep working during migration.

## Public Tool Groups

The public MCP surface is reduced from 62 tools to 16 grouped tools.

| Public tool | Actions covered |
| --- | --- |
| `browser` | `launch`, `attach`, `close`, `status`, `list`, `set_default` |
| `tabs` | `new`, `close`, `switch`, `list`, `frames` |
| `page` | `navigate`, `back`, `forward`, `reload` |
| `viewport` | `get`, `set` |
| `capture` | `snapshot`, `screenshot` |
| `interact` | `click`, `fill`, `scroll`, `hover`, `check`, `uncheck`, `select`, `upload`, `focus`, `key`, `click_coordinates` |
| `extract` | `text`, `html`, `value`, `url` |
| `javascript` | `run`, `inject_init_script` |
| `wait` | `selector` |
| `diagnostics` | `page_errors`, `har` |
| `storage` | `local_get`, `local_set`, `local_delete`, `cookie_get`, `cookie_set`, `cookie_list`, `cookie_delete` |
| `challenge` | `detect`, `solve`, `click_checkbox`, `wait_cleared` |
| `visual` | `find_element` |
| `workflow` | `record_start`, `record_stop`, `replay_start`, `replay_status`, `replay_cancel`, `replay_continue`, `repair_step`, `apply_patch` |
| `batch_execute` | Small sequential action batches only; no nested batch |
| `recording` | `video_start`, `video_stop` |

Use the grouped tools for new agent work. Keep legacy names as internal
aliases until all workflow docs have been migrated.

## LLM Snapshot Schema

Default `capture` action:

```json
{
  "action": "snapshot",
  "schema": "llm"
}
```

Default response schema:

```json
{
  "tab_id": "tab_0001",
  "url": "https://example.test",
  "title": "Example",
  "summary": "Example on example.test; 8 actionable viewport nodes shown from 44 captured nodes.",
  "schema": "llm-v1",
  "source": "playwright",
  "nodes": [
    {"ref": "@e7", "role": "textbox", "name": "Email", "interactive": true},
    {"ref": "@e8", "role": "button", "name": "Next", "interactive": true}
  ],
  "omitted": {"after_filters": 0, "total_before_filters": 44}
}
```

Default rules:

- keep only interactive nodes,
- keep only nodes intersecting the viewport,
- cap output to `max_nodes=40`,
- include `ref`, `role`, `name`, `interactive`, `checked`, and non-empty
  `value`,
- hide `bounds`, `selector`, `text`, and `html` unless requested.

Fallback/debug options:

```json
{
  "action": "snapshot",
  "schema": "full",
  "include_selector": true,
  "include_bounds": true,
  "include_text": true,
  "include_html": true,
  "max_nodes": 120,
  "viewport_only": false,
  "interactive_only": false
}
```

Agents should ask for `schema="full"` only when a ref is not enough and a CSS
selector, bounds, or HTML fragment is needed for repair.

## Token Benchmark

Benchmark fixture: 80 visible browser controls modeled after the old snapshot
shape, each with `bounds`, long CSS selector, `value`, and `checked`.

Encoding method: compact JSON byte length divided by 4 as a practical token
estimate for agent-routing comparisons.

| Schema | Nodes emitted | Bytes | Estimated tokens |
| --- | ---: | ---: | ---: |
| Old full snapshot | 80 | 25,980 | 6,495 |
| New `llm-v1` snapshot | 14 viewport nodes | 1,988 | 497 |

Measured reduction: 92.3% fewer bytes. In practice, this is the difference
between sending a full DOM-like dump and sending a semantic UI graph that an
agent can act on directly.

## Tool Trace

The MCP stdio protocol still emits generic host messages such as
`Processing request of type CallToolRequest`. The server now writes structured
tool events to `stderr`:

```json
{"event":"tool_start","tool":"capture","arguments":{"action":"snapshot"}}
{"event":"tool_ok","tool":"capture","duration_ms":42,"result":{"nodes":"<8 nodes>"}}
```

This keeps stdout clean for MCP JSON-RPC while making the log show which tool
ran, what action was requested, and what kind of result returned.

## Safety Wording

`challenge` tools are detect/assist/provider/manual-fallback helpers. They must
not be documented or marketed as universal CAPTCHA bypass.
