"""Typed models and protocols for retrieval integrations."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from ..transformation.models import DocumentChunk


@dataclass(frozen=True, slots=True)
class RetrievalResult:
    """A retrieved chunk with ranking and source provenance."""

    chunk: DocumentChunk
    score: float
    rank: int
    lexical_score: float | None = None
    vector_score: float | None = None
    reranker_score: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class Tokenizer(Protocol):
    """Minimal tokenizer contract; implementations may wrap tiktoken or HF."""

    def count_tokens(self, text: str) -> int: ...


@runtime_checkable
class EmbeddingBackend(Protocol):
    """Provider-neutral embedding contract."""

    def embed_documents(self, texts: Sequence[str]) -> Sequence[Sequence[float]]: ...
    def embed_query(self, text: str) -> Sequence[float]: ...


@runtime_checkable
class Reranker(Protocol):
    """Optional relevance reranker. Return one relevance score per document."""

    def score(self, query: str, documents: Sequence[str]) -> Sequence[float]: ...


@runtime_checkable
class VectorStore(Protocol):
    """Minimal vector-store adapter contract."""

    def add(
        self, chunks: Sequence[DocumentChunk], vectors: Sequence[Sequence[float]]
    ) -> None: ...
    def search(
        self, vector: Sequence[float], k: int
    ) -> Sequence[tuple[DocumentChunk, float]]: ...
