"""Typed, evidence-preserving outputs for document intelligence."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class Evidence:
    """A traceable source span supporting an extracted value."""

    quote: str
    source: str
    element_index: int | None = None
    page_number: int | None = None
    bbox: tuple[float, float, float, float] | None = None
    start_offset: int | None = None
    end_offset: int | None = None


@dataclass(frozen=True, slots=True)
class ExtractedEntity:
    """A detected entity with a normalized value and source evidence."""

    entity_type: str
    value: str
    normalized_value: str
    confidence: float
    evidence: Evidence


@dataclass(frozen=True, slots=True)
class ClassificationCandidate:
    """One document type hypothesis and its supporting signals."""

    label: str
    confidence: float
    signals: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class DocumentClassification:
    """Ranked document type predictions."""

    label: str
    confidence: float
    candidates: tuple[ClassificationCandidate, ...] = ()
    method: str = "rules"


@dataclass(frozen=True, slots=True)
class FieldExtraction:
    """A schema field result, including its evidence and extraction status."""

    value: Any = None
    confidence: float = 0.0
    status: str = "missing"
    evidence: tuple[Evidence, ...] = ()


@dataclass(frozen=True, slots=True)
class StructuredExtraction:
    """Schema-shaped values and field-level evidence."""

    values: dict[str, Any]
    fields: dict[str, FieldExtraction]
    schema_name: str | None = None
    missing_required: tuple[str, ...] = ()
    method: str = "rules"

    def to_dict(self) -> dict[str, Any]:
        """Return values and evidence in a JSON-compatible structure."""
        return asdict(self)

    def to_json(self, *, indent: int | None = 2) -> str:
        """Serialize the structured extraction and provenance."""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)
