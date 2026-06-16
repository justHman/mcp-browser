"""Configuration for mcp-browser - CloakBrowser only."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]


class ServerConfig(BaseModel):
    transport: Literal["stdio", "http", "sse"] = "stdio"
    host: str = "127.0.0.1"
    port: int = 8765


class BrowserConfig(BaseModel):
    headless: bool = False
    profile_dir: str = "./.runtime/profiles/default"
    humanize: bool = True
    human_preset: str = "default"
    debug_cursor: bool = False
    locale: str = "vi-VN"
    timezone: str = "Asia/Ho_Chi_Minh"
    languages: list[str] = Field(default_factory=lambda: ["vi-VN", "vi", "en-US", "en"])
    viewport_width: int = 960
    viewport_height: int = 540


class RecordingConfig(BaseModel):
    video_enabled: bool = False
    video_dir: str = "./.runtime/recordings"
    screenshot_dir: str = "./.runtime/screenshots"
    har_enabled: bool = True
    har_dir: str = "./.runtime/hars"


class SessionConfig(BaseModel):
    max_sessions: int = 10
    max_tabs_per_session: int = 20
    queue_maxsize: int = 100
    command_timeout_s: float = 10.0
    navigation_timeout_s: float = 30.0
    snapshot_timeout_s: float = 15.0


class SecurityConfig(BaseModel):
    run_js_enabled: bool = True
    init_script_enabled: bool = True
    upload_allowed_roots: list[Path] = [Path(__file__).resolve().parent.parent.parent.parent]


class StorageConfig(BaseModel):
    sqlite_path: Path = Path("data/mcp_browser.sqlite3")
    local_storage_max_response_bytes: int = 256 * 1024


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MCP_BROWSER_",
        env_nested_delimiter="__",
        extra="ignore",
    )

    server: ServerConfig = Field(default_factory=ServerConfig)
    browser: BrowserConfig = Field(default_factory=BrowserConfig)
    recording: RecordingConfig = Field(default_factory=RecordingConfig)
    sessions: SessionConfig = Field(default_factory=SessionConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)


def _load_toml(path: Path | str | None) -> dict[str, Any]:
    if path is None:
        return {}
    config_path = Path(path)
    if not config_path.exists():
        return {}
    with config_path.open("rb") as handle:
        return tomllib.load(handle)


def load_config(path: Path | str | None = None) -> AppConfig:
    """Load config from TOML plus environment overrides."""
    return AppConfig(**_load_toml(path))
