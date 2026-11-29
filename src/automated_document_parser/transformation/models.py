"""Typed results for document transformation and privacy operations."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..models import ParsedDocument


@dataclass(frozen=True, slots=True)
class DocumentChunk:
    """A chunk with source offsets and structural provenance."""

    content: str
    chunk_index: int
    source: str
    start_offset: int
    end_offset: int
    page_numbers: tuple[int, ...] = ()
    element_indices: tuple[int, ...] = ()
    element_types: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DuplicateGroup:
    """A set of repeated or near-repeated elements."""

    representative_index: int
    duplicate_indices: tuple[int, ...]
    similarity: float
    exact: bool


@dataclass(frozen=True, slots=True)
class DuplicateReport:
    """Duplicate groups and the comparison policy used."""

    groups: tuple[DuplicateGroup, ...]
    compared_count: int
    threshold: float
    method: str = "sequence-matcher"


@dataclass(frozen=True, slots=True)
class PIIMatch:
    """A detected sensitive span in the original document."""

    category: str
    value: str
    start_offset: int
    end_offset: int
    confidence: float
    source: str
    element_index: int | None = None
    page_number: int | None = None


@dataclass(frozen=True, slots=True)
class RedactionResult:
    """A redacted copy and the detection metadata, without original values."""

    content: str
    redacted_document: ParsedDocument
    redactions: tuple[dict[str, Any], ...]
    redaction_count: int
    source: str
    replacement: str
