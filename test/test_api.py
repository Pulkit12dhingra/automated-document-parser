"""HTTP API contract and path-security tests."""

from __future__ import annotations

import json
import logging
import time
from io import StringIO

import pytest

fastapi = pytest.importorskip("fastapi")
httpx = pytest.importorskip("httpx")
from fastapi.testclient import TestClient

from automated_document_parser import DocumentIngestionPipeline, HashingEmbedder
from automated_document_parser.api import create_app
from automated_document_parser.jobs import IngestionWorker, SQLiteJobStore
from automated_document_parser.logging_config import configure_logging
from automated_document_parser.retrieval import SQLiteVectorStore


def _client(
    tmp_path,
    *,
    api_key=None,
    max_file_size_bytes=1024,
    start_worker=True,
    rate_limit_requests=120,
    rate_limit_window_seconds=60.0,
):
    root = tmp_path / "allowed"
    root.mkdir()
    vector_store = SQLiteVectorStore(tmp_path / "vectors.sqlite3")
    job_store = SQLiteJobStore(tmp_path / "jobs.sqlite3")
    pipeline = DocumentIngestionPipeline(
        embedder=HashingEmbedder(), vector_store=vector_store
    )
    app = create_app(
        pipeline=pipeline,
        job_store=job_store,
        allowed_roots=[root],
        api_key=api_key,
        max_file_size_bytes=max_file_size_bytes,
        start_worker=start_worker,
        rate_limit_requests=rate_limit_requests,
        rate_limit_window_seconds=rate_limit_window_seconds,
    )
    return TestClient(app), root, vector_store, job_store


def test_api_requires_authentication_when_api_key_configured(tmp_path):
    client, _, vectors, jobs = _client(tmp_path, api_key="secret")
    try:
        health = client.get("/healthz")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}
        assert client.get("/readyz").status_code == 503
        assert client.get("/metrics").status_code == 401
        assert client.get("/v1/jobs").status_code == 401
        assert (
            client.get("/v1/jobs", headers={"X-API-Key": "secret"}).status_code == 200
        )
        assert (
            client.get(
                "/v1/jobs", headers={"Authorization": "Bearer secret"}
            ).status_code
            == 200
        )
        assert (
            client.get(
                "/v1/jobs", headers={"Authorization": "Bearer wrong"}
            ).status_code
            == 401
        )
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_api_restricts_sources_to_allowed_root_and_regular_files(tmp_path):
    client, root, vectors, jobs = _client(tmp_path)
    allowed = root / "invoice.txt"
    allowed.write_text("Invoice INV-100", encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("Not allowed", encoding="utf-8")
    try:
        accepted = client.post("/v1/jobs", json={"source": str(allowed)})
        assert accepted.status_code == 202
        assert accepted.headers["location"].endswith(accepted.json()["id"])
        rejected = client.post("/v1/jobs", json={"source": str(outside)})
        assert rejected.status_code == 403
        missing = client.post("/v1/jobs", json={"source": str(root / "missing.txt")})
        assert missing.status_code == 422
        directory = client.post("/v1/jobs", json={"source": str(root)})
        assert directory.status_code == 422
        invalid = client.post("/v1/jobs", json={"source": " "})
        assert invalid.status_code == 422
        unknown_field = client.post(
            "/v1/jobs", json={"source": str(allowed), "unexpected": True}
        )
        assert unknown_field.status_code == 422
        oversized_body = client.post(
            "/v1/jobs",
            content=b" " * 17000,
            headers={"content-type": "application/json"},
        )
        assert oversized_body.status_code == 413
        chunked_oversized_body = client.post(
            "/v1/jobs",
            content=iter([b" " * 9000, b" " * 9000]),
            headers={"content-type": "application/json"},
        )
        assert chunked_oversized_body.status_code == 413
        symlink = root / "outside-link.txt"
        symlink.symlink_to(outside)
        escaped = client.post("/v1/jobs", json={"source": str(symlink)})
        assert escaped.status_code == 403
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_api_idempotency_key_deduplicates_retries(tmp_path):
    client, root, vectors, jobs = _client(tmp_path, start_worker=False)
    first_source = root / "first.txt"
    second_source = root / "second.txt"
    first_source.write_text("Invoice INV-123", encoding="utf-8")
    second_source.write_text("Invoice INV-456", encoding="utf-8")
    try:
        headers = {"Idempotency-Key": "client-request-001"}
        first = client.post(
            "/v1/jobs", json={"source": str(first_source)}, headers=headers
        )
        replay = client.post(
            "/v1/jobs", json={"source": str(first_source)}, headers=headers
        )
        conflict = client.post(
            "/v1/jobs", json={"source": str(second_source)}, headers=headers
        )
        assert first.status_code == 202
        assert replay.status_code == 200
        assert replay.json()["id"] == first.json()["id"]
        assert conflict.status_code == 409
        assert jobs.counts()["queued"] == 1
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_api_enforces_maximum_file_size(tmp_path):
    client, root, vectors, jobs = _client(tmp_path, max_file_size_bytes=4)
    source = root / "large.txt"
    source.write_text("12345", encoding="utf-8")
    try:
        response = client.post("/v1/jobs", json={"source": str(source)})
        assert response.status_code == 413
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_api_worker_processes_job_and_searches_index(tmp_path):
    client, root, vectors, jobs = _client(tmp_path)
    source = root / "invoice.txt"
    source.write_text(
        "TAX INVOICE\nInvoice Number: INV-301\nTotal: 300 USD", encoding="utf-8"
    )
    try:
        with client:
            response = client.post("/v1/jobs", json={"source": str(source)})
            assert response.status_code == 202
            job_id = response.json()["id"]
            deadline = time.monotonic() + 3
            current = client.get(f"/v1/jobs/{job_id}").json()
            while (
                current["status"] not in {"succeeded", "failed"}
                and time.monotonic() < deadline
            ):
                time.sleep(0.01)
                current = client.get(f"/v1/jobs/{job_id}").json()
            assert current["status"] == "succeeded"
            assert current["result"]["stored_chunks"] > 0
            search = client.get("/v1/search", params={"q": "invoice total"})
            assert search.status_code == 200
            assert search.json()["count"] > 0
            listing = client.get("/v1/jobs", params={"status": "succeeded"})
            assert listing.json()["count"] == 1
            assert client.get("/v1/jobs/not-a-job").status_code == 404
            assert client.get("/v1/search", params={"q": "x" * 2001}).status_code == 422
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_api_exposes_job_cancellation_retry_and_worker_controls(tmp_path, caplog):
    client, root, vectors, jobs = _client(tmp_path, start_worker=False)
    queued_source = root / "queued.txt"
    queued_source.write_text("A queued document", encoding="utf-8")
    failed_source = root / "failed.txt"
    failed_source.write_text("A failed document", encoding="utf-8")
    try:
        caplog.set_level(logging.INFO, logger="automated_document_parser.api")
        with client:
            failed = jobs.enqueue(failed_source)
            jobs.claim_next()
            jobs.fail(
                failed.id,
                error_type="OSError",
                error_message="temporary",
                max_attempts=1,
                retry_delay=0,
            )
            queued = client.post("/v1/jobs", json={"source": str(queued_source)}).json()
            cancelled = client.delete(f"/v1/jobs/{queued['id']}")
            assert cancelled.status_code == 200
            assert cancelled.json()["status"] == "cancelled"
            assert client.delete(f"/v1/jobs/{queued['id']}").status_code == 409

            retried = client.post(f"/v1/jobs/{failed.id}/retry")
            assert retried.status_code == 200
            assert retried.json()["status"] == "queued"
            assert retried.json()["attempts"] == 0

            paused = client.post("/v1/worker/pause")
            assert paused.status_code == 200
            assert paused.json()["paused"] is True
            resumed = client.post("/v1/worker/resume")
            assert resumed.status_code == 200
            assert resumed.json()["paused"] is False
        audit_events = {
            record.event
            for record in caplog.records
            if getattr(record, "event", None)
            in {
                "job_cancel_requested",
                "job_retry_requested",
                "worker_paused",
                "worker_resumed",
            }
        }
        assert audit_events == {
            "job_cancel_requested",
            "job_retry_requested",
            "worker_paused",
            "worker_resumed",
        }
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_api_validates_configuration(tmp_path):
    with SQLiteJobStore(tmp_path / "jobs.sqlite3") as jobs:
        pipeline = DocumentIngestionPipeline()
        with pytest.raises(ValueError, match="at least one allowed_root"):
            create_app(pipeline=pipeline, job_store=jobs, allowed_roots=[])
        with pytest.raises(ValueError, match="must exist and be directories"):
            create_app(
                pipeline=pipeline, job_store=jobs, allowed_roots=[tmp_path / "missing"]
            )


def test_api_rejects_worker_with_different_runtime_dependencies(tmp_path):
    with SQLiteJobStore(tmp_path / "jobs.sqlite3") as jobs:
        pipeline = DocumentIngestionPipeline()
        other_pipeline = DocumentIngestionPipeline()
        worker = IngestionWorker(jobs, other_pipeline)
        with pytest.raises(ValueError, match="injected worker must use"):
            create_app(
                pipeline=pipeline,
                job_store=jobs,
                allowed_roots=[tmp_path],
                worker=worker,
            )


def test_worker_revalidates_file_path_before_processing(tmp_path):
    client, root, vectors, jobs = _client(tmp_path, start_worker=False)
    source = root / "document.txt"
    source.write_text("Approved document", encoding="utf-8")
    outside = tmp_path / "outside-after-enqueue.txt"
    outside.write_text("Must never be read", encoding="utf-8")
    try:
        with client:
            response = client.post("/v1/jobs", json={"source": str(source)})
            job_id = response.json()["id"]
            source.unlink()
            source.symlink_to(outside)
            worker = client.app.state.worker
            worker.max_attempts = 1
            worker.start()
            deadline = time.monotonic() + 2
            current = jobs.get(job_id)
            while (
                current.status not in {"succeeded", "failed"}
                and time.monotonic() < deadline
            ):
                time.sleep(0.01)
                current = jobs.get(job_id)
            assert worker.stop(timeout=1)
            assert current.status == "failed"
            assert current.error_type == "HTTPException"
            assert not vectors.list_chunks()
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_api_propagates_safe_request_id_and_emits_structured_access_log(tmp_path):
    client, _, vectors, jobs = _client(tmp_path, start_worker=False)
    logger = logging.getLogger("automated_document_parser")
    original_handlers = list(logger.handlers)
    original_level = logger.level
    original_propagate = logger.propagate
    stream = StringIO()
    try:
        configure_logging("INFO", stream=stream)
        response = client.get("/healthz", headers={"X-Request-ID": "trace-abc_123"})
        assert response.status_code == 200
        assert response.headers["x-request-id"] == "trace-abc_123"
        payload = json.loads(stream.getvalue().splitlines()[-1])
        assert payload["event"] == "http_request_completed"
        assert payload["correlation_id"] == "trace-abc_123"
        assert payload["http_method"] == "GET"
        assert payload["http_path"] == "/healthz"
        assert payload["http_status"] == 200
        assert payload["duration_ms"] >= 0
        assert "query" not in payload

        source = client.app.state.allowed_roots[0] / "request-link.txt"
        source.write_text(
            "Document queued from a correlated request.", encoding="utf-8"
        )
        queued = client.post(
            "/v1/jobs",
            json={"source": str(source)},
            headers={"X-Request-ID": "trace-enqueue-456"},
        )
        assert queued.status_code == 202
        enqueue_event = next(
            json.loads(line)
            for line in stream.getvalue().splitlines()
            if json.loads(line).get("event") == "job_enqueued"
        )
        assert enqueue_event["correlation_id"] == "trace-enqueue-456"
        assert enqueue_event["job_id"] == queued.json()["id"]
    finally:
        client.close()
        vectors.close()
        jobs.close()
        for handler in list(logger.handlers):
            if handler not in original_handlers:
                logger.removeHandler(handler)
                handler.close()
        logger.setLevel(original_level)
        logger.propagate = original_propagate
        for handler in original_handlers:
            if handler not in logger.handlers:
                logger.addHandler(handler)


def test_api_replaces_malformed_request_id(tmp_path):
    client, _, vectors, jobs = _client(tmp_path, start_worker=False)
    try:
        response = client.get("/healthz", headers={"X-Request-ID": "bad\r\nvalue"})
        assert response.status_code == 200
        request_id = response.headers["x-request-id"]
        assert request_id
        assert request_id != "bad\r\nvalue"
        assert len(request_id) == 32
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_readiness_succeeds_when_managed_worker_and_stores_are_available(tmp_path):
    client, _, vectors, jobs = _client(tmp_path)
    try:
        with client:
            response = client.get("/readyz")
            assert response.status_code == 200
            payload = response.json()
            assert payload["status"] == "ready"
            assert payload["checks"]["job_store"]["status"] == "ok"
            assert payload["checks"]["vector_store"]["status"] == "ok"
            assert payload["checks"]["worker"]["status"] == "ok"
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_readiness_reports_storage_failure_without_leaking_details(tmp_path):
    client, _, vectors, jobs = _client(tmp_path, start_worker=False)
    vectors.close()
    try:
        response = client.get("/readyz")
        assert response.status_code == 503
        payload = response.json()
        assert payload["status"] == "not_ready"
        assert payload["checks"]["vector_store"]["status"] == "error"
        assert payload["checks"]["vector_store"]["error_type"] == "RuntimeError"
        assert "error_message" not in payload["checks"]["vector_store"]
    finally:
        client.close()
        jobs.close()


def test_prometheus_metrics_track_requests_jobs_and_runtime_state(tmp_path):
    client, root, vectors, jobs = _client(tmp_path, start_worker=False)
    source = root / "metrics.txt"
    source.write_text("Metrics test document", encoding="utf-8")
    try:
        with client:
            assert client.get("/healthz").status_code == 200
            accepted = client.post("/v1/jobs", json={"source": str(source)})
            assert accepted.status_code == 202
            job_id = accepted.json()["id"]
            assert client.get(f"/v1/jobs/{job_id}").status_code == 200
            response = client.get("/metrics")
            assert response.status_code == 200
            assert "text/plain" in response.headers["content-type"]
            payload = response.text
            assert (
                'adp_http_requests_total{method="GET",route="/healthz",status="200"} 1.0'
                in payload
            )
            assert "adp_http_request_duration_seconds_bucket" in payload
            assert 'route="/v1/jobs/{job_id}"' in payload
            assert job_id not in payload
            assert "adp_ingestion_jobs_enqueued_total 1.0" in payload
            assert 'adp_ingestion_jobs{state="queued"} 1.0' in payload
            assert "adp_ingestion_worker_running 0.0" in payload
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_metrics_endpoint_requires_api_key_when_configured(tmp_path):
    client, _, vectors, jobs = _client(tmp_path, api_key="secret", start_worker=False)
    try:
        assert client.get("/metrics").status_code == 401
        response = client.get("/metrics", headers={"X-API-Key": "secret"})
        assert response.status_code == 200
        assert "adp_http_requests_total" in response.text
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_readiness_fails_when_managed_worker_is_paused(tmp_path):
    client, _, vectors, jobs = _client(tmp_path)
    try:
        with client:
            assert client.get("/readyz").status_code == 200
            paused = client.post("/v1/worker/pause")
            assert paused.status_code == 200
            response = client.get("/readyz")
            assert response.status_code == 503
            assert response.json()["checks"]["worker"] == {
                "status": "error",
                "running": True,
                "paused": True,
            }
            assert client.post("/v1/worker/resume").status_code == 200
            assert client.get("/readyz").status_code == 200
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_liveness_stays_healthy_when_job_store_is_unavailable(tmp_path):
    client, _, vectors, jobs = _client(tmp_path, start_worker=False)
    jobs.close()
    try:
        assert client.get("/healthz").status_code == 200
        response = client.get("/readyz")
        assert response.status_code == 503
        assert response.json()["checks"]["job_store"]["status"] == "error"
        assert response.json()["checks"]["job_store"]["error_type"] == "RuntimeError"
    finally:
        client.close()
        vectors.close()


def test_api_rate_limits_per_client_and_exempts_health_probes(tmp_path, caplog):
    client, _, vectors, jobs = _client(
        tmp_path,
        start_worker=False,
        rate_limit_requests=2,
        rate_limit_window_seconds=60,
    )
    try:
        assert client.get("/healthz").status_code == 200
        first = client.get("/v1/jobs")
        second = client.get("/v1/jobs")
        with caplog.at_level(logging.WARNING, logger="automated_document_parser.api"):
            limited = client.get("/v1/jobs")
        assert first.status_code == second.status_code == 200
        assert first.headers["x-ratelimit-limit"] == "2"
        assert first.headers["x-ratelimit-remaining"] == "1"
        assert second.headers["x-ratelimit-remaining"] == "0"
        assert limited.status_code == 429
        assert limited.headers["retry-after"]
        assert limited.headers["x-ratelimit-remaining"] == "0"
        audit_events = [
            record
            for record in caplog.records
            if getattr(record, "event", None) == "security_rate_limit_exceeded"
        ]
        assert len(audit_events) == 1
        assert audit_events[0].client_ip == "testclient"
        assert client.get("/healthz").status_code == 200
        assert client.get("/readyz").status_code in {200, 503}
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_rate_limit_window_expires_old_requests(tmp_path, monkeypatch):
    import automated_document_parser.api as api_module

    client, _, vectors, jobs = _client(
        tmp_path, start_worker=False, rate_limit_requests=1, rate_limit_window_seconds=5
    )
    clock = [100.0]
    monkeypatch.setattr(api_module.time, "monotonic", lambda: clock[0])
    try:
        assert client.get("/v1/jobs").status_code == 200
        assert client.get("/v1/jobs").status_code == 429
        clock[0] = 106.0
        assert client.get("/v1/jobs").status_code == 200
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_rate_limiter_bounds_client_state():
    from automated_document_parser.api import _InMemoryRateLimiter

    limiter = _InMemoryRateLimiter(limit=1, window_seconds=60, max_clients=2)
    assert limiter.check("client-a", 1.0)[0]
    assert limiter.check("client-b", 1.0)[0]
    assert limiter.check("client-c", 1.0)[0]
    assert len(limiter._requests) == 2


def test_security_headers_are_set_on_api_responses(tmp_path):
    client, _, vectors, jobs = _client(tmp_path, start_worker=False)
    try:
        response = client.get("/healthz")
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-request-id"]
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_authentication_failure_is_audited_without_logging_credentials(
    tmp_path, caplog
):
    client, _, vectors, jobs = _client(
        tmp_path, api_key="top-secret", start_worker=False
    )
    try:
        with caplog.at_level(logging.WARNING, logger="automated_document_parser.api"):
            response = client.get("/v1/jobs", headers={"X-API-Key": "wrong-secret"})
        assert response.status_code == 401
        records = [
            record
            for record in caplog.records
            if getattr(record, "event", None) == "security_authentication_failed"
        ]
        assert len(records) == 1
        assert records[0].client_ip == "testclient"
        assert "top-secret" not in caplog.text
        assert "wrong-secret" not in caplog.text
    finally:
        client.close()
        vectors.close()
        jobs.close()


def test_api_rejects_invalid_rate_limit_configuration(tmp_path):
    with SQLiteJobStore(tmp_path / "jobs.sqlite3") as jobs:
        pipeline = DocumentIngestionPipeline()
        with pytest.raises(ValueError, match="rate_limit_requests"):
            create_app(
                pipeline=pipeline,
                job_store=jobs,
                allowed_roots=[tmp_path],
                rate_limit_requests=0,
            )
        with pytest.raises(ValueError, match="rate_limit_window_seconds"):
            create_app(
                pipeline=pipeline,
                job_store=jobs,
                allowed_roots=[tmp_path],
                rate_limit_window_seconds=0,
            )
        with pytest.raises(ValueError, match="rate_limit_window_seconds"):
            create_app(
                pipeline=pipeline,
                job_store=jobs,
                allowed_roots=[tmp_path],
                rate_limit_window_seconds=float("nan"),
            )
        with pytest.raises(ValueError, match="rate_limit_requests"):
            create_app(
                pipeline=pipeline,
                job_store=jobs,
                allowed_roots=[tmp_path],
                rate_limit_requests=1.5,
            )
