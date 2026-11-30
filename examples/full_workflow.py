"""Run a complete, local document-intelligence and retrieval workflow.

The example uses only the package's core dependencies. It creates temporary
sample documents and a temporary SQLite index; no API key or model download is
required. Run with ``python examples/full_workflow.py`` from the repository root.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from automated_document_parser import (
    DocumentIngestionPipeline,
    DocumentParser,
    DocumentProcessor,
    HashingEmbedder,
    IngestionConfig,
    SQLiteVectorStore,
    evaluate_retrieval,
)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="adp-example-") as temporary_dir:
        root = Path(temporary_dir)
        invoice = root / "invoice.txt"
        report = root / "report.txt"
        invoice.write_text(
            """INVOICE
Invoice Number: INV-2026-0042
Invoice Date: 2026-11-15
Vendor: Northwind Office Supplies
Contact Person: Alex Morgan
Email: billing@example.com
Phone: +1 415 555 0134
Subtotal: INR 12,000.00
Tax: INR 2,160.00
Total: INR 14,160.00
Payment terms: Net 30 days.
""",
            encoding="utf-8",
        )
        report.write_text(
            """QUARTERLY OPERATIONS REPORT

Executive Summary
The operations team reduced document processing time by 28 percent.

Findings
Automated intake improved invoice turnaround and reduced manual review.

Conclusion
Continue measuring processing time, extraction quality and exceptions.
""",
            encoding="utf-8",
        )

        # 1. Compatibility parser: LangChain Document output for existing apps.
        compatibility_docs = DocumentParser().parse(invoice)
        print(f"Compatibility parser: {len(compatibility_docs)} LangChain document(s)")

        # 2. Recommended API: stable ParsedDocument with source and elements.
        processor = DocumentProcessor()
        document = processor.process(invoice)
        print(
            f"Parsed {Path(document.source).name}: {len(document.content)} characters"
        )

        # 3. Deterministic, evidence-linked document intelligence.
        classification = processor.classify(document)
        print("Classification:", classification.label, classification.confidence)
        for entity in processor.extract_entities(document):
            print("Entity:", entity.entity_type, entity.normalized_value)
            print("  Evidence:", entity.evidence.quote)

        invoice_schema = {
            "title": "Invoice",
            "type": "object",
            "properties": {
                "invoice_number": {"type": "string"},
                "invoice_date": {"type": "string"},
                "vendor": {"type": "string"},
                "total": {"type": "number"},
            },
            "required": ["invoice_number", "total"],
        }
        extracted = processor.extract(document, invoice_schema)
        print("Schema extraction:", json.dumps(extracted.values, indent=2))
        print("Missing required fields:", extracted.missing_required)

        # 4. Structure-aware transformations are non-mutating.
        chunks = processor.chunk(document, max_chars=180, overlap=25)
        normalized = processor.normalize(document)
        duplicates = processor.find_duplicates(normalized)
        pii_matches = processor.detect_pii(document)
        redacted = processor.redact(document, categories=("email", "phone"))
        print("Chunks:", len(chunks), "duplicate groups:", len(duplicates.groups))
        print("PII categories:", [match.category for match in pii_matches])
        print(
            "Redacted copy contains email:",
            "billing@example.com" in redacted.redacted_document.content,
        )
        print("Original remains unchanged:", "billing@example.com" in document.content)

        # 5. End-to-end ingestion: normalize, redact, classify, extract, chunk,
        # embed and persist. HashingEmbedder is an offline baseline, not semantic.
        database = root / "document-index.sqlite3"
        with SQLiteVectorStore(database) as store:
            pipeline = DocumentIngestionPipeline(
                config=IngestionConfig(
                    redact_pii=True,
                    pii_categories=("email", "phone"),
                    max_chars=300,
                    overlap=30,
                ),
                embedder=HashingEmbedder(),
                vector_store=store,
            )
            batch = pipeline.ingest_many((invoice, report))
            print(f"Ingestion: {batch.succeeded} succeeded, {batch.failed} failed")
            for result in batch.results:
                print(
                    Path(result.source).name,
                    result.classification.label if result.classification else None,
                    len(result.chunks),
                    dict(result.stage_durations_ms),
                )

            hits = pipeline.search("invoice total and payment terms", k=3)
            for hit in hits:
                print("Search hit:", Path(hit.chunk.source).name, hit.score)
                print("  Pages:", hit.chunk.page_numbers)
                print("  Text:", hit.chunk.content[:120])

            # 6. Evaluate rankings against simple source-level relevance labels.
            metrics = evaluate_retrieval(
                [hit.chunk.source for hit in hits],
                {str(invoice.resolve())},
                k=3,
            )
            print("Retrieval metrics:", json.dumps(metrics, indent=2))

        print("\nDone. The temporary workspace will be cleaned up automatically.")


if __name__ == "__main__":
    main()
