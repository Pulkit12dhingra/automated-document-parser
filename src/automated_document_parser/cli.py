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

from .ingestion import DocumentIngestionPipeline, IngestionConfig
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
        return HashingEmbedder(dimensions=args.embedding_dimensions or 384)
    api_key = os.environ.get(args.embedding_api_key_env)
    if not api_key and not args.embedding_base_url:
        raise ValueError(
            f"Set {args.embedding_api_key_env} or provide --embedding-base-url "
            "for an OpenAI-compatible embedding service"
        )
    return OpenAICompatibleEmbedder(
        model=args.embedding_model,
        api_key=api_key,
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
    inspect_parser.set_defaults(handler=_inspect)

    ingest_parser = subparsers.add_parser(
        "ingest", help="Ingest documents and persist chunks and embeddings"
    )
    ingest_parser.add_argument("files", nargs="+", help="One or more document paths")
    _add_pipeline_options(ingest_parser)
    ingest_parser.add_argument(
        "--strict", action="store_true", help="Stop on the first document failure"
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
    search_parser.set_defaults(handler=_search)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if getattr(args, "limit", 1) < 1:
            parser.error("--limit must be at least 1")
        return args.handler(args)
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    except Exception as exc:  # noqa: BLE001 - CLI boundary converts command failures to exit codes.
        print(f"adp: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
