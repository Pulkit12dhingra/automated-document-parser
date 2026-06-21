"""Tests for the reproducible retrieval benchmark harness."""

import hashlib
import json

import pytest

from automated_document_parser import HashingEmbedder
from benchmarks.retrieval_benchmark import (
    DEFAULT_DATASET,
    load_dataset,
    run_benchmark,
    run_benchmark_file,
)


def test_sample_benchmark_reports_all_modes_and_fingerprint():
    result = run_benchmark_file(DEFAULT_DATASET, k=3)

    assert (
        result["dataset_sha256"]
        == hashlib.sha256(DEFAULT_DATASET.read_bytes()).hexdigest()
    )
    assert result["corpus_size"] == 10
    assert result["query_count"] == 10
    assert set(result["modes"]) == {"bm25", "vector", "hybrid"}
    for mode in result["modes"].values():
        assert set(mode["mean_metrics"]) == {
            "precision_at_k",
            "recall_at_k",
            "mrr",
            "ndcg_at_k",
        }
        assert len(mode["per_query"]) == 10


def test_benchmark_metrics_are_reproducible_for_same_backend():
    dataset, fingerprint = load_dataset(DEFAULT_DATASET)
    first = run_benchmark(
        dataset,
        embedder=HashingEmbedder(dimensions=64),
        k=3,
        dataset_sha256=fingerprint,
    )
    second = run_benchmark(
        dataset,
        embedder=HashingEmbedder(dimensions=64),
        k=3,
        dataset_sha256=fingerprint,
    )

    assert first["modes"] == second["modes"]
    assert first["dataset_sha256"] == second["dataset_sha256"]


def test_benchmark_accepts_injected_embedding_backend():
    class TestEmbedder:
        def __init__(self):
            self.document_calls = 0
            self.query_calls = 0

        def embed_documents(self, texts):
            self.document_calls += 1
            return [[float(index + 1), 1.0] for index, _ in enumerate(texts)]

        def embed_query(self, text):
            self.query_calls += 1
            return [1.0, 1.0]

    dataset, _ = load_dataset(DEFAULT_DATASET)
    embedder = TestEmbedder()
    result = run_benchmark(dataset, embedder=embedder, k=2)
    assert result["embedding_backend"] == "TestEmbedder"
    assert embedder.document_calls == 1
    assert embedder.query_calls == len(dataset["queries"])


def test_dataset_validation_rejects_duplicate_ids_and_unknown_relevance(tmp_path):
    dataset = {
        "documents": [
            {"id": "a", "content": "document a"},
            {"id": "a", "content": "document b"},
        ],
        "queries": [{"id": "q", "text": "query", "relevant": {"a": 1}}],
    }
    path = tmp_path / "duplicate.json"
    path.write_text(json.dumps(dataset), encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate benchmark document"):
        load_dataset(path)

    dataset["documents"] = [{"id": "a", "content": "document a"}]
    dataset["queries"][0]["relevant"] = {"missing": 1}
    path.write_text(json.dumps(dataset), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown document ids"):
        load_dataset(path)


def test_dataset_validation_rejects_non_finite_relevance(tmp_path):
    dataset = {
        "documents": [{"id": "a", "content": "document a"}],
        "queries": [{"id": "q", "text": "query", "relevant": {"a": float("nan")}}],
    }
    path = tmp_path / "non-finite.json"
    path.write_text(json.dumps(dataset), encoding="utf-8")
    with pytest.raises(ValueError, match="finite non-negative"):
        load_dataset(path)


def test_benchmark_validates_k_and_rrf_k():
    dataset, _ = load_dataset(DEFAULT_DATASET)
    with pytest.raises(ValueError, match="k must be at least 1"):
        run_benchmark(dataset, k=0)
    with pytest.raises(ValueError, match="rrf_k must be at least 1"):
        run_benchmark(dataset, rrf_k=0)


def test_dataset_validation_requires_positive_relevance(tmp_path):
    dataset = {
        "documents": [{"id": "a", "content": "document a"}],
        "queries": [{"id": "q", "text": "query", "relevant": {"a": 0}}],
    }
    path = tmp_path / "no-relevance.json"
    path.write_text(json.dumps(dataset), encoding="utf-8")
    with pytest.raises(ValueError, match="positive relevance grade"):
        load_dataset(path)
