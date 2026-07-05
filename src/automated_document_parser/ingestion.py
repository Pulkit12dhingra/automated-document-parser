"""End-to-end document ingestion orchestration."""

from __future__ import annotations

import hashlib
import logging
import math
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .intelligence.models import (
    DocumentClassification,
    ExtractedEntity,
    StructuredExtraction,
)
from .models import ParsedDocument
from .processor import DocumentProcessor
from .retrieval import EmbeddingBackend, HybridRetriever, InMemoryVectorStore
from .retrieval.models import RetrievalResult, VectorStore
from .transformation.models import DocumentChunk, RedactionResult

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class IngestionConfig:
    """Default processing policy for an ingestion pipeline.

    Redaction is opt-in. When enabled, the pipeline only classifies, extracts,
    chunks, embeds and indexes the redacted representation.
    """

    pdf_loader_method: str = "pypdf"
    encoding: str = "utf-8"
    normalize: bool = True
    redact_pii: bool = False
    pii_categories: tuple[str, ...] | None = None
    classify: bool = True
    extract_entities: bool = True
    max_chars: int = 2000
    overlap: int | None = None
    respect_element_boundaries: bool = True

    def __post_init__(self) -> None:
        if not self.pdf_loader_method.strip():
            raise ValueError("pdf_loader_method must not be empty")
        if not self.encoding.strip():
            raise ValueError("encoding must not be empty")
        if self.max_chars < 1:
            raise ValueError("max_chars must be at least 1")
        if self.overlap is not None and not 0 <= self.overlap < self.max_chars:
            raise ValueError("overlap must be non-negative and smaller than max_chars")
        if self.pii_categories is not None and not self.redact_pii:
            raise ValueError("pii_categories requires redact_pii=True")


@dataclass(frozen=True, slots=True)
class IngestionResult:
    """Auditable outcome of processing and optionally indexing one source."""

    ingestion_id: str
    source: str
    content_sha256: str
    document: ParsedDocument
    chunks: tuple[DocumentChunk, ...]
    classification: DocumentClassification | None = None
    entities: tuple[ExtractedEntity, ...] = ()
    extraction: StructuredExtraction | None = None
    redaction: RedactionResult | None = None
    embedded_chunks: int = 0
    stored_chunks: int = 0
    stage_durations_ms: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class IngestionFailure:
    """A per-source failure captured by non-strict batch ingestion."""

    source: str
    error_type: str
    message: str


@dataclass(frozen=True, slots=True)
class BatchIngestionResult:
    """Successful results and failures from a sequential batch."""

    results: tuple[IngestionResult, ...]
    failures: tuple[IngestionFailure, ...]

    @property
    def succeeded(self) -> int:
        return len(self.results)

    @property
    def failed(self) -> int:
        return len(self.failures)


class DocumentIngestionPipeline:
    """Connect parsing, privacy, intelligence, chunking and vector indexing.

    The pipeline is deliberately provider-neutral. Supply an embedding backend
    and, optionally, a vector-store adapter. Without an embedder, ingestion
    remains fully usable and :meth:`search` performs lexical BM25 retrieval.
    """

    def __init__(
        self,
        processor: DocumentProcessor | None = None,
        *,
        config: IngestionConfig | None = None,
        embedder: EmbeddingBackend | None = None,
        vector_store: VectorStore | None = None,
    ) -> None:
        if vector_store is not None and embedder is None:
            raise ValueError("an embedder is required when a vector_store is supplied")
        self.processor = processor or DocumentProcessor()
        self.config = config or IngestionConfig()
        self.embedder = embedder
        if vector_store is not None:
            self.vector_store = vector_store
        elif embedder is not None:
            self.vector_store = InMemoryVectorStore()
        else:
            self.vector_store = None
        self._chunks: dict[str, DocumentChunk] = {}
        self._retriever: HybridRetriever | None = None

    @staticmethod
    def _elapsed(started: float) -> float:
        return round((time.perf_counter() - started) * 1000, 3)

    def ingest(
        self,
        source: str | Path,
        *,
        schema: Mapping[str, Any] | None = None,
        pdf_loader_method: str | None = None,
        encoding: str | None = None,
        **loader_options: Any,
    ) -> IngestionResult:
        """Run the complete ingestion flow for one local document.

        Loader-specific options are forwarded to ``DocumentProcessor.process``.
        Exceptions are propagated so callers can apply their own retry policy.
        """
        source_path = str(Path(source).expanduser().resolve())
        source_name = Path(source_path).name
        timings: dict[str, float] = {}
        logger.info(
            "Document ingestion started",
            extra={"event": "ingestion_started", "source_name": source_name},
        )

        started = time.perf_counter()
        document = self.processor.process(
            source_path,
            pdf_loader_method=(
                self.config.pdf_loader_method
                if pdf_loader_method is None
                else pdf_loader_method
            ),
            encoding=self.config.encoding if encoding is None else encoding,
            **loader_options,
        )
        timings["parse"] = self._elapsed(started)

        if self.config.normalize:
            started = time.perf_counter()
            document = self.processor.normalize(document)
            timings["normalize"] = self._elapsed(started)

        redaction: RedactionResult | None = None
        if self.config.redact_pii:
            started = time.perf_counter()
            redaction = self.processor.redact(
                document, categories=self.config.pii_categories
            )
            document = redaction.redacted_document
            timings["redact"] = self._elapsed(started)

        classification = None
        if self.config.classify:
            started = time.perf_counter()
            classification = self.processor.classify(document)
            timings["classify"] = self._elapsed(started)

        entities: tuple[ExtractedEntity, ...] = ()
        if self.config.extract_entities:
            started = time.perf_counter()
            entities = self.processor.extract_entities(document)
            timings["extract_entities"] = self._elapsed(started)

        extraction = None
        if schema is not None:
            started = time.perf_counter()
            extraction = self.processor.extract(document, schema)
            timings["schema_extract"] = self._elapsed(started)

        started = time.perf_counter()
        chunks = self.processor.chunk(
            document,
            max_chars=self.config.max_chars,
            overlap=self.config.overlap,
            respect_element_boundaries=self.config.respect_element_boundaries,
        )
        content_digest = hashlib.sha256(document.content.encode("utf-8")).hexdigest()
        ingestion_id = hashlib.sha256(
            f"{document.source}\0{content_digest}".encode()
        ).hexdigest()
        chunks = tuple(
            DocumentChunk(
                content=chunk.content,
                chunk_index=chunk.chunk_index,
                source=chunk.source,
                start_offset=chunk.start_offset,
                end_offset=chunk.end_offset,
                page_numbers=chunk.page_numbers,
                element_indices=chunk.element_indices,
                element_types=chunk.element_types,
                metadata={
                    **chunk.metadata,
                    "ingestion_id": ingestion_id,
                    "content_sha256": content_digest,
                },
            )
            for chunk in chunks
        )
        timings["chunk"] = self._elapsed(started)

        embedded_chunks = 0
        stored_chunks = 0
        if self.embedder is not None and chunks:
            started = time.perf_counter()
            raw_vectors = self.embedder.embed_documents(
                [chunk.content for chunk in chunks]
            )
            if len(raw_vectors) != len(chunks):
                raise ValueError(
                    "embedding backend returned an unexpected number of vectors"
                )
            vectors: list[tuple[float, ...]] = []
            expected_dimensions: int | None = None
            for raw_vector in raw_vectors:
                try:
                    vector = tuple(float(value) for value in raw_vector)
                except (TypeError, ValueError, OverflowError) as exc:
                    raise ValueError(
                        "embedding vectors must contain numeric values"
                    ) from exc
                if not vector or any(not math.isfinite(value) for value in vector):
                    raise ValueError("embedding vectors must be non-empty and finite")
                if expected_dimensions is None:
                    expected_dimensions = len(vector)
                elif len(vector) != expected_dimensions:
                    raise ValueError(
                        "embedding vectors must have consistent dimensions"
                    )
                vectors.append(vector)
            assert self.vector_store is not None
            replace_source = getattr(self.vector_store, "replace_source", None)
            if callable(replace_source):
                replace_source(chunks, vectors, source=document.source)
            else:
                self.vector_store.add(chunks, vectors)
            embedded_chunks = len(vectors)
            stored_chunks = len(chunks)
            timings["embed_and_store"] = self._elapsed(started)
        elif self.embedder is not None:
            # An empty re-ingestion must still remove stale chunks from replaceable stores.
            assert self.vector_store is not None
            replace_source = getattr(self.vector_store, "replace_source", None)
            if callable(replace_source):
                replace_source((), (), source=document.source)
                timings["embed_and_store"] = 0.0

        self._chunks = {
            key: chunk
            for key, chunk in self._chunks.items()
            if chunk.source != document.source
        }
        for chunk in chunks:
            self._chunks[f"{chunk.source}:{chunk.chunk_index}"] = chunk
        self._retriever = None
        timings["total"] = round(sum(timings.values()), 3)
        logger.info(
            "Document ingestion completed",
            extra={
                "event": "ingestion_completed",
                "source_name": source_name,
                "ingestion_id": ingestion_id,
                "content_sha256": content_digest,
                "chunk_count": len(chunks),
                "embedded_chunks": embedded_chunks,
                "stored_chunks": stored_chunks,
                "stage_durations_ms": dict(timings),
                "duration_ms": timings["total"],
            },
        )
        return IngestionResult(
            ingestion_id=ingestion_id,
            source=document.source,
            content_sha256=content_digest,
            document=document,
            chunks=chunks,
            classification=classification,
            entities=entities,
            extraction=extraction,
            redaction=redaction,
            embedded_chunks=embedded_chunks,
            stored_chunks=stored_chunks,
            stage_durations_ms=dict(timings),
        )

    def ingest_many(
        self,
        sources: Iterable[str | Path],
        *,
        strict: bool = False,
        schema: Mapping[str, Any] | None = None,
        pdf_loader_method: str | None = None,
        encoding: str | None = None,
        **loader_options: Any,
    ) -> BatchIngestionResult:
        """Ingest sources sequentially, optionally collecting per-file failures."""
        results: list[IngestionResult] = []
        failures: list[IngestionFailure] = []
        for source in sources:
            try:
                results.append(
                    self.ingest(
                        source,
                        schema=schema,
                        pdf_loader_method=pdf_loader_method,
                        encoding=encoding,
                        **loader_options,
                    )
                )
            except Exception as exc:
                logger.error(
                    "Document ingestion failed",
                    extra={
                        "event": "ingestion_failed",
                        "source_name": Path(source).name,
                        "error_type": type(exc).__name__,
                    },
                )
                if strict:
                    raise
                failures.append(
                    IngestionFailure(
                        source=str(source),
                        error_type=type(exc).__name__,
                        message=str(exc),
                    )
                )
        return BatchIngestionResult(tuple(results), tuple(failures))

    def create_retriever(self) -> HybridRetriever:
        """Build or reuse a hybrid retriever over the indexed corpus."""
        if self._retriever is not None:
            return self._retriever
        chunks = tuple(self._chunks.values())
        list_chunks = getattr(self.vector_store, "list_chunks", None)
        if callable(list_chunks):
            chunks = tuple(list_chunks())
        if not chunks:
            raise ValueError("ingest at least one non-empty document before retrieval")
        self._retriever = HybridRetriever(
            chunks,
            embedder=self.embedder,
            vector_store=self.vector_store,
            index_embeddings=False,
        )
        return self._retriever

    def search(
        self, query: str, *, k: int = 5, candidate_k: int | None = None
    ) -> tuple[RetrievalResult, ...]:
        """Search ingested documents using BM25 and optional vector similarity."""
        return self.create_retriever().search(query, k=k, candidate_k=candidate_k)
