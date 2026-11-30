"""Offline evaluation of document parsing and intelligence quality."""

from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path
from typing import Any

from automated_document_parser import DocumentProcessor

DEFAULT_DATASET = Path(__file__).parent / "data" / "document_intelligence_v1.json"


def _validate_dataset(dataset: Any) -> None:
    if (
        not isinstance(dataset, dict)
        or not isinstance(dataset.get("documents"), list)
        or not dataset["documents"]
    ):
        raise ValueError("evaluation dataset must contain a non-empty documents list")
    seen: set[str] = set()
    for item in dataset["documents"]:
        if not isinstance(item, dict):
            raise TypeError("each evaluation document must be an object")
        identifier = item.get("id")
        if (
            not isinstance(identifier, str)
            or not identifier.strip()
            or identifier in seen
        ):
            raise ValueError("evaluation document IDs must be unique non-empty strings")
        for field in ("content", "expected_text", "expected_classification"):
            if not isinstance(item.get(field), str):
                raise TypeError(f"document {identifier} needs string field {field}")
        if not isinstance(item.get("schema"), dict) or not isinstance(
            item.get("expected_fields"), dict
        ):
            raise TypeError(
                f"document {identifier} needs schema and expected_fields objects"
            )
        expected_entities = item.get("expected_entities", [])
        if not isinstance(expected_entities, list):
            raise TypeError(f"document {identifier} expected_entities must be a list")
        for entity in expected_entities:
            if (
                not isinstance(entity, dict)
                or not isinstance(entity.get("type"), str)
                or not isinstance(entity.get("value"), str)
            ):
                raise TypeError(
                    f"document {identifier} entities need string type and value fields"
                )
        seen.add(identifier)


def load_evaluation_dataset(
    path: str | Path = DEFAULT_DATASET,
) -> tuple[dict[str, Any], str]:
    raw = Path(path).read_bytes()
    try:
        dataset = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid document evaluation JSON: {path}") from exc
    _validate_dataset(dataset)
    return dataset, hashlib.sha256(raw).hexdigest()


def _character_error_rate(expected: str, actual: str) -> float:
    """Compute normalized Levenshtein distance without optional dependencies."""
    if not expected:
        return 0.0 if not actual else 1.0
    previous = list(range(len(actual) + 1))
    for row, expected_char in enumerate(expected, 1):
        current = [row]
        for column, actual_char in enumerate(actual, 1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[column] + 1,
                    previous[column - 1] + (expected_char != actual_char),
                )
            )
        previous = current
    return previous[-1] / len(expected)


def run_document_evaluation(
    dataset: dict[str, Any], *, dataset_sha256: str | None = None
) -> dict[str, Any]:
    _validate_dataset(dataset)
    processor = DocumentProcessor()
    cases: list[dict[str, Any]] = []
    text_errors: list[float] = []
    classifications: list[bool] = []
    expected_entities: set[tuple[str, str, str]] = set()
    predicted_entities: set[tuple[str, str, str]] = set()
    field_correct = 0
    field_total = 0

    with tempfile.TemporaryDirectory(prefix="adp-eval-") as temporary:
        root = Path(temporary)
        for item in dataset["documents"]:
            path = root / f"{item['id']}.txt"
            path.write_text(item["content"], encoding="utf-8")
            document = processor.process(path)
            text_error = _character_error_rate(item["expected_text"], document.content)
            classification = processor.classify(document).label
            entity_results = processor.extract_entities(document)
            extraction = processor.extract(document, item["schema"])

            text_errors.append(text_error)
            classification_ok = classification == item["expected_classification"]
            classifications.append(classification_ok)

            for entity in item.get("expected_entities", []):
                expected_entities.add((item["id"], entity["type"], entity["value"]))
            for entity in entity_results:
                predicted_entities.add(
                    (item["id"], entity.entity_type, entity.normalized_value)
                )

            fields: dict[str, dict[str, Any]] = {}
            for name, expected in item["expected_fields"].items():
                actual = extraction.values.get(name)
                correct = actual == expected
                field_correct += int(correct)
                field_total += 1
                fields[name] = {
                    "expected": expected,
                    "actual": actual,
                    "correct": correct,
                    "status": extraction.fields[name].status,
                }

            cases.append(
                {
                    "document_id": item["id"],
                    "text_character_error_rate": round(text_error, 6),
                    "classification": {
                        "expected": item["expected_classification"],
                        "actual": classification,
                        "correct": classification_ok,
                    },
                    "schema_fields": fields,
                    "entity_counts": {
                        "expected": len(item.get("expected_entities", [])),
                        "predicted": len(entity_results),
                    },
                    "extraction_method": extraction.method,
                }
            )

    true_positives = len(expected_entities & predicted_entities)
    false_positives = len(predicted_entities - expected_entities)
    false_negatives = len(expected_entities - predicted_entities)
    precision = (
        true_positives / (true_positives + false_positives)
        if true_positives + false_positives
        else 0.0
    )
    recall = (
        true_positives / (true_positives + false_negatives)
        if true_positives + false_negatives
        else 0.0
    )
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "dataset_name": dataset.get("dataset_name", "unnamed"),
        "dataset_version": dataset.get("version"),
        "dataset_sha256": dataset_sha256,
        "provenance": dataset.get("provenance"),
        "license": dataset.get("license"),
        "document_count": len(cases),
        "metrics": {
            "text_character_error_rate_mean": round(
                sum(text_errors) / len(text_errors), 6
            ),
            "classification_accuracy": round(
                sum(classifications) / len(classifications), 6
            ),
            "entity_precision": round(precision, 6),
            "entity_recall": round(recall, 6),
            "entity_f1": round(f1, 6),
            "entity_true_positives": true_positives,
            "entity_false_positives": false_positives,
            "entity_false_negatives": false_negatives,
            "schema_field_exact_accuracy": round(field_correct / field_total, 6)
            if field_total
            else None,
            "schema_fields_correct": field_correct,
            "schema_fields_total": field_total,
        },
        "per_document": cases,
        "limitations": [
            "The versioned corpus contains three synthetic plain-text examples and is a reproducibility smoke benchmark, not a representative production-quality claim.",
            "Character error rate is exact character-level edit distance; format-specific OCR quality requires a separately licensed and human-verified corpus.",
            "Entity and schema metrics use exact normalized-value matches; semantic equivalence is not inferred.",
            "A missing expected field is scored as incorrect; no-ground-truth cases must be omitted rather than counted as failures.",
        ],
    }


def run_document_evaluation_file(path: str | Path = DEFAULT_DATASET) -> dict[str, Any]:
    dataset, fingerprint = load_evaluation_dataset(path)
    return run_document_evaluation(dataset, dataset_sha256=fingerprint)
