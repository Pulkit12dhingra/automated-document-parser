"""Reproducible local ingestion, extraction, indexing, retrieval and queue benchmark."""

from __future__ import annotations

import os
import platform
import tempfile
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from automated_document_parser import (
    DocumentIngestionPipeline,
    HashingEmbedder,
    InMemoryVectorStore,
    SQLiteJobStore,
)

_SCHEMA = {
    "title": "Synthetic invoice",
    "properties": {
        "invoice_number": {"type": "string"},
        "vendor": {"type": "string"},
        "total": {"type": "number"},
    },
}


def _percentiles(samples: list[float]) -> dict[str, float]:
    if not samples:
        return {"p50": 0.0, "p95": 0.0, "p99": 0.0}
    ordered = sorted(samples)

    def nearest_rank(percentile: float) -> float:
        index = max(
            0, min(len(ordered) - 1, int(percentile * len(ordered) + 0.999999) - 1)
        )
        return round(ordered[index], 3)

    return {
        "p50": nearest_rank(0.50),
        "p95": nearest_rank(0.95),
        "p99": nearest_rank(0.99),
    }


def run_pipeline_benchmark(
    *, document_count: int = 20, document_chars: int = 2048, queue_concurrency: int = 4
) -> dict[str, Any]:
    """Run deterministic synthetic workloads; timings are reports, never CI thresholds."""
    if (
        isinstance(document_count, bool)
        or not isinstance(document_count, int)
        or document_count < 1
    ):
        raise ValueError("document_count must be a positive integer")
    if (
        isinstance(document_chars, bool)
        or not isinstance(document_chars, int)
        or document_chars < 256
    ):
        raise ValueError("document_chars must be an integer of at least 256")
    if (
        isinstance(queue_concurrency, bool)
        or not isinstance(queue_concurrency, int)
        or queue_concurrency < 1
    ):
        raise ValueError("queue_concurrency must be a positive integer")

    tracemalloc.start()
    with tempfile.TemporaryDirectory(prefix="adp-benchmark-") as temporary:
        root = Path(temporary)
        documents = root / "documents"
        documents.mkdir()
        content_samples: list[str] = []
        for index in range(document_count):
            base = (
                f"TAX INVOICE\nInvoice Number: INV-{index:06d}\n"
                f"Vendor: Northwind Supplies {index % 5}\n"
                f"Total: {100 + index * 1.25:.2f} USD\n"
                "Payment terms: net 30 days. Purchase order reference available.\n"
            )
            content = (
                base + ("Line item description for a synthetic benchmark. " * 100)
            )[:document_chars]
            content_samples.append(content)
            (documents / f"invoice-{index:06d}.txt").write_text(
                content, encoding="utf-8"
            )

        pipeline = DocumentIngestionPipeline(
            embedder=HashingEmbedder(dimensions=128),
            vector_store=InMemoryVectorStore(),
        )
        stage_samples: dict[str, list[float]] = {}
        document_latencies: list[float] = []
        overall_started = time.perf_counter()
        for path in sorted(documents.glob("*.txt")):
            started = time.perf_counter()
            result = pipeline.ingest(path, schema=_SCHEMA)
            document_latencies.append((time.perf_counter() - started) * 1000)
            for stage, duration in result.stage_durations_ms.items():
                stage_samples.setdefault(stage, []).append(float(duration))
        ingestion_elapsed = time.perf_counter() - overall_started

        retrieval_latencies: list[float] = []
        query = "invoice number vendor total amount due payment terms"
        for _ in range(max(5, min(50, document_count * 2))):
            started = time.perf_counter()
            results = pipeline.search(query, k=5)
            retrieval_latencies.append((time.perf_counter() - started) * 1000)
            if not results:
                raise RuntimeError("retrieval benchmark returned no results")

        queue_database = root / "jobs.sqlite3"
        with SQLiteJobStore(queue_database) as job_store:
            enqueue_started = time.perf_counter()
            with ThreadPoolExecutor(max_workers=queue_concurrency) as executor:
                jobs = list(
                    executor.map(
                        lambda i: job_store.enqueue(f"synthetic-{i}.txt"),
                        range(document_count),
                    )
                )
            enqueue_elapsed = time.perf_counter() - enqueue_started

            claim_started = time.perf_counter()
            with ThreadPoolExecutor(max_workers=queue_concurrency) as executor:
                claimed = list(
                    executor.map(
                        lambda _: job_store.claim_next(), range(document_count)
                    )
                )
            claim_elapsed = time.perf_counter() - claim_started
            claimed_ids = {job.id for job in claimed if job is not None}
            if len(jobs) != document_count or len(claimed_ids) != document_count:
                raise RuntimeError("concurrent queue benchmark lost or duplicated jobs")

        _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    try:
        memory_total_bytes = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, OSError, ValueError):
        memory_total_bytes = None

    return {
        "benchmark_version": 1,
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor() or None,
            "logical_cpu_count": os.cpu_count(),
            "memory_total_bytes": memory_total_bytes,
        },
        "workload": {
            "documents": document_count,
            "document_chars": document_chars,
            "approx_input_bytes": sum(
                len(item.encode("utf-8")) for item in content_samples
            ),
            "queue_concurrency": queue_concurrency,
            "embedding_backend": "HashingEmbedder(dimensions=128)",
            "schema_extraction": True,
        },
        "ingestion": {
            "documents_per_second": round(document_count / ingestion_elapsed, 3),
            "latency_ms": _percentiles(document_latencies),
            "stages_ms": {
                stage: _percentiles(samples)
                for stage, samples in sorted(stage_samples.items())
            },
            "elapsed_seconds": round(ingestion_elapsed, 3),
        },
        "retrieval": {
            "queries": len(retrieval_latencies),
            "latency_ms": _percentiles(retrieval_latencies),
        },
        "queue": {
            "enqueued": document_count,
            "claimed": len(claimed_ids),
            "enqueue_jobs_per_second": round(document_count / enqueue_elapsed, 3),
            "claim_jobs_per_second": round(document_count / claim_elapsed, 3),
            "enqueue_latency_ms": round(enqueue_elapsed * 1000 / document_count, 3),
            "claim_latency_ms": round(claim_elapsed * 1000 / document_count, 3),
        },
        "memory": {"tracemalloc_peak_bytes": peak_bytes},
        "limitations": [
            "Synthetic plain-text invoices measure deterministic local code paths, not OCR or hosted model latency.",
            "Queue contention uses one SQLiteJobStore instance and a bounded thread pool; it does not model multi-host or multi-process deployment.",
            "Use the same machine, Python version, corpus and configuration for trend comparisons.",
            "No wall-clock performance thresholds are enforced in ordinary unit CI.",
        ],
    }
