"""Native PyPDF backend for page-preserving PDF text extraction."""

import logging

from langchain_core.documents import Document

from .base import BasePDFLoader

logger = logging.getLogger(__name__)


class PyPDFLoaderImpl(BasePDFLoader):
    """Extract one LangChain document per PDF page using pypdf."""

    def load(self) -> list[Document]:
        """Read the PDF and preserve page numbers and document metadata."""
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise ImportError(
                "PyPDF is required. Install with: pip install pypdf"
            ) from exc

        try:
            reader = PdfReader(
                str(self.file_path),
                strict=self.kwargs.get("strict", False),
                password=self.kwargs.get("password"),
            )
            total_pages = len(reader.pages)
            pdf_metadata = {
                str(key).lstrip("/"): str(value)
                for key, value in (reader.metadata or {}).items()
                if value is not None
            }
            documents = []
            for page_number, page in enumerate(reader.pages):
                documents.append(
                    Document(
                        page_content=page.extract_text() or "",
                        metadata={
                            "source": str(self.file_path),
                            "page": page_number,
                            "total_pages": total_pages,
                            "pdf_metadata": pdf_metadata,
                        },
                    )
                )
            logger.info("Loaded %s pages with pypdf", len(documents))
            return documents
        except Exception as exc:
            raise RuntimeError(f"Failed to load PDF {self.file_path}: {exc}") from exc

    def get_install_command(self) -> str:
        """Return the installation command for the native PyPDF backend."""
        return "pip install pypdf"
