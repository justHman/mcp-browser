"""Tool registry - 16 consolidated tools.

Each tool uses an ``action`` or ``type`` parameter to dispatch sub-operations.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from mcp_browser.errors import ErrorCode, McpBrowserError


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    category: str
    description: str
    actions: tuple[str, ...] = ()
    allowed_in_batch: bool = True


TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec(
        "browser",
        "lifecycle",
        "Manage browser sessions: launch, attach, close, status, list, set_default.",
        actions=("launch", "close", "attach", "status", "list", "set_default"),
        allowed_in_batch=False,
    ),
    ToolSpec(
        "tabs",
        "navigation",
        "Manage tabs and frames: new, close, switch, list, frames.",
        actions=("new", "close", "switch", "list", "frames"),
    ),
    ToolSpec(
        "page",
        "navigation",
        "Navigate page history: navigate, back, forward, reload.",
        actions=("navigate", "back", "forward", "reload"),
    ),
    ToolSpec(
        "viewport",
        "capture",
        "Get or set viewport dimensions.",
        actions=("get", "set"),
    ),
    ToolSpec(
        "capture",
        "capture",
        "Capture semantic snapshots or screenshots.",
        actions=("snapshot", "screenshot"),
    ),
    ToolSpec(
        "interact",
        "interaction",
        "Interact with page elements: click, fill, scroll, hover, check, select, upload, focus, key, coordinate_click.",
        actions=("click", "fill", "scroll", "hover", "check", "select", "upload", "focus", "key", "coordinate_click"),
    ),
    ToolSpec(
        "extract",
        "extraction",
        "Extract URL, text, HTML, or element value.",
        actions=("text", "html", "value", "url"),
    ),
    ToolSpec(
        "javascript",
        "scripting",
        "Run page JavaScript or inject an init script.",
        actions=("run", "init_script"),
    ),
    ToolSpec(
        "wait",
        "synchronization",
        "Wait for page conditions such as a visible selector.",
        actions=("selector",),
    ),
    ToolSpec(
        "diagnostics",
        "debug",
        "Read page console errors or captured HAR data.",
        actions=("console_errors", "har"),
    ),
    ToolSpec(
        "storage",
        "persistence",
        "Manage cookies and localStorage.",
        actions=("get", "set", "list", "delete"),
    ),
    ToolSpec(
        "challenge",
        "captcha",
        "Detect or assist supported challenge flows without claiming universal bypass.",
        actions=("detect", "solve", "click_checkbox", "wait_cleared"),
    ),
    ToolSpec(
        "visual",
        "ai",
        "Find an element visually using screenshot analysis.",
        actions=("find",),
    ),
    ToolSpec(
        "workflow",
        "automation",
        "Record, replay, inspect, repair, or patch workflow drafts.",
        actions=(
            "record_start", "record_stop",
            "replay_start", "replay_status", "replay_cancel", "replay_continue",
            "inspect", "repair", "patch",
        ),
        allowed_in_batch=False,
    ),
    ToolSpec(
        "recording",
        "media",
        "Start or stop tab video recording.",
        actions=("start", "stop"),
        allowed_in_batch=False,
    ),
    ToolSpec(
        "batch_execute",
        "orchestration",
        "Execute a list of actions sequentially.",
        allowed_in_batch=False,
    ),
)


class ToolRegistry:
    def __init__(self, tools: tuple[ToolSpec, ...]) -> None:
        self._tools = {tool.name: tool for tool in tools}

    @classmethod
    def default(cls) -> ToolRegistry:
        return cls(TOOLS)

    def names(self) -> list[str]:
        return list(self._tools)

    def count(self) -> int:
        return len(self._tools)

    def get(self, name: str) -> ToolSpec:
        try:
            return self._tools[name]
        except KeyError as exc:
            raise McpBrowserError(ErrorCode.TOOL_NOT_FOUND, f"Tool not found: {name}") from exc

    def all_specs(self) -> list[ToolSpec]:
        return list(self._tools.values())
