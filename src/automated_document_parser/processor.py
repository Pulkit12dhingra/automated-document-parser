"""High-level document processing API."""

from pathlib import Path
from typing import Any

from .core import DocumentParser
from .models import ParsedDocument


class DocumentProcessor:
    """Process files into the package's normalised document representation.

    ``DocumentParser`` remains the compatibility API returning LangChain
    documents. ``DocumentProcessor`` is the recommended entry point for new
    integrations that need one stable result object with source provenance.
    """

    def __init__(self, parser: DocumentParser | None = None) -> None:
        self.parser = parser or DocumentParser()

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
