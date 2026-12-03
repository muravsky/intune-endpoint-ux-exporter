"""Structured JSON logging configuration."""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any


class JsonFormatter(logging.Formatter):
    SENSITIVE_KEYS = frozenset(
        {"authorization", "client_secret", "access_token", "token", "password"}
    )

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        extra = getattr(record, "structured", None)
        if isinstance(extra, dict):
            payload.update(self._redact(extra))
        return json.dumps(payload, default=str)

    def _redact(self, data: dict[str, Any]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key, value in data.items():
            if key.lower() in self.SENSITIVE_KEYS:
                out[key] = "[REDACTED]"
            elif isinstance(value, dict):
                out[key] = self._redact(value)
            else:
                out[key] = value
        return out


def configure_logging(level: str) -> None:
    root = logging.getLogger()
    root.handlers.clear()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    root.setLevel(level.upper())


def log_event(logger: logging.Logger, message: str, **fields: Any) -> None:
    logger.info(message, extra={"structured": fields})


def mask_secret(value: str | None) -> str:
    if not value:
        return "[NOT SET]"
    if len(value) <= 4:
        return "****"
    return f"{value[:2]}...{value[-2:]}"