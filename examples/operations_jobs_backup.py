"""Examples for durable jobs, idempotency, logs and verified SQLite backups.

Run: python examples/operations_jobs_backup.py
"""

from __future__ import annotations

import json
import logging
import tempfile
from pathlib import Path

from automated_document_parser import (
    DocumentIngestionPipeline,
    HashingEmbedder,
    SQLiteJobStore,
    SQLiteVectorStore,
    configure_logging,
    correlation_context,
)
from automated_document_parser.backup import create_backup, restore_backup


def main() -> None:
    configure_logging("INFO", log_format="json")
    logger = logging.getLogger("adp.example")
    with correlation_context("example-batch-001"):
        logger.info("Starting operations example", extra={"event": "example_started"})

    with tempfile.TemporaryDirectory(prefix="adp-operations-") as directory:
        root = Path(directory)
        source = root / "guide.txt"
        source.write_text(
            "Durable ingestion jobs and backups keep local workflows recoverable.",
            encoding="utf-8",
        )
        index_path = root / "index.sqlite3"
        jobs_path = root / "jobs.sqlite3"

        with SQLiteVectorStore(index_path) as vectors:
            pipeline = DocumentIngestionPipeline(
                embedder=HashingEmbedder(), vector_store=vectors
            )
            outcome = pipeline.ingest(source)
            print("Indexed chunks:", outcome.stored_chunks)

        with SQLiteJobStore(jobs_path) as jobs:
            first, created = jobs.enqueue_with_status(
                source, idempotency_key="demo-job-001"
            )
            repeated, created_again = jobs.enqueue_with_status(
                source, idempotency_key="demo-job-001"
            )
            print("Job:", first.id, first.status)
            print("Created flags:", created, created_again)
            print("Idempotent same job:", first.id == repeated.id)
            print("Queue counts:", jobs.counts())
            print("Listed jobs:", [job.id for job in jobs.list_jobs(limit=10)])

        backup = create_backup(
            index_database=index_path,
            jobs_database=jobs_path,
            destination=root / "backups",
            retention_count=3,
        )
        print("Backup manifest:", json.dumps(backup, indent=2))
        restored = restore_backup(backup=backup["backup"], target=root / "restored")
        print("Restored databases:", restored)
        print(
            "Manifest:",
            (Path(backup["backup"]) / "manifest.json").read_text(encoding="utf-8"),
        )


if __name__ == "__main__":
    main()
