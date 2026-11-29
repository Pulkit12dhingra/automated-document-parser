"""High-level document processing API."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .core import DocumentParser
from .intelligence import DocumentIntelligence
from .intelligence.extraction import SchemaExtractionBackend
from .intelligence.models import (
    DocumentClassification,
    ExtractedEntity,
    StructuredExtraction,
)
from .models import ParsedDocument


class DocumentProcessor:
    """Process files into the package's normalised document representation.

    ``DocumentParser`` remains the compatibility API returning LangChain
    documents. ``DocumentProcessor`` is the recommended entry point for new
    integrations that need one stable result object with source provenance.
    """

    def __init__(
        self,
        parser: DocumentParser | None = None,
        *,
        intelligence: DocumentIntelligence | None = None,
        schema_extractor: SchemaExtractionBackend | None = None,
    ) -> None:
        self.parser = parser or DocumentParser()
        self.intelligence = intelligence or DocumentIntelligence(schema_extractor)

    def process(
        self,
        file_path: str | Path,
        *,
        pdf_loader_method: str = "pypdf",
        encoding: str = "utf-8",
        **loader_options: Any,
    ) -> ParsedDocument:
        """Parse one file and return its normalised representation."""
        documents = self.parser.parse(
            file_path,
            pdf_loader_method=pdf_loader_method,
            encoding=encoding,
            **loader_options,
        )
        return ParsedDocument.from_documents(documents, file_path)

    def classify(
        self, document: ParsedDocument, *, top_k: int = 3
    ) -> DocumentClassification:
        """Classify an already parsed document using transparent local rules."""
        return self.intelligence.classify(document, top_k=top_k)

    def extract_entities(self, document: ParsedDocument) -> tuple[ExtractedEntity, ...]:
        """Extract common entities with page and text-span evidence."""
        return self.intelligence.extract_entities(document)

    def extract(
        self, document: ParsedDocument, schema: Mapping[str, Any]
    ) -> StructuredExtraction:
        """Extract a JSON-Schema-shaped payload with field-level evidence."""
        return self.intelligence.extract(document, schema)
