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

__version__ = "0.2.0"
__all__ = [
    "ClassificationCandidate",
    "DocumentClassification",
    "DocumentElement",
    "DocumentIntelligence",
    "DocumentParser",
    "DocumentProcessor",
    "Evidence",
    "ExtractedEntity",
    "FieldExtraction",
    "FileLoader",
    "ParsedDocument",
    "RuleBasedSchemaExtractor",
    "SchemaExtractionBackend",
    "StructuredExtraction",
    "load_document",
]
