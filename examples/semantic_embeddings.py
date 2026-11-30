"""Optional semantic embeddings via an OpenAI-compatible endpoint.

Configure ADP_EMBEDDING_BASE_URL, ADP_EMBEDDING_MODEL and optionally
ADP_EMBEDDING_API_KEY. Works with hosted endpoints and compatible local servers.
Requires the [openai] extra. No endpoint is contacted unless configured.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from automated_document_parser import (
    DocumentIngestionPipeline,
    OpenAICompatibleEmbedder,
    SQLiteVectorStore,
)


def main() -> int:
    base_url = os.getenv("ADP_EMBEDDING_BASE_URL")
    if not base_url:
        print("Skipped: set ADP_EMBEDDING_BASE_URL to enable semantic embeddings.")
        print("For a local OpenAI-compatible server, use its local API base URL.")
        return 0

    embedder = OpenAICompatibleEmbedder(
        model=os.getenv("ADP_EMBEDDING_MODEL", "text-embedding-3-small"),
        base_url=base_url,
        api_key=os.getenv("ADP_EMBEDDING_API_KEY") or "local-development",
    )
    with tempfile.TemporaryDirectory(prefix="adp-semantic-") as directory:
        root = Path(directory)
        first = root / "finance.txt"
        second = root / "operations.txt"
        first.write_text(
            "Finance teams reconcile invoices, tax and supplier payments.",
            encoding="utf-8",
        )
        second.write_text(
            "Operations teams monitor delivery quality and processing throughput.",
            encoding="utf-8",
        )
        with SQLiteVectorStore(root / "semantic-index.sqlite3") as store:
            pipeline = DocumentIngestionPipeline(embedder=embedder, vector_store=store)
            batch = pipeline.ingest_many((first, second))
            print("Indexed:", batch.succeeded, "failed:", batch.failed)
            for result in pipeline.search("supplier invoice reconciliation", k=3):
                print(
                    result.rank,
                    round(result.score, 4),
                    Path(result.chunk.source).name,
                    result.chunk.content,
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
