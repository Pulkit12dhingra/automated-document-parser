"""Tests for opt-in structured logging and correlation context."""

from __future__ import annotations

import json
import logging
from io import StringIO

import pytest

from automated_document_parser.logging_config import (
    JsonLogFormatter,
    configure_logging,
    correlation_context,
    get_correlation_id,
)


def test_json_formatter_emits_standard_and_structured_fields():
    record = logging.LogRecord(
        "automated_document_parser.ingestion",
        logging.INFO,
        __file__,
        42,
        "Document ingestion completed",
        (),
        None,
    )
    record.event = "ingestion_completed"
    record.duration_ms = 12.5
    record.correlation_id = "trace-123"

    payload = json.loads(JsonLogFormatter().format(record))

    assert payload["level"] == "INFO"
    assert payload["message"] == "Document ingestion completed"
    assert payload["event"] == "ingestion_completed"
    assert payload["duration_ms"] == 12.5
    assert payload["correlation_id"] == "trace-123"
    assert "timestamp" in payload


def test_correlation_context_is_nested_and_restored():
    assert get_correlation_id() is None
    with correlation_context("request-1"):
        assert get_correlation_id() == "request-1"
        with correlation_context("job-2"):
            assert get_correlation_id() == "job-2"
        assert get_correlation_id() == "request-1"
    assert get_correlation_id() is None


def test_configure_logging_is_idempotent_and_writes_json():
    logger = logging.getLogger("automated_document_parser")
    original_handlers = list(logger.handlers)
    original_level = logger.level
    original_propagate = logger.propagate
    stream = StringIO()
    try:
        configure_logging("DEBUG", stream=stream)
        configure_logging("INFO", stream=stream)
        logger.info("structured event", extra={"event": "test_event", "count": 3})
        lines = stream.getvalue().splitlines()
        assert len(lines) == 1
        payload = json.loads(lines[0])
        assert payload["event"] == "test_event"
        assert payload["count"] == 3
        assert logger.level == logging.INFO
        assert logger.propagate is False
        assert (
            len([h for h in logger.handlers if getattr(h, "_adp_json_handler", False)])
            == 1
        )
    finally:
        for handler in list(logger.handlers):
            if handler not in original_handlers:
                logger.removeHandler(handler)
                handler.close()
        logger.setLevel(original_level)
        logger.propagate = original_propagate
        for handler in original_handlers:
            if handler not in logger.handlers:
                logger.addHandler(handler)


@pytest.mark.parametrize("level", ["not-a-level", ""])
def test_configure_logging_rejects_unknown_levels(level):
    with pytest.raises(ValueError, match="Unsupported log level"):
        configure_logging(level)
