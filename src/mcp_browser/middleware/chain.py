from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class ToolContext:
    request_id: str
    tool_name: str
    raw_args: dict[str, Any]
    validated_params: Any | None = None
    session: Any | None = None
    tab: Any | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


Handler = Callable[[ToolContext], Awaitable[Any]]
Middleware = Callable[[ToolContext, Handler], Awaitable[Any]]


def compose(middlewares: list[Middleware], terminal: Handler) -> Handler:
    async def call(context: ToolContext) -> Any:
        handler = terminal
        for middleware in reversed(middlewares):
            next_handler = handler

            async def wrapped(
                current: ToolContext,
                *,
                _middleware: Middleware = middleware,
                _next: Handler = next_handler,
            ) -> Any:
                return await _middleware(current, _next)

            handler = wrapped
        return await handler(context)

    return call
