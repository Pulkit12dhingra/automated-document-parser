"""Retrieval primitives and pluggable search integrations."""

from .chunking import chunk_document_by_tokens
from .embeddings import HashingEmbedder, OpenAICompatibleEmbedder
from .evaluation import (
    evaluate_retrieval,
    mean_reciprocal_rank,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)
from .hybrid import HybridRetriever
from .lexical import BM25Index
from .models import EmbeddingBackend, Reranker, RetrievalResult, Tokenizer, VectorStore
from .sqlite_store import SQLiteVectorStore
from .stores import InMemoryVectorStore, cosine_similarity

__all__ = [
    "BM25Index",
    "EmbeddingBackend",
    "HashingEmbedder",
    "HybridRetriever",
    "InMemoryVectorStore",
    "OpenAICompatibleEmbedder",
    "Reranker",
    "RetrievalResult",
    "SQLiteVectorStore",
    "Tokenizer",
    "VectorStore",
    "chunk_document_by_tokens",
    "cosine_similarity",
    "evaluate_retrieval",
    "mean_reciprocal_rank",
    "ndcg_at_k",
    "precision_at_k",
    "recall_at_k",
]
