"""Tests for the offline end-to-end performance benchmark."""

import pytest

from benchmarks.pipeline_benchmark import run_pipeline_benchmark


def test_pipeline_benchmark_reports_ingestion_retrieval_queue_and_memory():
    report = run_pipeline_benchmark(
        document_count=3, document_chars=512, queue_concurrency=2
    )
    assert report["workload"]["documents"] == 3
    assert report["ingestion"]["documents_per_second"] > 0
    assert {"p50", "p95", "p99"} == set(report["ingestion"]["latency_ms"])
    assert "schema_extract" in report["ingestion"]["stages_ms"]
    assert report["retrieval"]["queries"] >= 5
    assert report["retrieval"]["latency_ms"]["p95"] >= 0
    assert report["queue"]["enqueued"] == report["queue"]["claimed"] == 3
    assert report["memory"]["tracemalloc_peak_bytes"] > 0
    assert report["environment"]["python"]
    assert report["environment"]["logical_cpu_count"] >= 1


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"document_count": 0}, "document_count"),
        ({"document_chars": 100}, "document_chars"),
        ({"queue_concurrency": 0}, "queue_concurrency"),
    ],
)
def test_pipeline_benchmark_rejects_invalid_workloads(kwargs, message):
    with pytest.raises(ValueError, match=message):
        run_pipeline_benchmark(**kwargs)
