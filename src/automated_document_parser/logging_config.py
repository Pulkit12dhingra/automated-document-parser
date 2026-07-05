"""Structured logging helpers for applications using Automated Document Parser."""

from __future__ import annotations

import json
import logging
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar, Token
from datetime import UTC, datetime
from typing import IO, Any

correlation_id_var: ContextVar[str | None] = ContextVar(
    "adp_correlation_id", default=None
)

_STANDARD_FIELDS = {
    "name",
    "msg",
    "args",
    "levelname",
    "levelno",
    "pathname",
    "filename",
    "module",
    "exc_info",
    "exc_text",
    "stack_info",
    "lineno",
    "funcName",
    "created",
    "msecs",
    "relativeCreated",
    "thread",
    "threadName",
    "processName",
    "process",
    "message",
    "taskName",
}


class CorrelationIdFilter(logging.Filter):
    """Attach the current request/job correlation ID to each log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.correlation_id = correlation_id_var.get()
        return True


class JsonLogFormatter(logging.Formatter):
    """Render one JSON object per log record with structured context fields."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        correlation_id = getattr(record, "correlation_id", None)
        if correlation_id:
            payload["correlation_id"] = correlation_id
        for key, value in record.__dict__.items():
            if (
                key not in _STANDARD_FIELDS
                and key not in payload
                and not key.startswith("_")
            ):
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        if record.stack_info:
            payload["stack"] = self.formatStack(record.stack_info)
        return json.dumps(
            payload, ensure_ascii=False, default=str, separators=(",", ":")
        )


def configure_logging(
    level: str | int = "INFO", *, stream: IO[str] | None = None
) -> None:
    """Configure package JSON logs; safe to call repeatedly.

    The library never configures the root logger. Applications opt in at their
    process boundary (for example, the CLI or service entry point).
    """
    resolved_level = (
        getattr(logging, level.upper(), None) if isinstance(level, str) else level
    )
    if not isinstance(resolved_level, int):
        raise ValueError(f"Unsupported log level: {level!r}")  # noqa: TRY004
    package_logger = logging.getLogger("automated_document_parser")
    package_logger.setLevel(resolved_level)
    package_logger.propagate = False
    handler = next(
        (
            item
            for item in package_logger.handlers
            if getattr(item, "_adp_json_handler", False)
        ),
        None,
    )
    if handler is not None and getattr(handler.stream, "closed", False):
        package_logger.removeHandler(handler)
        handler.close()
        handler = None
    if handler is None:
        handler = logging.StreamHandler(stream or sys.stderr)
        handler._adp_json_handler = True  # type: ignore[attr-defined]
        handler.addFilter(CorrelationIdFilter())
        handler.setFormatter(JsonLogFormatter())
        package_logger.addHandler(handler)
    elif stream is not None and handler.stream is not stream:
        handler.setStream(stream)


@contextmanager
def correlation_context(value: str) -> Iterator[None]:
    """Temporarily bind a correlation ID to logs in the current context."""
    token: Token[str | None] = correlation_id_var.set(value)
    try:
        yield
    finally:
        correlation_id_var.reset(token)


def get_correlation_id() -> str | None:
    """Return the current request/job correlation ID, if one is bound."""
    return correlation_id_var.get()
