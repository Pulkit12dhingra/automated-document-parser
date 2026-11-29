"""Native pypdfium2 backend for page-preserving PDF text extraction."""

import logging

from langchain_core.documents import Document

from .base import BasePDFLoader

logger = logging.getLogger(__name__)


class PyPDFium2Loader(BasePDFLoader):
    """Extract one LangChain document per page using pypdfium2 directly.

    This loader intentionally uses pypdfium2 rather than depending on
    ``langchain-community`` for a local PDF parsing backend.
    """

    def load(self) -> list[Document]:
        """Extract page text and document metadata from a local PDF file."""
        try:
            import pypdfium2 as pdfium
        except ImportError as exc:
            raise ImportError(
                "pypdfium2 is required. Install with: "
                "pip install 'automated-document-parser[pdfium]'"
            ) from exc

        pdf = None
        documents: list[Document] = []
        try:
            pdf = pdfium.PdfDocument(
                str(self.file_path), password=self.kwargs.get("password")
            )
            pdf_metadata = pdf.get_metadata_dict(skip_empty=True) or {}
            total_pages = len(pdf)
            for page_number in range(total_pages):
                page = pdf[page_number]
                text_page = None
                try:
                    text_page = page.get_textpage()
                    page_text = text_page.get_text_range() or ""
                    documents.append(
                        Document(
                            page_content=page_text,
                            metadata={
                                "source": str(self.file_path),
                                "page": page_number,
                                "page_number": page_number,
                                "total_pages": total_pages,
                                "pdf_metadata": dict(pdf_metadata),
                                "page_width": float(page.get_size()[0]),
                                "page_height": float(page.get_size()[1]),
                                "extraction_method": "pypdfium2",
                            },
                        )
                    )
                finally:
                    if text_page is not None:
                        text_page.close()
                    page.close()
            logger.info("Loaded %s pages with pypdfium2", len(documents))
            return documents
        except Exception as exc:
            logger.exception("Error loading PDF with pypdfium2")
            raise RuntimeError(f"Failed to load PDF with pypdfium2: {exc}") from exc
        finally:
            if pdf is not None:
                pdf.close()

    @staticmethod
    def get_install_command() -> str:
        """Return the installation command for the native PDFium backend."""
        return "pip install 'automated-document-parser[pdfium]'"
