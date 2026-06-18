"""Hybrid lexical/vector retrieval with reciprocal-rank fusion."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from ..transformation.models import DocumentChunk
from .lexical import BM25Index
from .models import (
    EmbeddingBackend,
    Reranker,
    RetrievalResult,
    VectorStore,
    chunk_identity,
)
from .stores import InMemoryVectorStore


@dataclass(slots=True)
class _Candidate:
    chunk: DocumentChunk
    rrf_score: float = 0.0
    lexical_score: float | None = None
    vector_score: float | None = None
    reranker_score: float | None = None


class HybridRetriever:
    """Combine BM25 and vector rankings, optionally followed by a reranker.

    Set ``index_embeddings=False`` when the supplied vector store already
    contains embeddings for these chunks; query embeddings are still generated.
    """

    def __init__(
        self,
        chunks: Sequence[DocumentChunk],
        *,
        embedder: EmbeddingBackend | None = None,
        vector_store: VectorStore | None = None,
        reranker: Reranker | None = None,
        rrf_k: int = 60,
        index_embeddings: bool = True,
    ) -> None:
        if rrf_k < 1:
            raise ValueError("rrf_k must be at least 1")
        self.chunks = tuple(chunks)
        self.embedder = embedder
        self.reranker = reranker
        self.rrf_k = rrf_k
        self.lexical = BM25Index(self.chunks)
        self.vector_store = (
            vector_store if vector_store is not None else InMemoryVectorStore()
        )
        if embedder is not None and self.chunks and index_embeddings:
            vectors = embedder.embed_documents([chunk.content for chunk in self.chunks])
            if len(vectors) != len(self.chunks):
                raise ValueError(
                    "Embedding backend returned an unexpected number of vectors"
                )
            dimensions = None
            for vector in vectors:
                values = tuple(float(value) for value in vector)
                if not values:
                    raise ValueError("Embedding vectors must not be empty")
                if any(not math.isfinite(value) for value in values):
                    raise ValueError(
                        "Embedding vectors must contain only finite values"
                    )
                if dimensions is None:
                    dimensions = len(values)
                elif len(values) != dimensions:
                    raise ValueError(
                        "Embedding vectors must have consistent dimensions"
                    )
            self.vector_store.add(self.chunks, vectors)

    def search(
        self, query: str, *, k: int = 5, candidate_k: int | None = None
    ) -> tuple[RetrievalResult, ...]:
        if not query.strip():
            raise ValueError("query must not be empty")
        if k < 1:
            raise ValueError("k must be at least 1")
        limit = max(k * 4, 20) if candidate_k is None else candidate_k
        if limit < 1 or limit < k:
            raise ValueError("candidate_k must be at least k")
        lexical = self.lexical.search(query, limit)
        vector = []
        if self.embedder is not None:
            query_vector = tuple(
                float(value) for value in self.embedder.embed_query(query)
            )
            if not query_vector:
                raise ValueError("Query embedding must not be empty")
            if any(not math.isfinite(value) for value in query_vector):
                raise ValueError("Query embedding must contain only finite values")
            vector = self.vector_store.search(query_vector, limit)
        by_id: dict[str, _Candidate] = {}
        for rank, (chunk, score) in enumerate(lexical, 1):
            item = by_id.setdefault(chunk_identity(chunk), _Candidate(chunk=chunk))
            item.rrf_score += 1.0 / (self.rrf_k + rank)
            item.lexical_score = score
        for rank, (chunk, score) in enumerate(vector, 1):
            item = by_id.setdefault(chunk_identity(chunk), _Candidate(chunk=chunk))
            item.rrf_score += 1.0 / (self.rrf_k + rank)
            item.vector_score = score
        ranked = sorted(by_id.values(), key=lambda item: item.rrf_score, reverse=True)
        if self.reranker is not None and ranked:
            scores = self.reranker.score(query, [item.chunk.content for item in ranked])
            if len(scores) != len(ranked):
                raise ValueError("Reranker must return one score per candidate")
            normalized_scores = tuple(float(score) for score in scores)
            if any(not math.isfinite(score) for score in normalized_scores):
                raise ValueError("Reranker scores must contain only finite values")
            for item, score in zip(ranked, normalized_scores, strict=True):
                item.reranker_score = score
            ranked.sort(key=lambda item: item.reranker_score or 0.0, reverse=True)

        return tuple(
            RetrievalResult(
                chunk=item.chunk,
                score=(
                    item.reranker_score
                    if item.reranker_score is not None
                    else item.rrf_score
                ),
                rank=index,
                lexical_score=item.lexical_score,
                vector_score=item.vector_score,
                reranker_score=item.reranker_score,
                metadata={"fusion": "rrf", "rrf_score": item.rrf_score},
            )
            for index, item in enumerate(ranked[:k], 1)
        )
