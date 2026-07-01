"""Contract and persistence tests for the SQLite vector-store adapter."""

import math

import pytest

from automated_document_parser import (
    DocumentChunk,
    DocumentProcessor,
    ParsedDocument,
    SQLiteVectorStore,
)


class DeterministicEmbedder:
    """Small local embedding provider used to exercise the provider contract."""

    def __init__(self):
        self.document_calls = 0
        self.query_calls = 0

    @staticmethod
    def _vector(text):
        terms = set(text.casefold().split())
        return [
            float("invoice" in terms),
            float("contract" in terms),
            float("payment" in terms),
            float("renewal" in terms),
        ]

    def embed_documents(self, texts):
        self.document_calls += 1
        return [self._vector(text) for text in texts]

    def embed_query(self, text):
        self.query_calls += 1
        return self._vector(text)


def sample_chunks():
    return (
        DocumentChunk(
            content="invoice payment due",
            chunk_index=0,
            source="finance.txt",
            start_offset=0,
            end_offset=20,
            page_numbers=(1,),
            element_indices=(0,),
            element_types=("paragraph",),
            metadata={"department": "finance"},
        ),
        DocumentChunk(
            content="contract renewal date",
            chunk_index=1,
            source="legal.txt",
            start_offset=0,
            end_offset=22,
            page_numbers=(2,),
            element_indices=(1,),
            element_types=("heading",),
            metadata={"department": "legal"},
        ),
    )


def test_sqlite_round_trip_and_reopen(tmp_path):
    path = tmp_path / "vectors.sqlite3"
    chunks = sample_chunks()
    embedder = DeterministicEmbedder()

    with SQLiteVectorStore(path) as store:
        store.add(chunks, embedder.embed_documents([chunk.content for chunk in chunks]))
        assert len(store) == 2
        result = store.search(embedder.embed_query("invoice"), k=1)
        assert result[0][0].content == chunks[0].content
        assert result[0][0].metadata == {"department": "finance"}
        assert result[0][0].page_numbers == (1,)

    with SQLiteVectorStore(path) as reopened:
        assert len(reopened) == 2
        restored = reopened.search([1.0, 0.0, 0.0, 0.0], k=2)
        assert [chunk.source for chunk, _ in restored] == ["finance.txt", "legal.txt"]


def test_sqlite_store_upserts_same_chunk_without_duplicates(tmp_path):
    chunk = sample_chunks()[0]
    with SQLiteVectorStore(tmp_path / "upsert.sqlite3") as store:
        store.add([chunk], [[1.0, 0.0]])
        store.add([chunk], [[0.0, 1.0]])
        assert len(store) == 1
        assert store.search([0.0, 1.0], 1)[0][1] == pytest.approx(1.0)


def test_sqlite_store_validates_dimensions_and_vectors(tmp_path):
    with SQLiteVectorStore(tmp_path / "validation.sqlite3") as store:
        store.add(sample_chunks()[:1], [[1.0, 0.0]])
        with pytest.raises(ValueError, match="dimensions"):
            store.add(sample_chunks()[1:], [[1.0, 0.0, 0.0]])
        with pytest.raises(ValueError, match="dimension"):
            store.search([1.0], 1)
        with pytest.raises(ValueError, match="finite"):
            store.add([sample_chunks()[1]], [[math.nan, 0.0]])
        with pytest.raises(ValueError, match="at least 1"):
            store.search([1.0, 0.0], 0)
        assert len(store) == 1


def test_sqlite_store_rolls_back_unserializable_metadata(tmp_path):
    chunk = DocumentChunk(
        "sensitive payload", 0, "private.txt", 0, 17, metadata={"bad": object()}
    )
    with SQLiteVectorStore(tmp_path / "rollback.sqlite3") as store:
        with pytest.raises(TypeError):
            store.add([chunk], [[1.0, 0.0]])
        assert len(store) == 0


def test_sqlite_store_closed_state_and_context_manager(tmp_path):
    store = SQLiteVectorStore(tmp_path / "closed.sqlite3")
    store.close()
    store.close()
    with pytest.raises(RuntimeError, match="closed"):
        len(store)
    with pytest.raises(RuntimeError, match="closed"):
        store.add([], [])


def test_hybrid_retriever_uses_persisted_vectors_without_reembedding(tmp_path):
    document = ParsedDocument(
        "finance.txt",
        "invoice payment due today\n\ncontract renewal next month",
    )
    processor = DocumentProcessor()
    chunks = processor.chunk(document, max_chars=28, overlap=0)
    embedder = DeterministicEmbedder()
    database = tmp_path / "hybrid.sqlite3"

    with SQLiteVectorStore(database) as store:
        processor.create_retriever(chunks, embedder=embedder, vector_store=store)
        assert embedder.document_calls == 1

    with SQLiteVectorStore(database) as reopened:
        retriever = processor.create_retriever(
            chunks,
            embedder=embedder,
            vector_store=reopened,
            index_embeddings=False,
        )
        results = processor.search(retriever, "invoice payment", k=5)
        assert results
        assert results[0].chunk.content.startswith("invoice payment")
        assert all(result.vector_score is not None for result in results)
        assert len({(r.chunk.source, r.chunk.chunk_index) for r in results}) == len(
            results
        )
        assert embedder.document_calls == 1
        assert embedder.query_calls == 1


def test_processor_end_to_end_text_ingestion_to_persistent_retrieval(tmp_path):
    source = tmp_path / "invoice.txt"
    source.write_text(
        "Invoice INV-2026-100\nTotal payment due: 500 USD\nPayment terms: net 30 days",
        encoding="utf-8",
    )
    processor = DocumentProcessor()
    document = processor.process(source)
    chunks = processor.chunk(document, max_chars=40, overlap=0)
    embedder = DeterministicEmbedder()

    with SQLiteVectorStore(tmp_path / "e2e.sqlite3") as store:
        retriever = processor.create_retriever(
            chunks, embedder=embedder, vector_store=store
        )
        results = processor.search(retriever, "invoice payment", k=3)

    assert document.source.endswith("invoice.txt")
    assert results
    assert results[0].chunk.source == str(source)
    assert results[0].chunk.start_offset >= 0
    assert results[0].chunk.end_offset <= len(document.content)


def test_embedding_provider_contract_rejects_malformed_batches():
    chunks = sample_chunks()

    class WrongCount:
        def embed_documents(self, texts):
            return [[1.0, 0.0]]

        def embed_query(self, text):
            return [1.0, 0.0]

    class InconsistentDimensions:
        def embed_documents(self, texts):
            return [[1.0, 0.0], [1.0, 0.0, 0.0]]

        def embed_query(self, text):
            return [1.0, 0.0]

    class NonFinite:
        def embed_documents(self, texts):
            return [[float("nan"), 0.0] for _ in texts]

        def embed_query(self, text):
            return [1.0, 0.0]

    from automated_document_parser import HybridRetriever

    with pytest.raises(ValueError, match="unexpected number"):
        HybridRetriever(chunks, embedder=WrongCount())
    with pytest.raises(ValueError, match="consistent dimensions"):
        HybridRetriever(chunks, embedder=InconsistentDimensions())
    with pytest.raises(ValueError, match="finite"):
        HybridRetriever(chunks, embedder=NonFinite())


def test_embedding_provider_contract_rejects_invalid_query_vector():
    class InvalidQuery:
        def embed_documents(self, texts):
            return [[1.0, 0.0] for _ in texts]

        def embed_query(self, text):
            return [float("inf"), 0.0]

    from automated_document_parser import HybridRetriever

    retriever = HybridRetriever(sample_chunks(), embedder=InvalidQuery())
    with pytest.raises(ValueError, match="finite"):
        retriever.search("invoice")


def test_sqlite_replace_source_is_atomic_on_dimension_conflict(tmp_path):
    first, second = sample_chunks()
    with SQLiteVectorStore(tmp_path / "replace-dimension.sqlite3") as store:
        store.add([first, second], [[1.0, 0.0], [0.0, 1.0]])
        with pytest.raises(ValueError, match="other sources"):
            store.replace_source([first], [[1.0, 0.0, 0.0]], source=first.source)
        assert len(store) == 2
        assert store.list_chunks(source=first.source)[0].content == first.content
        assert store.list_chunks(source=second.source)[0].content == second.content
