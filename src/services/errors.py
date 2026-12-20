"""Unified tool/API error type for M3."""

from typing import Any, Dict, Optional

from .contracts import error_status


class ToolError(Exception):
    """Error mapped to a frozen M3 error code."""

    def __init__(
        self,
        code: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
        http_status: Optional[int] = None,
    ):
        self.code = str(code)
        self.message = str(message)
        self.details = details
        self.http_status = int(http_status) if http_status is not None else error_status(self.code)
        super().__init__("%s: %s" % (self.code, self.message))

    def to_error_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"code": self.code, "message": self.message}
        if self.details:
            payload["details"] = self.details
        return payload