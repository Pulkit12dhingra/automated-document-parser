"""Implement the public Tokenizer and Reranker protocols without new dependencies."""

from __future__ import annotations

import tempfile
from collections.abc import Sequence
from pathlib import Path

from automated_document_parser import DocumentProcessor, HashingEmbedder


class WordTokenizer:
    def count_tokens(self, text: str) -> int:
        return len(text.split())


class KeywordReranker:
    """Illustrative deterministic reranker; replace with a trained model in production."""

    def score(self, query: str, documents: Sequence[str]) -> Sequence[float]:
        terms = set(query.casefold().split())
        return [
            sum(term in document.casefold().split() for term in terms)
            for document in documents
        ]


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="adp-adapters-") as directory:
        source = Path(directory) / "adapter-guide.txt"
        source.write_text(
            "Hybrid retrieval combines keyword search with vector similarity.\n"
            "A reranker scores candidate passages against the user query.\n"
            "A tokenizer enforces model-specific chunk budgets.\n",
            encoding="utf-8",
        )
        processor = DocumentProcessor()
        document = processor.process(source)
        chunks = processor.chunk_by_tokens(
            document, tokenizer=WordTokenizer(), max_tokens=12, overlap_tokens=2
        )
        retriever = processor.create_retriever(
            chunks, embedder=HashingEmbedder(dimensions=64), reranker=KeywordReranker()
        )
        for result in processor.search(retriever, "reranker candidate passages", k=3):
            print(
                result.rank,
                round(result.score, 4),
                result.reranker_score,
                result.chunk.content,
            )


if __name__ == "__main__":
    main()
