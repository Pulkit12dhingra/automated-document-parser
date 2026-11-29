"""Tests for opt-in structured logging and correlation context."""

from __future__ import annotations

import json
import logging
from io import StringIO

import pytest

from automated_document_parser.logging_config import (
    HumanLogFormatter,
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


def test_json_formatter_redacts_secrets_and_sensitive_fields():
    record = logging.LogRecord(
        "automated_document_parser.api",
        logging.INFO,
        __file__,
        1,
        "request received api_key=super-secret Authorization: Bearer token-value",
        (),
        None,
    )
    record.event = "request_received"
    record.document_content = "private document text"
    record.safe_count = 2
    payload = json.loads(JsonLogFormatter().format(record))
    assert "super-secret" not in json.dumps(payload)
    assert "token-value" not in json.dumps(payload)
    assert "private document text" not in json.dumps(payload)
    assert payload["document_content"] == "[REDACTED]"
    assert payload["safe_count"] == 2


def test_human_formatter_is_readable_and_redacts_secrets():
    record = logging.LogRecord(
        "automated_document_parser.worker",
        logging.WARNING,
        __file__,
        1,
        "retrying password=hunter2",
        (),
        None,
    )
    record.event = "job_retry_scheduled"
    record.correlation_id = "job-123"
    rendered = HumanLogFormatter().format(record)
    assert "WARNING" in rendered
    assert "job_retry_scheduled" in rendered
    assert "job-123" in rendered
    assert "hunter2" not in rendered
    assert "[REDACTED]" in rendered


def test_configure_logging_switches_format_without_duplicate_handlers():
    logger = logging.getLogger("automated_document_parser")
    original_handlers = list(logger.handlers)
    original_level = logger.level
    original_propagate = logger.propagate
    stream = StringIO()
    try:
        configure_logging("INFO", stream=stream, log_format="human")
        logger.info("human event", extra={"event": "human_test"})
        assert "human_test" in stream.getvalue()
        assert (
            len([h for h in logger.handlers if getattr(h, "_adp_handler", False)]) == 1
        )
        with pytest.raises(ValueError, match="log_format"):
            configure_logging(log_format="xml")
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
