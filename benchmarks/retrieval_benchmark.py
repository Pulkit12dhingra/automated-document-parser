"""Evaluate lexical, vector, and hybrid retrieval on a JSON benchmark dataset."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from automated_document_parser import (
    BM25Index,
    DocumentChunk,
    EmbeddingBackend,
    HashingEmbedder,
    InMemoryVectorStore,
    evaluate_retrieval,
)

DEFAULT_DATASET = Path(__file__).parent / "data" / "sample_retrieval.json"
_METRIC_NAMES = ("precision_at_k", "recall_at_k", "mrr", "ndcg_at_k")


def load_dataset(path: str | Path = DEFAULT_DATASET) -> tuple[dict[str, Any], str]:
    """Load a benchmark JSON file and return its parsed data and SHA-256."""
    raw = Path(path).read_bytes()
    try:
        dataset = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid benchmark JSON: {path}") from exc
    _validate_dataset(dataset)
    return dataset, hashlib.sha256(raw).hexdigest()


def _validate_dataset(dataset: Any) -> None:
    if not isinstance(dataset, dict):
        raise TypeError("Benchmark dataset must be a JSON object")
    documents = dataset.get("documents")
    queries = dataset.get("queries")
    if not isinstance(documents, list) or not documents:
        raise ValueError("Benchmark dataset must contain a non-empty documents list")
    if not isinstance(queries, list) or not queries:
        raise ValueError("Benchmark dataset must contain a non-empty queries list")

    document_ids: set[str] = set()
    for document in documents:
        if not isinstance(document, dict):
            raise TypeError("Each benchmark document must be an object")
        identifier = document.get("id")
        if not isinstance(identifier, str) or not identifier.strip():
            raise ValueError("Each benchmark document needs a non-empty string id")
        if identifier in document_ids:
            raise ValueError(f"Duplicate benchmark document id: {identifier}")
        if (
            not isinstance(document.get("content"), str)
            or not document["content"].strip()
        ):
            raise ValueError(f"Document {identifier} needs non-empty content")
        if not isinstance(document.get("source", identifier), str):
            raise TypeError(f"Document {identifier} source must be a string")
        document_ids.add(identifier)

    query_ids: set[str] = set()
    for query in queries:
        if not isinstance(query, dict):
            raise TypeError("Each benchmark query must be an object")
        identifier = query.get("id")
        if not isinstance(identifier, str) or not identifier.strip():
            raise ValueError("Each benchmark query needs a non-empty string id")
        if identifier in query_ids:
            raise ValueError(f"Duplicate benchmark query id: {identifier}")
        if not isinstance(query.get("text"), str) or not query["text"].strip():
            raise ValueError(f"Query {identifier} needs non-empty text")
        relevance = query.get("relevant")
        if not isinstance(relevance, dict) or not relevance:
            raise ValueError(f"Query {identifier} needs a non-empty relevant mapping")
        unknown = set(relevance).difference(document_ids)
        if unknown:
            raise ValueError(
                f"Query {identifier} references unknown document ids: {sorted(unknown)}"
            )
        for score in relevance.values():
            if (
                isinstance(score, bool)
                or not isinstance(score, (int, float))
                or not math.isfinite(score)
                or score < 0
            ):
                raise ValueError("Relevance grades must be finite non-negative numbers")
        if not any(score > 0 for score in relevance.values()):
            raise ValueError(
                f"Query {identifier} needs at least one positive relevance grade"
            )
        query_ids.add(identifier)


def _document_id(chunk: DocumentChunk) -> str:
    identifier = chunk.metadata.get("benchmark_id")
    if not isinstance(identifier, str):
        raise TypeError("Benchmark chunk is missing its benchmark_id metadata")
    return identifier


def _mean_metrics(
    per_query: Sequence[Mapping[str, float]],
) -> dict[str, float]:
    return {
        name: sum(metrics[name] for metrics in per_query) / len(per_query)
        for name in _METRIC_NAMES
    }


def run_benchmark(
    dataset: Mapping[str, Any],
    *,
    embedder: EmbeddingBackend | None = None,
    k: int = 5,
    rrf_k: int = 60,
    dataset_sha256: str | None = None,
) -> dict[str, Any]:
    """Run BM25, dense-vector, and RRF hybrid evaluations.

    The function accepts any ``EmbeddingBackend`` so callers can compare local
    or hosted models. The CLI uses ``HashingEmbedder`` as a deterministic,
    offline baseline. This sample benchmark is a smoke-test dataset, not a
    representative measure of production relevance.
    """
    if k < 1:
        raise ValueError("k must be at least 1")
    if rrf_k < 1:
        raise ValueError("rrf_k must be at least 1")
    _validate_dataset(dict(dataset))
    backend = embedder if embedder is not None else HashingEmbedder()

    chunks = tuple(
        DocumentChunk(
            content=document["content"],
            chunk_index=index,
            source=document.get("source", document["id"]),
            start_offset=0,
            end_offset=len(document["content"]),
            metadata={"benchmark_id": document["id"]},
        )
        for index, document in enumerate(dataset["documents"])
    )
    lexical_index = BM25Index(chunks)
    vector_store = InMemoryVectorStore()
    document_vectors = backend.embed_documents([chunk.content for chunk in chunks])
    vector_store.add(chunks, document_vectors)
    candidate_k = max(k * 4, 20)

    per_mode: dict[str, list[dict[str, Any]]] = {
        "bm25": [],
        "vector": [],
        "hybrid": [],
    }
    for query in dataset["queries"]:
        query_text = query["text"]
        relevant = {key for key, grade in query["relevant"].items() if grade > 0}
        grades = {key: float(grade) for key, grade in query["relevant"].items()}

        lexical_hits = lexical_index.search(query_text, candidate_k)
        vector_hits = vector_store.search(backend.embed_query(query_text), candidate_k)
        fused_scores: dict[str, float] = {}
        for rank, (chunk, _) in enumerate(lexical_hits, 1):
            identifier = _document_id(chunk)
            fused_scores[identifier] = fused_scores.get(identifier, 0.0) + 1.0 / (
                rrf_k + rank
            )
        for rank, (chunk, _) in enumerate(vector_hits, 1):
            identifier = _document_id(chunk)
            fused_scores[identifier] = fused_scores.get(identifier, 0.0) + 1.0 / (
                rrf_k + rank
            )
        hybrid_ranking = [
            identifier
            for identifier, _ in sorted(
                fused_scores.items(), key=lambda item: item[1], reverse=True
            )[:k]
        ]
        rankings = {
            "bm25": [_document_id(chunk) for chunk, _ in lexical_hits[:k]],
            "vector": [_document_id(chunk) for chunk, _ in vector_hits[:k]],
            "hybrid": hybrid_ranking,
        }
        for mode, retrieved in rankings.items():
            per_mode[mode].append(
                {
                    "query_id": query["id"],
                    "retrieved": retrieved,
                    "metrics": evaluate_retrieval(
                        retrieved,
                        relevant,
                        k=k,
                        graded_relevance=grades,
                    ),
                }
            )

    return {
        "dataset_sha256": dataset_sha256,
        "dataset_name": dataset.get("name", "unnamed"),
        "corpus_size": len(chunks),
        "query_count": len(dataset["queries"]),
        "k": k,
        "rrf_k": rrf_k,
        "embedding_backend": type(backend).__name__,
        "modes": {
            mode: {
                "mean_metrics": _mean_metrics(
                    [item["metrics"] for item in query_results]
                ),
                "per_query": query_results,
            }
            for mode, query_results in per_mode.items()
        },
        "limitations": [
            "The bundled sample corpus is a smoke-test fixture, not a representative production benchmark.",
            "HashingEmbedder is a deterministic lexical-feature baseline, not a semantic embedding model.",
            "Use domain-representative documents, queries, and judged relevance labels before selecting a production retriever.",
        ],
    }


def run_benchmark_file(
    path: str | Path = DEFAULT_DATASET,
    *,
    embedder: EmbeddingBackend | None = None,
    k: int = 5,
    rrf_k: int = 60,
) -> dict[str, Any]:
    """Load a JSON dataset and run the benchmark with a content fingerprint."""
    dataset, fingerprint = load_dataset(path)
    return run_benchmark(
        dataset,
        embedder=embedder,
        k=k,
        rrf_k=rrf_k,
        dataset_sha256=fingerprint,
    )
