"""Examples for automatic file dispatch, normalized results and file guardrails.

Run from the repository root: python examples/parsing_formats_and_limits.py
Uses only core dependencies plus python-docx (already required by the package).
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from docx import Document as WordDocument

from automated_document_parser import (
    DocumentParser,
    DocumentProcessor,
    FileResourceLimits,
    load_document,
)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="adp-parsing-") as directory:
        root = Path(directory)
        (root / "notes.txt").write_text("Plain text\nSecond line", encoding="utf-8")
        (root / "notes.md").write_text("# Markdown\n\nA paragraph.", encoding="utf-8")
        (root / "records.csv").write_text(
            "name,amount\nAda,120\nGrace,240\n", encoding="utf-8"
        )
        (root / "payload.json").write_text(
            json.dumps({"records": [{"name": "Ada"}, {"name": "Grace"}]}),
            encoding="utf-8",
        )
        (root / "page.html").write_text(
            "<html><body><h1>Report</h1><p>HTML content.</p></body></html>",
            encoding="utf-8",
        )
        word = WordDocument()
        word.add_heading("Word report", level=1)
        word.add_paragraph("DOCX content with source structure.")
        word.save(root / "report.docx")

        # Compatibility API: LangChain Document objects.
        parser = DocumentParser()
        for path in sorted(root.iterdir()):
            docs = parser.parse(path)
            print(
                f"{path.suffix}: {len(docs)} LangChain document(s), {sum(len(d.page_content) for d in docs)} chars"
            )

        # New API: one normalized object with source, metadata and elements.
        processor = DocumentProcessor()
        parsed = processor.process(root / "report.docx")
        print("Normalized source:", parsed.source)
        print("Element types:", [element.element_type for element in parsed.elements])
        print("JSON serialization keys:", list(parsed.to_dict()))
        print("LangChain conversion:", len(parsed.to_langchain_documents()))

        # The low cap demonstrates preflight rejection before parsing.
        try:
            load_document(
                root / "notes.txt",
                resource_limits=FileResourceLimits(max_file_size_bytes=4),
            )
        except ValueError as error:
            print("Expected resource-limit rejection:", error)

        # Standard JSON parsing is core; jq expressions require the [json] extra.
        print("JSON loaded:", len(parser.parse(root / "payload.json")))


if __name__ == "__main__":
    main()
