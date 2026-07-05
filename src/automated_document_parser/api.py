"""Optional FastAPI application for durable document ingestion and search."""

import hmac
import logging
import re
import time
import uuid
from collections.abc import Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from .ingestion import DocumentIngestionPipeline
from .jobs import IngestionWorker, SQLiteJobStore
from .logging_config import correlation_context

logger = logging.getLogger(__name__)
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


def create_app(
    *,
    pipeline: DocumentIngestionPipeline,
    job_store: SQLiteJobStore,
    allowed_roots: Sequence[str | Path],
    api_key: str | None = None,
    worker: IngestionWorker | None = None,
    start_worker: bool = True,
    max_file_size_bytes: int = 100 * 1024 * 1024,
    max_request_body_bytes: int = 16 * 1024,
):
    """Create an API app around injected pipeline and durable job storage.

    ``POST /v1/jobs`` accepts paths on the server, not uploaded bytes. Every
    requested path is resolved and constrained to ``allowed_roots`` before it
    enters the queue. Configure ``api_key`` when exposing the service beyond a
    trusted local network; all endpoints except ``/healthz`` then require the
    ``X-API-Key`` header.

    The caller owns the lifetime of the injected pipeline, vector store and job
    store. The app starts and stops only the worker it is given or creates.
    """
    try:
        from fastapi import FastAPI, HTTPException, Query
        from fastapi.responses import JSONResponse
        from pydantic import BaseModel, ConfigDict, Field
    except ImportError as exc:
        raise ImportError(
            "The HTTP API requires the optional 'api' dependencies. Install "
            "them with `pip install automated-document-parser[api]`."
        ) from exc

    if isinstance(allowed_roots, (str, Path)):
        allowed_roots = (allowed_roots,)
    if not allowed_roots:
        raise ValueError("at least one allowed_root must be configured")
    roots = tuple(Path(root).expanduser().resolve() for root in allowed_roots)
    if any(not root.is_dir() for root in roots):
        raise ValueError("all allowed_roots must exist and be directories")
    if max_file_size_bytes < 1:
        raise ValueError("max_file_size_bytes must be positive")
    if max_request_body_bytes < 1:
        raise ValueError("max_request_body_bytes must be positive")
    if api_key is not None and not api_key.strip():
        raise ValueError("api_key must not be blank")

    class CreateJobRequest(BaseModel):
        model_config = ConfigDict(extra="forbid")

        source: str = Field(min_length=1, max_length=4096)

    def validate_source(source: str) -> Path:
        candidate = Path(source).expanduser()
        try:
            resolved = candidate.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise HTTPException(
                status_code=422, detail="Source file does not exist"
            ) from exc
        if not any(resolved.is_relative_to(root) for root in roots):
            raise HTTPException(
                status_code=403,
                detail="Source path is outside the configured allowed roots",
            )
        if not resolved.is_file():
            raise HTTPException(status_code=422, detail="Source must be a regular file")
        try:
            size = resolved.stat().st_size
        except OSError as exc:
            raise HTTPException(
                status_code=422, detail="Source file cannot be accessed"
            ) from exc
        if size > max_file_size_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Source exceeds the {max_file_size_bytes}-byte API limit",
            )
        return resolved

    if worker is not None and (
        worker.job_store is not job_store or worker.pipeline is not pipeline
    ):
        raise ValueError("injected worker must use the supplied pipeline and job_store")
    ingestion_worker = worker or IngestionWorker(job_store, pipeline)
    ingestion_worker.source_validator = validate_source

    @asynccontextmanager
    async def lifespan(_: Any):
        if start_worker:
            ingestion_worker.start()
        try:
            yield
        finally:
            if start_worker:
                ingestion_worker.stop(timeout=None)

    app = FastAPI(
        title="Automated Document Parser API",
        version="0.2.0",
        description="Durable document ingestion jobs and retrieval API.",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.pipeline = pipeline
    app.state.job_store = job_store
    app.state.worker = ingestion_worker
    app.state.allowed_roots = roots

    @app.middleware("http")
    async def request_observability(request, call_next):
        supplied_id = request.headers.get("X-Request-ID", "")
        request_id = (
            supplied_id
            if _REQUEST_ID_PATTERN.fullmatch(supplied_id)
            else uuid.uuid4().hex
        )
        started = time.perf_counter()
        with correlation_context(request_id):
            try:
                response = await call_next(request)
            except Exception:
                logger.exception(
                    "HTTP request failed",
                    extra={
                        "event": "http_request_failed",
                        "http_method": request.method,
                        "http_path": request.url.path,
                        "duration_ms": round((time.perf_counter() - started) * 1000, 3),
                    },
                )
                raise
            response.headers["X-Request-ID"] = request_id
            logger.info(
                "HTTP request completed",
                extra={
                    "event": "http_request_completed",
                    "http_method": request.method,
                    "http_path": request.url.path,
                    "http_status": response.status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 3),
                },
            )
            return response

    @app.middleware("http")
    async def authenticate(request, call_next):
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                request_size = int(content_length)
            except ValueError:
                return JSONResponse(
                    status_code=400, content={"detail": "Invalid Content-Length"}
                )
            if request_size > max_request_body_bytes:
                return JSONResponse(
                    status_code=413, content={"detail": "Request body is too large"}
                )
        if api_key is not None and request.url.path != "/healthz":
            supplied = request.headers.get("X-API-Key", "")
            if not hmac.compare_digest(supplied, api_key):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Invalid or missing API key"},
                    headers={"WWW-Authenticate": "ApiKey"},
                )
        return await call_next(request)

    @app.get("/healthz")
    def health() -> dict[str, Any]:
        """Liveness and non-sensitive worker/queue operational state."""
        worker_health = ingestion_worker.health()
        last_error = worker_health.pop("last_error", None)
        worker_health["has_error"] = bool(last_error)
        return {
            "status": "ok",
            "worker": worker_health,
            "jobs": job_store.counts(),
        }

    @app.post("/v1/jobs", status_code=202)
    def submit_job(payload: CreateJobRequest):
        """Queue one allowed local document for background ingestion."""
        source = validate_source(payload.source)
        job = job_store.enqueue(source)
        logger.info(
            "Ingestion job enqueued",
            extra={
                "event": "job_enqueued",
                "job_id": job.id,
                "source_name": source.name,
            },
        )
        return JSONResponse(
            status_code=202,
            content=job.to_dict(),
            headers={"Location": f"/v1/jobs/{job.id}"},
        )

    @app.get("/v1/jobs")
    def list_jobs(
        limit: int = Query(default=50, ge=1, le=500),
        status: str | None = Query(
            default=None, pattern="^(queued|running|succeeded|failed|cancelled)$"
        ),
    ) -> dict[str, Any]:
        """List recent ingestion jobs, optionally filtered by status."""
        jobs = job_store.list_jobs(limit=limit, status=status)
        return {"count": len(jobs), "jobs": [job.to_dict() for job in jobs]}

    @app.get("/v1/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, Any]:
        """Retrieve the current state and result of one ingestion job."""
        job = job_store.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Ingestion job not found")
        return job.to_dict()

    @app.delete("/v1/jobs/{job_id}")
    def cancel_job(job_id: str) -> dict[str, Any]:
        """Cancel a queued job; active jobs are allowed to finish."""
        if job_store.get(job_id) is None:
            raise HTTPException(status_code=404, detail="Ingestion job not found")
        try:
            return job_store.cancel(job_id).to_dict()
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/v1/jobs/{job_id}/retry")
    def retry_job(job_id: str) -> dict[str, Any]:
        """Manually retry a terminal failed job."""
        if job_store.get(job_id) is None:
            raise HTTPException(status_code=404, detail="Ingestion job not found")
        try:
            return job_store.retry(job_id).to_dict()
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/v1/worker/pause")
    def pause_worker() -> dict[str, Any]:
        """Pause new work claims while the current job completes."""
        ingestion_worker.pause()
        return ingestion_worker.health()

    @app.post("/v1/worker/resume")
    def resume_worker() -> dict[str, Any]:
        """Resume background work claims."""
        ingestion_worker.resume()
        return ingestion_worker.health()

    @app.get("/v1/search")
    def search(
        q: str = Query(min_length=1, max_length=2000),
        limit: int = Query(default=5, ge=1, le=50),
    ) -> dict[str, Any]:
        """Search indexed chunks and return their provenance and scores."""
        try:
            with ingestion_worker.pipeline_lock:
                results = pipeline.search(q, k=limit)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {
            "query": q,
            "count": len(results),
            "results": [
                {
                    "source": result.chunk.source,
                    "chunk_index": result.chunk.chunk_index,
                    "score": result.score,
                    "lexical_score": result.lexical_score,
                    "vector_score": result.vector_score,
                    "content": result.chunk.content,
                    "page_numbers": result.chunk.page_numbers,
                    "metadata": result.chunk.metadata,
                }
                for result in results
            ],
        }

    return app
