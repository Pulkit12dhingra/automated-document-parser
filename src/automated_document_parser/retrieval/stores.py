"""Reference in-memory vector store and cosine similarity."""

from __future__ import annotations

import math
from collections.abc import Sequence

from ..transformation.models import DocumentChunk


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right):
        raise ValueError("Embedding dimensions must match")
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return sum(a * b for a, b in zip(left, right, strict=True)) / (
        left_norm * right_norm
    )


class InMemoryVectorStore:
    """Simple exact-search adapter intended for small corpora and testing."""

    def __init__(self) -> None:
        self._items: list[tuple[DocumentChunk, tuple[float, ...]]] = []

    def add(
        self, chunks: Sequence[DocumentChunk], vectors: Sequence[Sequence[float]]
    ) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("Each chunk must have exactly one vector")
        if vectors and any(len(vector) != len(vectors[0]) for vector in vectors):
            raise ValueError("All vectors must have the same dimensions")
        self._items.extend(
            (chunk, tuple(float(v) for v in vector))
            for chunk, vector in zip(chunks, vectors, strict=True)
        )

    def search(
        self, vector: Sequence[float], k: int
    ) -> list[tuple[DocumentChunk, float]]:
        if k < 1:
            raise ValueError("k must be at least 1")
        if self._items and len(vector) != len(self._items[0][1]):
            raise ValueError("Query embedding dimension does not match indexed vectors")
        ranked = [
            (chunk, cosine_similarity(vector, stored)) for chunk, stored in self._items
        ]
        ranked.sort(key=lambda item: item[1], reverse=True)
        return ranked[:k]

    def __len__(self) -> int:
        return len(self._items)
