"""McpBrowserServer - thin facade over BrowserService."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from mcp_browser.config import AppConfig
from mcp_browser.errors import ErrorCode, McpBrowserError
from mcp_browser.services.browser import BrowserService
from mcp_browser.tools.registry import ToolRegistry


@dataclass(slots=True)
class McpBrowserServer:
    config: AppConfig = field(default_factory=AppConfig)
    browser: BrowserService = field(init=False)

    def __post_init__(self) -> None:
        self.browser = BrowserService(self.config)

    @property
    def tool_registry(self) -> ToolRegistry:
        return self.browser.tool_registry

    async def dispatch(self, tool_name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            return await self.browser.dispatch(tool_name, args or {})
        except McpBrowserError:
            raise
        except Exception as exc:
            raise McpBrowserError(
                ErrorCode.TOOL_VALIDATION_FAILED,
                f"Tool dispatch failed: {tool_name}",
                details={"error": str(exc)},
            ) from exc
