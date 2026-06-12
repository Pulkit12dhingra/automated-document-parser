"""Automated Document Parser - Intelligent document loading for LangChain."""

from .core import DocumentParser
from .intelligence import (
    ClassificationCandidate,
    DocumentClassification,
    DocumentIntelligence,
    Evidence,
    ExtractedEntity,
    FieldExtraction,
    RuleBasedSchemaExtractor,
    SchemaExtractionBackend,
    StructuredExtraction,
)
from .loaders import FileLoader, load_document
from .models import DocumentElement, ParsedDocument
from .processor import DocumentProcessor
from .transformation import (
    DocumentChunk,
    DuplicateGroup,
    DuplicateReport,
    PIIMatch,
    RedactionResult,
    chunk_document,
    detect_duplicates,
    detect_pii,
    normalize_document,
    normalize_text,
    redact_document,
)

__version__ = "0.2.0"
__all__ = [
    "ClassificationCandidate",
    "DocumentChunk",
    "DocumentClassification",
    "DocumentElement",
    "DocumentIntelligence",
    "DocumentParser",
    "DocumentProcessor",
    "DuplicateGroup",
    "DuplicateReport",
    "Evidence",
    "ExtractedEntity",
    "FieldExtraction",
    "FileLoader",
    "PIIMatch",
    "ParsedDocument",
    "RedactionResult",
    "RuleBasedSchemaExtractor",
    "SchemaExtractionBackend",
    "StructuredExtraction",
    "chunk_document",
    "detect_duplicates",
    "detect_pii",
    "load_document",
    "normalize_document",
    "normalize_text",
    "redact_document",
]
