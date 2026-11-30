"""Exercise the secured HTTP API in-process without opening a network port.

Requires the project's [api] and [dev] extras. Run:
python examples/api_in_process.py
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from automated_document_parser import (
    DocumentIngestionPipeline,
    HashingEmbedder,
    SQLiteJobStore,
    SQLiteVectorStore,
    create_app,
)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="adp-api-") as directory:
        root = Path(directory)
        source = root / "api-sample.txt"
        source.write_text(
            "API jobs are durable and idempotent. This document describes invoice processing.",
            encoding="utf-8",
        )
        with (
            SQLiteVectorStore(root / "index.sqlite3") as vectors,
            SQLiteJobStore(root / "jobs.sqlite3") as jobs,
        ):
            pipeline = DocumentIngestionPipeline(
                embedder=HashingEmbedder(), vector_store=vectors
            )
            app = create_app(
                pipeline=pipeline,
                job_store=jobs,
                allowed_roots=[root],
                api_key="local-example-key",
                start_worker=False,
            )
            with TestClient(app) as client:
                print("Health:", client.get("/healthz").status_code)
                print("Readiness:", client.get("/readyz").status_code)

                # Auth is enforced on operational endpoints.
                unauthenticated = client.get("/v1/jobs")
                print("Unauthenticated jobs request:", unauthenticated.status_code)

                headers = {
                    "X-API-Key": "local-example-key",
                    "Idempotency-Key": "notebook-demo-001",
                }
                submitted = client.post(
                    "/v1/jobs",
                    json={"source": str(source)},
                    headers=headers,
                )
                print("Submit:", submitted.status_code, submitted.json())
                job_id = submitted.json()["id"]
                print(
                    "Status:", client.get(f"/v1/jobs/{job_id}", headers=headers).json()
                )
                print("List:", client.get("/v1/jobs", headers=headers).json())
                repeated = client.post(
                    "/v1/jobs",
                    json={"source": str(source)},
                    headers=headers,
                )
                print(
                    "Idempotent resubmit:",
                    repeated.status_code,
                    repeated.json()["id"] == job_id,
                )

                outside = client.post(
                    "/v1/jobs",
                    json={"source": "/etc/passwd"},
                    headers={"X-API-Key": "local-example-key"},
                )
                print("Rejected path outside allowed root:", outside.status_code)

                metrics = client.get(
                    "/metrics", headers={"X-API-Key": "local-example-key"}
                )
                print("Prometheus metrics endpoint:", metrics.status_code)


if __name__ == "__main__":
    main()
