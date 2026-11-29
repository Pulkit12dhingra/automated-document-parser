"""Main DocumentParser class for automated document loading."""

import logging
from pathlib import Path

from langchain_core.documents import Document

from .config import SUPPORTED_EXTENSIONS
from .loaders.file_loaders import FileLoader
from .utils import get_file_info, is_supported_file

logger = logging.getLogger(__name__)


class DocumentParser:
    """
    Main class for automated document parsing.

    Automatically detects file type and loads documents using appropriate loaders.
    Designed for seamless integration with LangChain RAG pipelines.
    """

    def __init__(self):
        """Initialize the DocumentParser."""
        self.loaded_files: list[str] = []

    def parse(
        self,
        file_path: str | Path,
        pdf_loader_method: str = "pypdf",
        encoding: str = "utf-8",
        **kwargs,
    ) -> list[Document]:
        """
        Parse a document from file path.

        Args:
            file_path: Path to the document file
            pdf_loader_method: Method to use for PDF files (default: 'pypdf').
                Options: 'pypdf', 'unstructured', 'amazon_textract', 'mathpix',
                'pdfplumber', 'pdfplumber-layout', 'pypdfium2', 'pymupdf', 'pymupdf4llm', 'opendataloader'
            encoding: Encoding for text, CSV, HTML and JSON files (default: "utf-8").
            jq_schema: Optional jq expression for selecting JSON values. Custom
                expressions require the ``json`` extra; the default ``.`` does not.
            text_content: Treat selected JSON strings as document text rather than
                serialising them as JSON.
            resource_limits: Optional ``FileResourceLimits`` preflight caps. The
                default limits apply unless ``None`` is supplied explicitly.
            **kwargs: Additional backend-specific keyword arguments for PDF loading.

        Returns:
            List of LangChain Document objects

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file type is unsupported
            ImportError: If an optional backend dependency is missing.
            RuntimeError: If parsing fails.

        Example:
            >>> parser = DocumentParser()
            >>> # Basic usage with auto-detection
            >>> docs = parser.parse("document.pdf")
            >>> # Specify PDF loading method
            >>> docs = parser.parse("document.pdf", pdf_loader_method="pdfplumber")
            >>> # Pass additional parameters
            >>> docs = parser.parse("math.pdf", pdf_loader_method="mathpix",
            ...                     mathpix_app_id="id", mathpix_app_key="key")
        """
        if not is_supported_file(file_path):
            path = Path(file_path)
            raise ValueError(
                f"Unsupported file type: {path.suffix}. "
                f"Supported types: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            )

        loader = FileLoader(
            file_path,
            pdf_loader_method=pdf_loader_method,
            encoding=encoding,
            **kwargs,
        )
        documents = loader.load()

        # Track loaded files
        self.loaded_files.append(str(Path(file_path).resolve()))

        # Add file metadata to documents
        file_info = get_file_info(file_path)
        for doc in documents:
            doc.metadata.update(
                {
                    "source": file_info["absolute_path"],
                    "file_name": file_info["name"],
                    "file_type": file_info["extension"],
                }
            )

        logger.info(f"Parsed {len(documents)} documents from {file_path}")
        return documents

    def parse_multiple(
        self,
        file_paths: list[str | Path],
        pdf_loader_method: str = "pypdf",
        encoding: str = "utf-8",
        strict: bool = False,
        **kwargs,
    ) -> dict[str, list[Document]]:
        """
        Parse multiple documents with automatic file type detection.

        Args:
            file_paths: List of file paths
            pdf_loader_method: Method to use for PDF files (default: 'pypdf').
                Options: 'pypdf', 'unstructured', 'amazon_textract', 'mathpix',
                'pdfplumber', 'pdfplumber-layout', 'pypdfium2', 'pymupdf', 'pymupdf4llm', 'opendataloader'
            encoding: Encoding for text, CSV, HTML and JSON files (default: "utf-8").
            strict: Re-raise the first error instead of recording an empty result.
            jq_schema: Optional jq expression for selecting JSON values.
            text_content: Treat selected JSON strings as document text.
            **kwargs: Additional backend-specific keyword arguments for PDF loading.

        Returns:
            Dictionary mapping file paths to their loaded documents

        Example:
            >>> parser = DocumentParser()
            >>> # Auto-detect all file types with default settings
            >>> results = parser.parse_multiple(["doc1.pdf", "doc2.txt", "data.csv"])
            >>> # Specify PDF method for all PDFs
            >>> results = parser.parse_multiple(
            ...     ["doc1.pdf", "doc2.pdf", "data.csv"],
            ...     pdf_loader_method="pdfplumber"
            ... )
            >>> for file, docs in results.items():
            ...     print(f"{file}: {len(docs)} documents")
        """
        results = {}
        for file_path in file_paths:
            try:
                documents = self.parse(
                    file_path,
                    pdf_loader_method=pdf_loader_method,
                    encoding=encoding,
                    **kwargs,
                )
                results[str(file_path)] = documents
            except Exception:
                logger.exception("Failed to parse %s", file_path)
                if strict:
                    raise
                results[str(file_path)] = []

        return results

    def get_loaded_files(self) -> list[str]:
        """
        Get list of successfully loaded files.

        Returns:
            List of file paths that were successfully loaded
        """
        return self.loaded_files.copy()
