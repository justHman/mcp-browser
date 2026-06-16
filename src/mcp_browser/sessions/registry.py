from __future__ import annotations

import asyncio

from mcp_browser.errors import ErrorCode, McpBrowserError
from mcp_browser.sessions.models import BrowserSession, SessionState


class SessionRegistry:
    def __init__(self) -> None:
        self._sessions: dict[str, BrowserSession] = {}
        self._default_id: str | None = None
        self._lock = asyncio.Lock()

    async def add(self, session: BrowserSession) -> BrowserSession:
        async with self._lock:
            self._sessions[session.session_id] = session
            if self._default_id is None:
                self._default_id = session.session_id
            elif self._default_id and len(self._active_ids()) > 1:
                self._default_id = None
            return session

    async def get(self, session_id: str | None = None) -> BrowserSession:
        async with self._lock:
            resolved_id = session_id or self._resolve_default_locked()
            try:
                session = self._sessions[resolved_id]
            except KeyError as exc:
                raise McpBrowserError(
                    ErrorCode.SES_NOT_FOUND,
                    f"Session not found: {resolved_id}",
                    hint="Call browser_list to inspect active sessions.",
                ) from exc
            if not session.is_active:
                raise McpBrowserError(
                    ErrorCode.SES_CLOSED,
                    f"Session is not active: {resolved_id}",
                    details={"state": session.state.value},
                )
            return session

    async def set_default(self, session_id: str) -> None:
        async with self._lock:
            if session_id not in self._sessions:
                raise McpBrowserError(ErrorCode.SES_NOT_FOUND, f"Session not found: {session_id}")
            self._default_id = session_id

    async def close(self, session_id: str) -> None:
        async with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                raise McpBrowserError(ErrorCode.SES_NOT_FOUND, f"Session not found: {session_id}")
            session.state = SessionState.STALE
            if self._default_id == session_id:
                self._default_id = None

    async def list(self) -> list[BrowserSession]:
        async with self._lock:
            return list(self._sessions.values())

    def _active_ids(self) -> list[str]:
        return [
            session_id
            for session_id, session in self._sessions.items()
            if session.state is SessionState.ACTIVE
        ]

    def _resolve_default_locked(self) -> str:
        if self._default_id:
            return self._default_id
        active_ids = self._active_ids()
        if len(active_ids) == 1:
            return active_ids[0]
        if not active_ids:
            raise McpBrowserError(
                ErrorCode.SES_NOT_FOUND,
                "No active browser sessions",
                hint="Call browser_launch or browser_attach first.",
            )
        raise McpBrowserError(
            ErrorCode.SES_AMBIGUOUS_DEFAULT,
            "More than one active session and no default session is set",
            hint="Call browser_set_default or pass session_id.",
            details={"active_sessions": active_ids},
        )
