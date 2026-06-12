"""Standard ranking metrics for retrieval experiments."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence


def precision_at_k(retrieved: Sequence[str], relevant: set[str], k: int) -> float:
    _validate_k(k)
    return sum(item in relevant for item in retrieved[:k]) / k


def recall_at_k(retrieved: Sequence[str], relevant: set[str], k: int) -> float:
    _validate_k(k)
    return (
        sum(item in relevant for item in retrieved[:k]) / len(relevant)
        if relevant
        else 0.0
    )


def mean_reciprocal_rank(retrieved: Sequence[str], relevant: set[str]) -> float:
    return next(
        (1.0 / rank for rank, item in enumerate(retrieved, 1) if item in relevant), 0.0
    )


def ndcg_at_k(
    retrieved: Sequence[str], relevance: Mapping[str, float], k: int
) -> float:
    _validate_k(k)
    gains = [max(0.0, float(relevance.get(item, 0.0))) for item in retrieved[:k]]
    dcg = sum((2**gain - 1) / math.log2(rank + 1) for rank, gain in enumerate(gains, 1))
    ideal = sorted(
        (max(0.0, float(score)) for score in relevance.values()), reverse=True
    )[:k]
    idcg = sum(
        (2**gain - 1) / math.log2(rank + 1) for rank, gain in enumerate(ideal, 1)
    )
    return dcg / idcg if idcg else 0.0


def evaluate_retrieval(
    retrieved: Sequence[str],
    relevant: set[str],
    *,
    k: int = 5,
    graded_relevance: Mapping[str, float] | None = None,
) -> dict[str, float]:
    return {
        "precision_at_k": precision_at_k(retrieved, relevant, k),
        "recall_at_k": recall_at_k(retrieved, relevant, k),
        "mrr": mean_reciprocal_rank(retrieved, relevant),
        "ndcg_at_k": ndcg_at_k(
            retrieved, graded_relevance or {item: 1.0 for item in relevant}, k
        ),
    }


def _validate_k(k: int) -> None:
    if k < 1:
        raise ValueError("k must be at least 1")
