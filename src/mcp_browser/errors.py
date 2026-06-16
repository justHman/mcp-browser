from __future__ import annotations

from enum import Enum
from typing import Any


class ErrorCode(str, Enum):
    SES_NOT_FOUND = "SES_NOT_FOUND"
    SES_AMBIGUOUS_DEFAULT = "SES_AMBIGUOUS_DEFAULT"
    SES_CLOSED = "SES_CLOSED"
    TAB_NOT_FOUND = "TAB_NOT_FOUND"
    ELEMENT_REF_NOT_FOUND = "ELEMENT_REF_NOT_FOUND"
    CDP_TIMEOUT = "CDP_TIMEOUT"
    CDP_ERROR = "CDP_ERROR"
    QUEUE_CLOSED = "QUEUE_CLOSED"
    QUEUE_FULL = "QUEUE_FULL"
    TOOL_NOT_FOUND = "TOOL_NOT_FOUND"
    TOOL_VALIDATION_FAILED = "TOOL_VALIDATION_FAILED"
    SECURITY_DISABLED = "SECURITY_DISABLED"
    ADAPTER_CAPABILITY_UNSUPPORTED = "ADAPTER_CAPABILITY_UNSUPPORTED"


MCP_ERROR_RANGE: dict[ErrorCode, int] = {
    ErrorCode.SES_NOT_FOUND: -32001,
    ErrorCode.SES_AMBIGUOUS_DEFAULT: -32002,
    ErrorCode.SES_CLOSED: -32003,
    ErrorCode.TAB_NOT_FOUND: -32011,
    ErrorCode.ELEMENT_REF_NOT_FOUND: -32012,
    ErrorCode.CDP_TIMEOUT: -32021,
    ErrorCode.CDP_ERROR: -32022,
    ErrorCode.QUEUE_CLOSED: -32031,
    ErrorCode.QUEUE_FULL: -32032,
    ErrorCode.TOOL_NOT_FOUND: -32041,
    ErrorCode.TOOL_VALIDATION_FAILED: -32042,
    ErrorCode.SECURITY_DISABLED: -32051,
    ErrorCode.ADAPTER_CAPABILITY_UNSUPPORTED: -32061,
}


class McpBrowserError(Exception):
    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        hint: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.details = details or {}

    @property
    def mcp_code(self) -> int:
        return MCP_ERROR_RANGE[self.code]

    def to_payload(self, *, request_id: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "error": {
                "code": self.code.value,
                "mcp_code": self.mcp_code,
                "message": self.message,
                "details": self.details,
            }
        }
        if self.hint:
            payload["error"]["hint"] = self.hint
        if request_id:
            payload["request_id"] = request_id
        return payload
