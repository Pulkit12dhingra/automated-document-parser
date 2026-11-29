"""Small deterministic embedding baseline for tests and offline examples."""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from typing import Any


class HashingEmbedder:
    """Dependency-free signed feature hashing; useful baseline, not semantic AI.

    Use a trained embedding backend for semantic retrieval in production.
    """

    def __init__(self, dimensions: int = 384) -> None:
        if dimensions < 8:
            raise ValueError("dimensions must be at least 8")
        self.dimensions = dimensions

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        tokens = re.findall(r"[\w]+", text.casefold())
        for token in tokens:
            digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector))
        return [value / norm for value in vector] if norm else vector

    def embed_documents(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> Sequence[float]:
        return self._embed(text)


class OpenAICompatibleEmbedder:
    """Embedding adapter for OpenAI and OpenAI-compatible embedding APIs.

    The official ``openai`` SDK is loaded lazily and is only required when a
    client is not injected. Compatible local servers such as Ollama can be
    configured through ``base_url`` without changing the retrieval interface.
    """

    def __init__(
        self,
        model: str = "text-embedding-3-small",
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        dimensions: int | None = None,
        batch_size: int = 128,
        timeout: float = 30.0,
        max_retries: int = 2,
        client: Any | None = None,
    ) -> None:
        if not model.strip():
            raise ValueError("model must not be empty")
        if dimensions is not None and dimensions < 1:
            raise ValueError("dimensions must be positive")
        if batch_size < 1:
            raise ValueError("batch_size must be at least 1")
        if timeout <= 0 or not math.isfinite(timeout):
            raise ValueError("timeout must be a finite positive number")
        if max_retries < 0:
            raise ValueError("max_retries must not be negative")
        if client is None:
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise ImportError(
                    "OpenAICompatibleEmbedder requires the optional 'openai' "
                    "dependency. Install it with `pip install "
                    "automated-document-parser[openai]`."
                ) from exc
            client = OpenAI(
                api_key=api_key,
                base_url=base_url,
                timeout=timeout,
                max_retries=max_retries,
            )
        self.model = model
        self.dimensions = dimensions
        self.batch_size = batch_size
        self.client = client

    @staticmethod
    def _validate_texts(texts: Sequence[str]) -> None:
        if any(not isinstance(text, str) or not text.strip() for text in texts):
            raise ValueError("Embedding inputs must be non-empty strings")

    def _embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        request = {"model": self.model, "input": list(texts)}
        if self.dimensions is not None:
            request["dimensions"] = self.dimensions
        response = self.client.embeddings.create(**request)
        data = response.data
        if len(data) != len(texts):
            raise ValueError(
                "Embedding provider returned an unexpected number of vectors"
            )

        ordered: list[list[float] | None] = [None] * len(texts)
        for item in data:
            index = item.index
            if not isinstance(index, int) or not 0 <= index < len(texts):
                raise ValueError("Embedding provider returned an invalid vector index")
            if ordered[index] is not None:
                raise ValueError("Embedding provider returned a duplicate vector index")
            try:
                vector = [float(value) for value in item.embedding]
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError(
                    "Embedding provider returned non-numeric values"
                ) from exc
            if not vector or any(not math.isfinite(value) for value in vector):
                raise ValueError(
                    "Embedding provider returned an empty or non-finite vector"
                )
            if self.dimensions is not None and len(vector) != self.dimensions:
                raise ValueError(
                    "Embedding provider returned an unexpected vector dimension"
                )
            ordered[index] = vector

        if any(vector is None for vector in ordered):
            raise ValueError("Embedding provider omitted one or more vector indices")
        vectors = [vector for vector in ordered if vector is not None]
        expected_dimensions = len(vectors[0])
        if any(len(vector) != expected_dimensions for vector in vectors):
            raise ValueError(
                "Embedding provider returned inconsistent vector dimensions"
            )
        return vectors

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed documents in bounded batches, preserving input order."""
        self._validate_texts(texts)
        vectors: list[list[float]] = []
        expected_dimensions = self.dimensions
        for start in range(0, len(texts), self.batch_size):
            batch = self._embed_batch(texts[start : start + self.batch_size])
            batch_dimensions = len(batch[0])
            if expected_dimensions is None:
                expected_dimensions = batch_dimensions
            elif batch_dimensions != expected_dimensions:
                raise ValueError(
                    "Embedding provider changed vector dimensions between batches"
                )
            vectors.extend(batch)
        return vectors

    def embed_query(self, text: str) -> list[float]:
        """Embed one query using the same model and output dimensions."""
        self._validate_texts([text])
        return self._embed_batch([text])[0]
