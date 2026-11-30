"""Compare PDF backends against a PDF supplied by the user.

Run: python examples/pdf_backends.py path/to/document.pdf
Optional OCR example:
python examples/pdf_backends.py path/to/scanned.pdf --ocr
Install only the extras and system tools needed by the selected backend.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from automated_document_parser import DocumentProcessor

BACKENDS = (
    "pypdf",
    "pymupdf",
    "pypdfium2",
    "pdfplumber",
    "pdfplumber-layout",
    "pymupdf4llm",
    "unstructured",
    "amazon_textract",
    "mathpix",
    "opendataloader",
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument(
        "--ocr",
        action="store_true",
        help="Enable Tesseract OCR fallback for pdfplumber-layout",
    )
    parser.add_argument("--image-output-dir", type=Path)
    args = parser.parse_args()
    if not args.pdf.is_file() or args.pdf.suffix.lower() != ".pdf":
        parser.error("pdf must be an existing .pdf file")

    processor = DocumentProcessor()
    for backend in BACKENDS:
        options = {}
        if backend == "pdfplumber-layout" and args.ocr:
            options.update(
                ocr_fallback=True, ocr_min_characters=20, ocr_languages="eng"
            )
        if backend == "pdfplumber-layout" and args.image_output_dir:
            options["image_output_dir"] = str(args.image_output_dir / backend)
        try:
            result = processor.process(args.pdf, pdf_loader_method=backend, **options)
            print(
                f"{backend}: OK, {len(result.content)} chars, {len(result.elements)} elements"
            )
        except (ImportError, RuntimeError, ValueError, OSError) as error:
            print(f"{backend}: unavailable or failed: {type(error).__name__}: {error}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
