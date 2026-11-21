"""Tests for the license-safe offline document intelligence evaluator."""

import json

import pytest

from benchmarks.document_evaluation import (
    DEFAULT_DATASET,
    load_evaluation_dataset,
    run_document_evaluation_file,
)


def test_synthetic_document_evaluation_reports_per_case_metrics():
    report = run_document_evaluation_file(DEFAULT_DATASET)
    assert report["dataset_sha256"]
    assert report["license"] == "CC0-1.0"
    assert report["document_count"] == 3
    assert len(report["per_document"]) == 3
    assert set(report["metrics"]) >= {
        "text_character_error_rate_mean",
        "classification_accuracy",
        "entity_precision",
        "entity_recall",
        "entity_f1",
        "schema_field_exact_accuracy",
    }
    assert report["metrics"]["text_character_error_rate_mean"] == 0
    assert report["metrics"]["classification_accuracy"] == 1
    assert all(case["schema_fields"] for case in report["per_document"])


def test_evaluation_dataset_rejects_duplicate_ids(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(
        json.dumps(
            {
                "documents": [
                    {
                        "id": "same",
                        "content": "a",
                        "expected_text": "a",
                        "expected_classification": "x",
                        "schema": {},
                        "expected_fields": {},
                    },
                    {
                        "id": "same",
                        "content": "b",
                        "expected_text": "b",
                        "expected_classification": "x",
                        "schema": {},
                        "expected_fields": {},
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="unique"):
        load_evaluation_dataset(path)
