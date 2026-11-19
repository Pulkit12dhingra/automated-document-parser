"""Command-line interface for document parsing and ingestion."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .backup import create_backup, restore_backup
from .ingestion import DocumentIngestionPipeline, IngestionConfig
from .jobs import SQLiteJobStore
from .logging_config import configure_logging
from .models import ParsedDocument
from .processor import DocumentProcessor
from .retrieval import HashingEmbedder, OpenAICompatibleEmbedder, SQLiteVectorStore


def _json_dump(payload: Any, *, indent: int | None = 2) -> str:
    """Serialize public result data without silently stringifying unknown values."""
    return json.dumps(payload, indent=indent, ensure_ascii=False, allow_nan=False)


def _add_pipeline_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--database",
        default=".adp/index.sqlite3",
        help="SQLite vector index path (default: .adp/index.sqlite3)",
    )
    parser.add_argument(
        "--pdf-loader-method",
        default="pypdf",
        help="PDF loader backend (default: pypdf)",
    )
    parser.add_argument(
        "--encoding", default="utf-8", help="Text-file encoding (default: utf-8)"
    )
    parser.add_argument(
        "--max-chars", type=int, default=2000, help="Maximum characters per chunk"
    )
    parser.add_argument(
        "--overlap", type=int, default=None, help="Chunk overlap in characters"
    )
    parser.add_argument(
        "--redact-pii",
        action="store_true",
        help="Redact supported PII before downstream processing",
    )
    parser.add_argument(
        "--no-classify", action="store_true", help="Disable document classification"
    )
    parser.add_argument(
        "--no-entity-extraction", action="store_true", help="Disable entity extraction"
    )
    parser.add_argument(
        "--embedding-backend",
        choices=("hashing", "openai-compatible"),
        default="hashing",
        help="Embedding backend; hashing is local and non-semantic",
    )
    parser.add_argument(
        "--embedding-model",
        default="text-embedding-3-small",
        help="Model for the openai-compatible backend",
    )
    parser.add_argument(
        "--embedding-base-url",
        default=None,
        help="Optional OpenAI-compatible API base URL (for example, a local Ollama endpoint)",
    )
    parser.add_argument(
        "--embedding-api-key-env",
        default="OPENAI_API_KEY",
        help="Environment variable containing the embedding API key",
    )
    parser.add_argument(
        "--embedding-dimensions",
        type=int,
        default=None,
        help="Expected embedding dimensions (must match the existing index)",
    )


def _build_embedder(args: argparse.Namespace):
    if args.embedding_backend == "hashing":
        return HashingEmbedder(
            dimensions=(
                args.embedding_dimensions
                if args.embedding_dimensions is not None
                else 384
            )
        )
    api_key = os.environ.get(args.embedding_api_key_env)
    if not api_key and not args.embedding_base_url:
        raise ValueError(
            f"Set {args.embedding_api_key_env} or provide --embedding-base-url "
            "for an OpenAI-compatible embedding service"
        )
    return OpenAICompatibleEmbedder(
        model=args.embedding_model,
        api_key=api_key or ("not-needed" if args.embedding_base_url else None),
        base_url=args.embedding_base_url,
        dimensions=args.embedding_dimensions,
    )


def _build_config(args: argparse.Namespace) -> IngestionConfig:
    return IngestionConfig(
        pdf_loader_method=args.pdf_loader_method,
        encoding=args.encoding,
        redact_pii=args.redact_pii,
        classify=not args.no_classify,
        extract_entities=not args.no_entity_extraction,
        max_chars=args.max_chars,
        overlap=args.overlap,
    )


def _ingest(args: argparse.Namespace) -> int:
    database = Path(args.database).expanduser()
    database.parent.mkdir(parents=True, exist_ok=True)
    embedder = _build_embedder(args)
    config = _build_config(args)
    with SQLiteVectorStore(database) as store:
        pipeline = DocumentIngestionPipeline(
            config=config, embedder=embedder, vector_store=store
        )
        batch = pipeline.ingest_many(args.files, strict=args.strict)
    payload = {
        "database": str(database.resolve()),
        "succeeded": batch.succeeded,
        "failed": batch.failed,
        "results": [
            {
                "source": result.source,
                "ingestion_id": result.ingestion_id,
                "content_sha256": result.content_sha256,
                "chunks": len(result.chunks),
                "embedded_chunks": result.embedded_chunks,
                "stored_chunks": result.stored_chunks,
                "classification": result.classification.label
                if result.classification
                else None,
                "entities": len(result.entities),
                "redactions": result.redaction.redaction_count
                if result.redaction
                else 0,
                "stage_durations_ms": dict(result.stage_durations_ms),
            }
            for result in batch.results
        ],
        "failures": [asdict(failure) for failure in batch.failures],
    }
    print(_json_dump(payload))
    return 1 if batch.failed else 0


def _search(args: argparse.Namespace) -> int:
    database = Path(args.database).expanduser()
    if not database.is_file():
        raise FileNotFoundError(f"Index database does not exist: {database}")
    embedder = _build_embedder(args)
    with SQLiteVectorStore(database) as store:
        pipeline = DocumentIngestionPipeline(embedder=embedder, vector_store=store)
        results = pipeline.search(args.query, k=args.limit)
    print(
        _json_dump(
            {
                "query": args.query,
                "count": len(results),
                "results": [
                    {
                        "source": result.chunk.source,
                        "chunk_index": result.chunk.chunk_index,
                        "score": result.score,
                        "content": result.chunk.content,
                        "page_numbers": result.chunk.page_numbers,
                        "metadata": result.chunk.metadata,
                    }
                    for result in results
                ],
            }
        )
    )
    return 0


def _inspect(args: argparse.Namespace) -> int:
    document: ParsedDocument = DocumentProcessor().process(
        args.file,
        pdf_loader_method=args.pdf_loader_method,
        encoding=args.encoding,
    )
    print(_json_dump(document.to_dict()))
    return 0


def _serve(args: argparse.Namespace) -> int:
    try:
        import uvicorn
    except ImportError as exc:
        raise ImportError(
            "The API server requires the optional 'api' dependencies. Install "
            "them with `pip install automated-document-parser[api]`."
        ) from exc

    from .api import create_app

    api_key = os.environ.get(args.api_key_env)
    if args.host not in {"127.0.0.1", "localhost", "::1"} and not api_key:
        raise ValueError(
            f"Set {args.api_key_env} before binding to {args.host}; "
            "network-accessible API deployments require an API key"
        )
    database = Path(args.database).expanduser()
    jobs_database = Path(args.jobs_database).expanduser()
    database.parent.mkdir(parents=True, exist_ok=True)
    jobs_database.parent.mkdir(parents=True, exist_ok=True)
    config = _build_config(args)
    embedder = _build_embedder(args)
    with (
        SQLiteVectorStore(database) as vector_store,
        SQLiteJobStore(jobs_database) as job_store,
    ):
        pipeline = DocumentIngestionPipeline(
            config=config, embedder=embedder, vector_store=vector_store
        )
        app = create_app(
            pipeline=pipeline,
            job_store=job_store,
            allowed_roots=args.allowed_root,
            api_key=api_key,
            max_file_size_bytes=args.max_file_size_mb * 1024 * 1024,
            rate_limit_requests=args.rate_limit_requests,
            rate_limit_window_seconds=args.rate_limit_window_seconds,
            rate_limit_max_clients=args.rate_limit_max_clients,
            max_job_attempts=args.max_job_attempts,
            retry_base_delay=args.retry_base_delay,
            retry_max_delay=args.retry_max_delay,
            retry_jitter_fraction=args.retry_jitter_fraction,
        )
        uvicorn.run(
            app,
            host=args.host,
            port=args.port,
            log_level=args.log_level,
        )
    return 0


def _backup(args: argparse.Namespace) -> int:
    payload = create_backup(
        index_database=args.database,
        jobs_database=args.jobs_database,
        destination=args.destination,
        retention_count=args.retention_count,
    )
    print(_json_dump(payload))
    return 0


def _restore(args: argparse.Namespace) -> int:
    payload = restore_backup(backup=args.backup, target=args.target_dir)
    print(_json_dump(payload))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser (exposed for help and contract tests)."""
    parser = argparse.ArgumentParser(
        prog="adp",
        description="Parse, ingest and search documents with Automated Document Parser.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser(
        "inspect",
        help="Parse one document and print its structured representation as JSON",
    )
    inspect_parser.add_argument("file", help="Path to a supported document")
    inspect_parser.add_argument("--pdf-loader-method", default="pypdf")
    inspect_parser.add_argument("--encoding", default="utf-8")
    inspect_parser.add_argument(
        "--log-level",
        choices=("critical", "error", "warning", "info", "debug"),
        default="info",
    )
    inspect_parser.add_argument(
        "--log-format", choices=("json", "human"), default="json"
    )
    inspect_parser.set_defaults(handler=_inspect)

    ingest_parser = subparsers.add_parser(
        "ingest", help="Ingest documents and persist chunks and embeddings"
    )
    ingest_parser.add_argument("files", nargs="+", help="One or more document paths")
    _add_pipeline_options(ingest_parser)
    ingest_parser.add_argument(
        "--strict", action="store_true", help="Stop on the first document failure"
    )
    ingest_parser.add_argument(
        "--log-level",
        choices=("critical", "error", "warning", "info", "debug"),
        default="info",
    )
    ingest_parser.add_argument(
        "--log-format", choices=("json", "human"), default="json"
    )
    ingest_parser.set_defaults(handler=_ingest)

    search_parser = subparsers.add_parser(
        "search", help="Search a previously created SQLite index"
    )
    search_parser.add_argument("query", help="Search query")
    search_parser.add_argument("--database", default=".adp/index.sqlite3")
    search_parser.add_argument("--limit", type=int, default=5)
    search_parser.add_argument(
        "--embedding-backend",
        choices=("hashing", "openai-compatible"),
        default="hashing",
    )
    search_parser.add_argument("--embedding-model", default="text-embedding-3-small")
    search_parser.add_argument("--embedding-base-url", default=None)
    search_parser.add_argument("--embedding-api-key-env", default="OPENAI_API_KEY")
    search_parser.add_argument("--embedding-dimensions", type=int, default=None)
    search_parser.add_argument(
        "--log-level",
        choices=("critical", "error", "warning", "info", "debug"),
        default="info",
    )
    search_parser.add_argument(
        "--log-format", choices=("json", "human"), default="json"
    )
    search_parser.set_defaults(handler=_search)

    serve_parser = subparsers.add_parser(
        "serve", help="Run the optional HTTP API and background ingestion worker"
    )
    _add_pipeline_options(serve_parser)
    serve_parser.add_argument("--jobs-database", default=".adp/jobs.sqlite3")
    serve_parser.add_argument(
        "--allowed-root",
        action="append",
        required=True,
        help="Directory from which the API may ingest files; repeat to allow multiple roots",
    )
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8000)
    serve_parser.add_argument("--api-key-env", default="ADP_API_KEY")
    serve_parser.add_argument("--max-file-size-mb", type=int, default=100)
    serve_parser.add_argument(
        "--rate-limit-requests",
        type=int,
        default=120,
        help="Maximum requests per client per rate-limit window (default: 120)",
    )
    serve_parser.add_argument(
        "--rate-limit-window-seconds",
        type=float,
        default=60.0,
        help="Sliding-window duration in seconds (default: 60)",
    )
    serve_parser.add_argument(
        "--rate-limit-max-clients",
        type=int,
        default=10_000,
        help="Maximum in-memory client entries (default: 10000)",
    )
    serve_parser.add_argument("--max-job-attempts", type=int, default=3)
    serve_parser.add_argument("--retry-base-delay", type=float, default=1.0)
    serve_parser.add_argument("--retry-max-delay", type=float, default=30.0)
    serve_parser.add_argument("--retry-jitter-fraction", type=float, default=0.2)
    serve_parser.add_argument(
        "--log-level",
        choices=("critical", "error", "warning", "info", "debug"),
        default="info",
    )
    serve_parser.add_argument("--log-format", choices=("json", "human"), default="json")
    serve_parser.set_defaults(handler=_serve)

    backup_parser = subparsers.add_parser(
        "backup", help="Create a verified backup of existing SQLite state"
    )
    backup_parser.add_argument("--database", default=".adp/index.sqlite3")
    backup_parser.add_argument("--jobs-database", default=".adp/jobs.sqlite3")
    backup_parser.add_argument("--destination", default=".adp/backups")
    backup_parser.add_argument(
        "--retention-count",
        type=int,
        default=7,
        help="Keep this many completed backups; use 0 to disable pruning (default: 7)",
    )
    backup_parser.add_argument(
        "--log-level",
        choices=("critical", "error", "warning", "info", "debug"),
        default="info",
    )
    backup_parser.add_argument(
        "--log-format", choices=("json", "human"), default="json"
    )
    backup_parser.set_defaults(handler=_backup)

    restore_parser = subparsers.add_parser(
        "restore", help="Verify and restore a backup into a new directory"
    )
    restore_parser.add_argument("backup", help="Path to a backup directory")
    restore_parser.add_argument(
        "--target-dir",
        required=True,
        help="New, non-existent directory for restored databases",
    )
    restore_parser.add_argument(
        "--log-level",
        choices=("critical", "error", "warning", "info", "debug"),
        default="info",
    )
    restore_parser.add_argument(
        "--log-format", choices=("json", "human"), default="json"
    )
    restore_parser.set_defaults(handler=_restore)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if getattr(args, "limit", 1) < 1:
            parser.error("--limit must be at least 1")
        if getattr(args, "port", 1) < 1 or getattr(args, "port", 1) > 65535:
            parser.error("--port must be between 1 and 65535")
        if getattr(args, "max_file_size_mb", 1) < 1:
            parser.error("--max-file-size-mb must be at least 1")
        if getattr(args, "retention_count", 0) < 0:
            parser.error("--retention-count must be non-negative")
        if getattr(args, "rate_limit_requests", 1) < 1:
            parser.error("--rate-limit-requests must be at least 1")
        if getattr(args, "rate_limit_window_seconds", 1.0) <= 0:
            parser.error("--rate-limit-window-seconds must be positive")
        if getattr(args, "rate_limit_max_clients", 1) < 1:
            parser.error("--rate-limit-max-clients must be at least 1")
        if getattr(args, "max_job_attempts", 1) < 1:
            parser.error("--max-job-attempts must be at least 1")
        if getattr(args, "retry_base_delay", 0.0) < 0:
            parser.error("--retry-base-delay must be non-negative")
        if getattr(args, "retry_max_delay", 0.0) < getattr(
            args, "retry_base_delay", 0.0
        ):
            parser.error("--retry-max-delay must be at least --retry-base-delay")
        if not 0 <= getattr(args, "retry_jitter_fraction", 0.2) <= 1:
            parser.error("--retry-jitter-fraction must be between 0 and 1")
        configure_logging(
            getattr(args, "log_level", "info"),
            log_format=getattr(args, "log_format", "json"),
        )
        return args.handler(args)
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    except Exception as exc:  # noqa: BLE001 - CLI boundary converts command failures to exit codes.
        print(f"adp: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
