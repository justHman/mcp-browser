from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from mcp_browser.errors import ErrorCode, McpBrowserError


@dataclass(slots=True)
class _QueueJob:
    factory: Callable[[], Awaitable[Any]]
    future: asyncio.Future[Any]


class SessionQueue:
    def __init__(self, *, maxsize: int = 100) -> None:
        self._queue: asyncio.Queue[_QueueJob | None] = asyncio.Queue(maxsize=maxsize)
        self._worker: asyncio.Task[None] | None = None
        self._closed = False

    async def start(self) -> None:
        if self._worker is None or self._worker.done():
            self._closed = False
            self._worker = asyncio.create_task(self._consume(), name="mcp-browser-session-queue")

    async def stop(self) -> None:
        if self._closed:
            return
        self._closed = True
        await self._queue.put(None)
        if self._worker is not None:
            await self._worker

    async def run(self, factory: Callable[[], Awaitable[Any]]) -> Any:
        if self._closed:
            raise McpBrowserError(ErrorCode.QUEUE_CLOSED, "Session queue is closed")
        await self.start()
        loop = asyncio.get_running_loop()
        future: asyncio.Future[Any] = loop.create_future()
        try:
            self._queue.put_nowait(_QueueJob(factory=factory, future=future))
        except asyncio.QueueFull as exc:
            raise McpBrowserError(ErrorCode.QUEUE_FULL, "Session queue is full") from exc
        return await future

    async def _consume(self) -> None:
        while True:
            job = await self._queue.get()
            if job is None:
                return
            if job.future.cancelled():
                continue
            try:
                result = await job.factory()
            except Exception as exc:  # noqa: BLE001 - preserve tool exceptions at boundary.
                if not job.future.done():
                    job.future.set_exception(exc)
            else:
                if not job.future.done():
                    job.future.set_result(result)
