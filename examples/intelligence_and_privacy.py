"""Examples for classification, evidence extraction and privacy transformations.

Run: python examples/intelligence_and_privacy.py
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from automated_document_parser import DocumentProcessor


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="adp-intelligence-") as directory:
        source = Path(directory) / "invoice.txt"
        source.write_text(
            """INVOICE
Invoice Number: INV-2026-0042
Invoice Date: 2026-11-15
Vendor: Northwind Office Supplies
Contact Person: Alex Morgan
Email: billing@example.com
Phone: +1 415 555 0134
Total: INR 14,160.00

Payment terms: Net 30 days.
Payment terms: Net 30 days.
""",
            encoding="utf-8",
        )
        processor = DocumentProcessor()
        document = processor.process(source)

        classification = processor.classify(document, top_k=3)
        print("Classification:", classification.label)
        print(
            "Candidates:",
            [
                (item.label, item.confidence, item.signals)
                for item in classification.candidates
            ],
        )

        entities = processor.extract_entities(document)
        for entity in entities:
            print("Entity:", entity.entity_type, entity.normalized_value)
            print("Evidence quote:", entity.evidence.quote)
            print(
                "Evidence offsets:",
                entity.evidence.start_offset,
                entity.evidence.end_offset,
            )

        schema = {
            "type": "object",
            "properties": {
                "invoice_number": {"type": "string"},
                "vendor": {"type": "string"},
                "total": {"type": "number"},
            },
            "required": ["invoice_number", "total"],
        }
        extraction = processor.extract(document, schema)
        print("Extracted values:", json.dumps(extraction.values, indent=2))
        print(
            "Field evidence:",
            {
                name: field.evidence[0].quote
                for name, field in extraction.fields.items()
                if field.evidence
            },
        )
        print("Missing required:", extraction.missing_required)

        # Character chunks preserve source provenance and offsets.
        chunks = processor.chunk(document, max_chars=120, overlap=15)
        print(
            "Character chunks:",
            [
                (chunk.chunk_index, chunk.start_offset, chunk.end_offset)
                for chunk in chunks
            ],
        )

        # A lightweight tokenizer callable demonstrates token-budget chunking
        # without downloading a tokenizer model.
        token_chunks = processor.chunk_by_tokens(
            document,
            tokenizer=lambda text: len(text.split()),
            max_tokens=24,
            overlap_tokens=4,
        )
        print("Token chunks:", len(token_chunks))

        normalized = processor.normalize(document)
        print("Normalized document differs:", normalized.content != document.content)
        duplicates = processor.find_duplicates(normalized, threshold=0.9)
        print("Duplicate groups:", len(duplicates.groups))

        matches = processor.detect_pii(document)
        print("PII categories:", sorted({match.category for match in matches}))
        redaction = processor.redact(document, categories=("email", "phone"))
        print("Redaction count:", redaction.redaction_count)
        print("Redacted copy:", redaction.redacted_document.content)
        print("Original preserved:", "billing@example.com" in document.content)


if __name__ == "__main__":
    main()
