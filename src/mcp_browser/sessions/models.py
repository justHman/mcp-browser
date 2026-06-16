from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class SessionState(str, Enum):
    IDLE = "idle"
    ACTIVE = "active"
    CRASHED = "crashed"
    STALE = "stale"


class TabState(str, Enum):
    CREATING = "creating"
    ACTIVE = "active"
    NAVIGATING = "navigating"
    CRASHED = "crashed"
    CLOSED = "closed"


@dataclass(slots=True)
class ElementRef:
    ref: str
    role: str
    name: str
    interactive: bool
    bounds: dict[str, float]
    text: str = ""
    html: str = ""
    selector: str = ""
    value: str | None = None
    checked: bool | None = None
    files: list[str] = field(default_factory=list)

    @classmethod
    def empty(cls) -> "ElementRef":
        return cls(ref="", role="", name="", interactive=False, bounds={})


@dataclass(slots=True)
class TabSession:
    tab_id: str
    target_id: str
    state: TabState = TabState.ACTIVE
    url: str = "about:blank"
    title: str | None = None
    viewport_width: int = 1280
    viewport_height: int = 720
    device_scale_factor: float = 1.0
    mouse_x: int = 0
    mouse_y: int = 0
    history: list[str] = field(default_factory=lambda: ["about:blank"])
    history_index: int = 0
    element_refs: dict[str, ElementRef] = field(default_factory=dict)
    focused_ref: str | None = None
    init_scripts: list[str] = field(default_factory=list)
    local_storage: dict[str, str] = field(default_factory=dict)
    cookies: dict[str, dict[str, str]] = field(default_factory=dict)
    page_errors: list[dict[str, str]] = field(default_factory=list)
    har_enabled: bool = False
    har_entries: list[dict[str, Any]] = field(default_factory=list)
    challenge_type: str | None = None
    challenge_cleared: bool = False
    challenge_checkbox_clicked: bool = False


@dataclass(slots=True)
class BrowserSession:
    session_id: str
    adapter_name: str
    state: SessionState = SessionState.ACTIVE
    tabs: dict[str, TabSession] = field(default_factory=dict)
    default_tab_id: str | None = None
    ws_endpoint: str | None = None
    browser_version: str | None = None
    process_id: int | None = None
    extension_session_id: str | None = None
    extension_relay_mode: str | None = None

    @property
    def is_active(self) -> bool:
        return self.state is SessionState.ACTIVE
