"""Dependency-free BM25 lexical retrieval."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence

from ..transformation.models import DocumentChunk


def _tokens(text: str) -> list[str]:
    return re.findall(r"[\w]+", text.casefold())


class BM25Index:
    """Okapi BM25 index suitable for modest in-process collections."""

    def __init__(
        self, chunks: Sequence[DocumentChunk], *, k1: float = 1.5, b: float = 0.75
    ) -> None:
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("k1 must be positive and b must be between 0 and 1")
        self.chunks = tuple(chunks)
        self.k1, self.b = k1, b
        self._terms = [Counter(_tokens(chunk.content)) for chunk in chunks]
        self._lengths = [sum(counts.values()) for counts in self._terms]
        self._avgdl = sum(self._lengths) / len(self._lengths) if self._lengths else 0.0
        self._df: Counter[str] = Counter()
        for terms in self._terms:
            self._df.update(terms.keys())

    def search(self, query: str, k: int = 10) -> list[tuple[DocumentChunk, float]]:
        if k < 1:
            raise ValueError("k must be at least 1")
        query_terms = _tokens(query)
        n = len(self.chunks)
        scored: list[tuple[DocumentChunk, float]] = []
        for chunk, terms, length in zip(
            self.chunks, self._terms, self._lengths, strict=True
        ):
            score = 0.0
            for term in query_terms:
                frequency = terms.get(term, 0)
                if not frequency:
                    continue
                df = self._df[term]
                idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
                denominator = frequency + self.k1 * (
                    1 - self.b + self.b * length / (self._avgdl or 1)
                )
                score += idf * frequency * (self.k1 + 1) / denominator
            if score > 0:
                scored.append((chunk, score))
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:k]
