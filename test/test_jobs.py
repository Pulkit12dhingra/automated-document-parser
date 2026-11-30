"""Tests for the durable ingestion queue and worker lifecycle."""

from __future__ import annotations

import time

import pytest

from automated_document_parser import DocumentIngestionPipeline, HashingEmbedder
from automated_document_parser.jobs import IngestionWorker, SQLiteJobStore
from automated_document_parser.retrieval import SQLiteVectorStore


def test_job_store_persists_and_lists_jobs(tmp_path):
    database = tmp_path / "jobs.sqlite3"
    with SQLiteJobStore(database) as store:
        first = store.enqueue("/docs/first.txt")
        second = store.enqueue("/docs/second.txt")
        assert first.status == "queued"
        assert first.attempts == 0
        assert store.get(first.id) == first
        assert [job.id for job in store.list_jobs(limit=10)] == [second.id, first.id]
        assert store.counts() == {
            "queued": 2,
            "running": 0,
            "succeeded": 0,
            "failed": 0,
            "cancelled": 0,
        }

    with SQLiteJobStore(database) as reopened:
        assert reopened.get(first.id).source == "/docs/first.txt"
        assert reopened.counts()["queued"] == 2


def test_claim_is_exclusive_and_completion_is_persisted(tmp_path):
    with SQLiteJobStore(tmp_path / "jobs.sqlite3") as store:
        queued = store.enqueue("/docs/one.txt")
        claimed = store.claim_next()
        assert claimed.id == queued.id
        assert claimed.status == "running"
        assert claimed.attempts == 1
        assert store.claim_next() is None

        completed = store.complete(queued.id, {"chunks": 3})
        assert completed.status == "succeeded"
        assert completed.result == {"chunks": 3}
        assert completed.completed_at is not None
        with pytest.raises(ValueError, match="running state"):
            store.complete(queued.id, {})


def test_failure_schedules_retry_then_marks_terminal_failure(tmp_path):
    with SQLiteJobStore(tmp_path / "jobs.sqlite3") as store:
        job = store.enqueue("/docs/invalid.txt")
        store.claim_next()
        retried = store.fail(
            job.id,
            error_type="ValueError",
            error_message="invalid input",
            max_attempts=2,
            retry_delay=0,
        )
        assert retried.status == "queued"
        assert retried.attempts == 1
        second = store.claim_next()
        assert second.attempts == 2
        failed = store.fail(
            job.id,
            error_type="ValueError",
            error_message="still invalid",
            max_attempts=2,
            retry_delay=0,
        )
        assert failed.status == "failed"
        assert failed.completed_at is not None
        assert store.counts()["failed"] == 1


def test_recover_interrupted_jobs_after_restart(tmp_path):
    with SQLiteJobStore(tmp_path / "jobs.sqlite3") as store:
        job = store.enqueue("/docs/interrupted.txt")
        store.claim_next()
        assert store.counts()["running"] == 1
        assert store.recover_interrupted() == 1
        recovered = store.get(job.id)
        assert recovered.status == "queued"
        assert recovered.started_at is None
        assert recovered.error_type == "WorkerInterrupted"


def test_worker_ingests_queued_file_and_updates_job(tmp_path):
    source = tmp_path / "invoice.txt"
    source.write_text("Invoice Number: INV-901\nTotal: 90 USD", encoding="utf-8")
    with (
        SQLiteJobStore(tmp_path / "jobs.sqlite3") as jobs,
        SQLiteVectorStore(tmp_path / "vectors.sqlite3") as vectors,
    ):
        job = jobs.enqueue(source)
        pipeline = DocumentIngestionPipeline(
            embedder=HashingEmbedder(), vector_store=vectors
        )
        worker = IngestionWorker(jobs, pipeline, poll_interval=0.01)
        worker.start()
        deadline = time.monotonic() + 3
        current = jobs.get(job.id)
        while (
            current.status not in {"succeeded", "failed"}
            and time.monotonic() < deadline
        ):
            time.sleep(0.01)
            current = jobs.get(job.id)
        assert worker.stop(timeout=1)
        assert current.status == "succeeded"
        assert current.result["stored_chunks"] > 0
        assert vectors.list_chunks()
        assert worker.health()["last_completed_at"] is not None


def test_worker_does_not_retry_permanent_missing_file_errors(tmp_path):
    missing = tmp_path / "missing.txt"
    with SQLiteJobStore(tmp_path / "jobs.sqlite3") as jobs:
        job = jobs.enqueue(missing)
        worker = IngestionWorker(
            jobs,
            DocumentIngestionPipeline(),
            poll_interval=0.01,
            max_attempts=3,
            retry_base_delay=0,
            retry_max_delay=0,
        )
        worker.start()
        deadline = time.monotonic() + 3
        current = jobs.get(job.id)
        while current.status != "failed" and time.monotonic() < deadline:
            time.sleep(0.01)
            current = jobs.get(job.id)
        assert worker.stop(timeout=1)
        assert current.status == "failed"
        assert current.attempts == 1
        assert current.error_type == "FileNotFoundError"
        assert "missing.txt" in current.error_message
        assert worker.health()["last_error"].startswith("FileNotFoundError")


def test_job_store_validates_inputs_and_closed_state(tmp_path):
    store = SQLiteJobStore(tmp_path / "jobs.sqlite3")
    with pytest.raises(ValueError, match="must not be empty"):
        store.enqueue(" ")
    with pytest.raises(ValueError, match="between 1 and 500"):
        store.list_jobs(limit=0)
    with pytest.raises(ValueError, match="invalid job status"):
        store.list_jobs(status="unknown")
    store.close()
    with pytest.raises(RuntimeError, match="closed"):
        store.enqueue("/docs/file.txt")


def test_concurrent_workers_never_claim_the_same_job(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    with SQLiteJobStore(tmp_path / "jobs.sqlite3") as store:
        queued = [store.enqueue(f"/docs/{index}.txt") for index in range(12)]
        with ThreadPoolExecutor(max_workers=12) as executor:
            claimed = list(executor.map(lambda _: store.claim_next(), range(12)))
        claimed_ids = [job.id for job in claimed if job is not None]
        assert len(claimed_ids) == len(set(claimed_ids)) == len(queued)
        assert set(claimed_ids) == {job.id for job in queued}


def test_worker_configuration_rejects_invalid_timing(tmp_path):
    with SQLiteJobStore(tmp_path / "jobs.sqlite3") as store:
        pipeline = DocumentIngestionPipeline()
        with pytest.raises(ValueError, match="poll_interval"):
            IngestionWorker(store, pipeline, poll_interval=float("inf"))
        with pytest.raises(ValueError, match="retry delays"):
            IngestionWorker(store, pipeline, retry_base_delay=float("nan"))


def test_recovery_marks_exhausted_interrupted_jobs_failed(tmp_path):
    with SQLiteJobStore(tmp_path / "jobs.sqlite3") as store:
        job = store.enqueue("/docs/interrupted.txt")
        store.claim_next()
        assert store.recover_interrupted(max_attempts=1) == 1
        recovered = store.get(job.id)
        assert recovered.status == "failed"
        assert recovered.completed_at is not None
        assert recovered.error_type == "WorkerInterrupted"


def test_queued_jobs_can_be_cancelled_and_failed_jobs_manually_retried(tmp_path):
    with SQLiteJobStore(tmp_path / "jobs.sqlite3") as store:
        queued = store.enqueue("/docs/queued.txt")
        cancelled = store.cancel(queued.id)
        assert cancelled.status == "cancelled"
        assert cancelled.completed_at is not None
        with pytest.raises(ValueError, match="only queued"):
            store.cancel(queued.id)

        failed_job = store.enqueue("/docs/failed.txt")
        store.claim_next()
        store.fail(
            failed_job.id,
            error_type="OSError",
            error_message="temporary error",
            max_attempts=1,
            retry_delay=0,
        )
        retried = store.retry(failed_job.id)
        assert retried.status == "queued"
        assert retried.attempts == 0
        assert retried.error_type is None
        assert retried.completed_at is None
        with pytest.raises(ValueError, match="only failed"):
            store.retry(failed_job.id)
        assert store.counts()["cancelled"] == 1


def test_legacy_job_database_migrates_without_losing_rows(tmp_path):
    import sqlite3

    database = tmp_path / "legacy.sqlite3"
    connection = sqlite3.connect(database)
    connection.execute(
        """CREATE TABLE ingestion_jobs (
            id TEXT PRIMARY KEY, source TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'succeeded', 'failed')),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            started_at TEXT, completed_at TEXT, available_at TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
            error_type TEXT, error_message TEXT, result_json TEXT
        )"""
    )
    connection.execute(
        """INSERT INTO ingestion_jobs
           (id, source, status, created_at, updated_at, available_at)
           VALUES ('legacy-id', '/docs/legacy.txt', 'queued', '2026-01-01', '2026-01-01', '2026-01-01')"""
    )
    connection.commit()
    connection.close()

    with SQLiteJobStore(database) as store:
        legacy = store.get("legacy-id")
        assert legacy.source == "/docs/legacy.txt"
        assert legacy.status == "queued"
        cancelled = store.cancel(legacy.id)
        assert cancelled.status == "cancelled"


def test_paused_worker_does_not_claim_until_resumed(tmp_path):
    source = tmp_path / "queued.txt"
    source.write_text("Queued invoice INV-1", encoding="utf-8")
    with SQLiteJobStore(tmp_path / "jobs.sqlite3") as jobs:
        job = jobs.enqueue(source)
        worker = IngestionWorker(jobs, DocumentIngestionPipeline(), poll_interval=0.01)
        worker.pause()
        worker.start()
        time.sleep(0.05)
        assert jobs.get(job.id).status == "queued"
        assert worker.health()["paused"] is True
        worker.resume()
        deadline = time.monotonic() + 3
        current = jobs.get(job.id)
        while (
            current.status not in {"succeeded", "failed"}
            and time.monotonic() < deadline
        ):
            time.sleep(0.01)
            current = jobs.get(job.id)
        assert worker.stop(timeout=1)
        assert current.status == "succeeded"


def test_idempotency_key_returns_existing_job_and_rejects_source_reuse(tmp_path):
    database = tmp_path / "jobs.sqlite3"
    with SQLiteJobStore(database) as store:
        first, created = store.enqueue_with_status(
            "/docs/invoice.txt", idempotency_key="request-123"
        )
        replay, replay_created = store.enqueue_with_status(
            "/docs/invoice.txt", idempotency_key="request-123"
        )
        assert created is True
        assert replay_created is False
        assert replay.id == first.id
        assert replay.idempotency_key == "request-123"
        with pytest.raises(ValueError, match="different source"):
            store.enqueue("/docs/other.txt", idempotency_key="request-123")
        with pytest.raises(ValueError, match="safe ASCII"):
            store.enqueue("/docs/file.txt", idempotency_key="bad key with spaces")
        assert store.counts()["queued"] == 1
    with SQLiteJobStore(database) as reopened:
        assert reopened.get_by_idempotency_key("request-123").id == first.id


def test_worker_backoff_uses_bounded_jitter_and_permanent_errors_are_not_retryable(
    tmp_path,
):
    with SQLiteJobStore(tmp_path / "jobs.sqlite3") as store:
        worker = IngestionWorker(
            store,
            DocumentIngestionPipeline(),
            retry_base_delay=2,
            retry_max_delay=10,
            retry_jitter_fraction=0.25,
            random_uniform=lambda low, high: high,
        )
        assert worker._retry_delay(1) == 2.5
        assert worker._retry_delay(3) == 10
        assert worker._is_retryable(TimeoutError("temporary"))
        assert not worker._is_retryable(FileNotFoundError("missing"))
        assert not worker._is_retryable(ValueError("invalid"))
        with pytest.raises(ValueError, match="retry_jitter_fraction"):
            IngestionWorker(
                store, DocumentIngestionPipeline(), retry_jitter_fraction=1.1
            )


def test_current_schema_database_migrates_additive_idempotency_column(tmp_path):
    import sqlite3

    database = tmp_path / "pre-idempotency.sqlite3"
    connection = sqlite3.connect(database)
    connection.execute(
        """CREATE TABLE ingestion_jobs (
            id TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            started_at TEXT, completed_at TEXT, available_at TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0, error_type TEXT,
            error_message TEXT, result_json TEXT
        )"""
    )
    connection.execute(
        """INSERT INTO ingestion_jobs
           (id, source, status, created_at, updated_at, available_at)
           VALUES ('existing', '/docs/existing.txt', 'queued', '2026-01-01', '2026-01-01', '2026-01-01')"""
    )
    connection.commit()
    connection.close()

    with SQLiteJobStore(database) as store:
        existing = store.get("existing")
        assert existing.idempotency_key is None
        created = store.enqueue("/docs/new.txt", idempotency_key="new-key")
        assert created.idempotency_key == "new-key"


def test_worker_retries_transient_timeout_and_then_succeeds(tmp_path):
    source = tmp_path / "transient.txt"
    source.write_text("Invoice Number: INV-TRANSIENT\nTotal: 42 USD", encoding="utf-8")
    with (
        SQLiteJobStore(tmp_path / "jobs.sqlite3") as jobs,
        SQLiteVectorStore(tmp_path / "vectors.sqlite3") as vectors,
    ):
        pipeline = DocumentIngestionPipeline(
            embedder=HashingEmbedder(), vector_store=vectors
        )
        original_ingest = pipeline.ingest
        calls = [0]

        def fail_once(path, **kwargs):
            calls[0] += 1
            if calls[0] == 1:
                raise TimeoutError("temporary backend timeout")
            return original_ingest(path, **kwargs)

        pipeline.ingest = fail_once
        job = jobs.enqueue(source)
        worker = IngestionWorker(
            jobs,
            pipeline,
            poll_interval=0.01,
            max_attempts=2,
            retry_base_delay=0,
            retry_max_delay=0,
        )
        worker.start()
        deadline = time.monotonic() + 3
        current = jobs.get(job.id)
        while (
            current.status not in {"succeeded", "failed"}
            and time.monotonic() < deadline
        ):
            time.sleep(0.01)
            current = jobs.get(job.id)
        assert worker.stop(timeout=1)
        assert current.status == "succeeded"
        assert current.attempts == 2
        assert calls[0] == 2
