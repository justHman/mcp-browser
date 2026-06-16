"""MCP FastMCP application — registers 16 tools."""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from mcp_browser.config import AppConfig
from mcp_browser.server import McpBrowserServer


def create_mcp_app(config: AppConfig | None = None) -> FastMCP:
    app_config = config or AppConfig()
    backend = McpBrowserServer(config=app_config)
    app = FastMCP("mcp-browser")
    app._mcp_browser_backend = backend  # type: ignore[attr-defined]

    for spec in backend.tool_registry.all_specs():
        app.add_tool(
            _make_dispatch_tool(backend, spec.name),
            name=spec.name,
            description=spec.description,
        )

    return app


def _make_dispatch_tool(backend: McpBrowserServer, tool_name: str):
    async def dispatch_tool(arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        return await backend.dispatch(tool_name, dict(arguments or {}))

    dispatch_tool.__name__ = tool_name
    dispatch_tool.__doc__ = f"Dispatch `{tool_name}` through mcp-browser."
    return dispatch_tool
