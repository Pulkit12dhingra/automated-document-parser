"""Examples for chunking, BM25, hybrid search, vector stores and evaluation.

Run: python examples/retrieval_and_evaluation.py
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from automated_document_parser import (
    DocumentProcessor,
    HashingEmbedder,
    SQLiteVectorStore,
    evaluate_retrieval,
    mean_reciprocal_rank,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="adp-retrieval-") as directory:
        root = Path(directory)
        sources = {
            "invoice.txt": "Invoice INV-42. Total INR 14160. Payment due in 30 days.",
            "policy.txt": "Refund policy. Customers can request a refund within 30 days.",
            "guide.txt": "Document indexing guide. Split source documents into chunks before retrieval.",
        }
        paths = []
        processor = DocumentProcessor()
        chunks = []
        for filename, content in sources.items():
            path = root / filename
            path.write_text(content, encoding="utf-8")
            paths.append(path)
            chunks.extend(processor.chunk(processor.process(path), max_chars=80))

        # HashingEmbedder is deterministic and offline, but not semantic.
        embedder = HashingEmbedder(dimensions=128)
        database = root / "vectors.sqlite3"
        with SQLiteVectorStore(database) as store:
            from automated_document_parser import HybridRetriever

            retriever = HybridRetriever(chunks, embedder=embedder, vector_store=store)
            hits = retriever.search("invoice total amount", k=3)
            for hit in hits:
                print(
                    "Hybrid hit:",
                    Path(hit.chunk.source).name,
                    round(hit.score, 4),
                    hit.chunk.content,
                )

            # A pure lexical index is useful when no embedding service is configured.
            from automated_document_parser import BM25Index

            lexical = BM25Index(chunks)
            print(
                "BM25:",
                [
                    (Path(chunk.source).name, round(score, 4))
                    for chunk, score in lexical.search("refund policy", k=2)
                ],
            )

            retrieved = [Path(hit.chunk.source).name for hit in hits]
            relevant = {"invoice.txt"}
            print(
                "Aggregate metrics:",
                json.dumps(evaluate_retrieval(retrieved, relevant, k=3), indent=2),
            )
            print("Precision@3:", precision_at_k(retrieved, relevant, k=3))
            print("Recall@3:", recall_at_k(retrieved, relevant, k=3))
            print("MRR:", mean_reciprocal_rank(retrieved, relevant))
            print("nDCG@3:", ndcg_at_k(retrieved, {"invoice.txt": 2.0}, k=3))

        # OpenAI-compatible embeddings can target a hosted API or local server.
        # Configure explicitly; this optional path is not called by this script.
        print(
            "Optional semantic backend: OpenAICompatibleEmbedder(base_url=..., api_key=..., model=...)"
        )


if __name__ == "__main__":
    main()
