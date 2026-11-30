"""Exercise the background ingestion worker lifecycle with a local SQLite queue."""

from __future__ import annotations

import tempfile
import time
from pathlib import Path

from automated_document_parser import (
    DocumentIngestionPipeline,
    IngestionWorker,
    SQLiteJobStore,
)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="adp-worker-") as directory:
        root = Path(directory)
        source = root / "worker-sample.txt"
        source.write_text(
            "The worker consumes durable ingestion jobs and records completion.",
            encoding="utf-8",
        )
        with SQLiteJobStore(root / "jobs.sqlite3") as jobs:
            job = jobs.enqueue(source, idempotency_key="worker-demo-001")
            pipeline = DocumentIngestionPipeline()
            worker = IngestionWorker(jobs, pipeline, poll_interval=0.05, max_attempts=2)
            worker.start()
            worker.pause()
            print("Paused worker health:", worker.health())
            worker.resume()
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                current = jobs.get(job.id)
                if current and current.status in {"succeeded", "failed"}:
                    break
                time.sleep(0.05)
            print("Final job:", jobs.get(job.id).to_dict())
            print("Worker health:", worker.health())
            worker.stop(timeout=2)
            print("Worker stopped:", not worker.is_running)


if __name__ == "__main__":
    main()
