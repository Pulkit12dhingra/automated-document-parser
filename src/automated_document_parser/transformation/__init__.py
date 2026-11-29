"""Document chunking, normalization, deduplication and privacy tools."""

from .chunking import chunk_document
from .deduplication import detect_duplicates
from .models import (
    DocumentChunk,
    DuplicateGroup,
    DuplicateReport,
    PIIMatch,
    RedactionResult,
)
from .normalization import normalize_document, normalize_text
from .privacy import detect_pii, redact_document

__all__ = [
    "DocumentChunk",
    "DuplicateGroup",
    "DuplicateReport",
    "PIIMatch",
    "RedactionResult",
    "chunk_document",
    "detect_duplicates",
    "detect_pii",
    "normalize_document",
    "normalize_text",
    "redact_document",
]
