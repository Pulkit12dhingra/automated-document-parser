"""End-to-end document ingestion pipeline contract tests."""

from __future__ import annotations

import pytest

from automated_document_parser import (
    BatchIngestionResult,
    DocumentIngestionPipeline,
    IngestionConfig,
    SQLiteVectorStore,
)


class DeterministicEmbedder:
    """Tiny deterministic embedding backend for offline pipeline tests."""

    @staticmethod
    def _vector(text: str) -> list[float]:
        lowered = text.casefold()
        return [
            float("invoice" in lowered),
            float("payment" in lowered),
            float("contract" in lowered),
            float("renewal" in lowered),
        ]

    def embed_documents(self, texts):
        return [self._vector(text) for text in texts]

    def embed_query(self, text):
        return self._vector(text)


def test_pipeline_ingests_classifies_chunks_and_reports_timings(tmp_path):
    source = tmp_path / "invoice.txt"
    source.write_text(
        "TAX INVOICE\nInvoice Number: INV-100\nTotal payment due: 500 USD",
        encoding="utf-8",
    )
    pipeline = DocumentIngestionPipeline(
        config=IngestionConfig(max_chars=32, overlap=4),
        embedder=DeterministicEmbedder(),
    )

    result = pipeline.ingest(source)

    assert result.source == str(source.resolve())
    assert result.content_sha256
    assert len(result.ingestion_id) == 64
    assert result.classification is not None
    assert result.classification.label == "invoice"
    assert result.entities
    assert result.chunks
    assert result.embedded_chunks == len(result.chunks)
    assert result.stored_chunks == len(result.chunks)
    assert {
        "parse",
        "normalize",
        "classify",
        "extract_entities",
        "chunk",
        "embed_and_store",
        "total",
    }.issubset(result.stage_durations_ms)
    assert all(value >= 0 for value in result.stage_durations_ms.values())
    assert pipeline.search("invoice payment")


def test_pipeline_redacts_before_intelligence_and_embedding(tmp_path):
    source = tmp_path / "contact.txt"
    source.write_text(
        "Vendor invoice\nContact email: finance@example.com\nPayment due next week",
        encoding="utf-8",
    )
    pipeline = DocumentIngestionPipeline(
        config=IngestionConfig(redact_pii=True),
        embedder=DeterministicEmbedder(),
    )

    result = pipeline.ingest(source)

    assert result.redaction is not None
    assert result.redaction.redaction_count == 1
    assert "finance@example.com" not in result.document.content
    assert "finance@example.com" not in " ".join(
        chunk.content for chunk in result.chunks
    )
    assert result.redaction.redactions[0]["category"] == "email"
    assert "value" not in result.redaction.redactions[0]


def test_pipeline_supports_schema_extraction(tmp_path):
    source = tmp_path / "invoice-schema.txt"
    source.write_text("Invoice Number: INV-42\nTotal: 129.50", encoding="utf-8")
    result = DocumentIngestionPipeline().ingest(
        source,
        schema={
            "title": "Invoice",
            "properties": {
                "invoice_number": {"type": "string"},
                "total": {"type": "number"},
            },
        },
    )

    assert result.extraction is not None
    assert result.extraction.values["invoice_number"] == "INV-42"
    assert result.extraction.values["total"] == 129.5
    assert result.embedded_chunks == 0
    assert result.stored_chunks == 0


def test_pipeline_batch_ingestion_collects_failures_and_continues(tmp_path):
    valid = tmp_path / "valid.txt"
    valid.write_text("A valid document about payments.", encoding="utf-8")
    missing = tmp_path / "missing.txt"
    pipeline = DocumentIngestionPipeline()

    result = pipeline.ingest_many([valid, missing])

    assert isinstance(result, BatchIngestionResult)
    assert result.succeeded == 1
    assert result.failed == 1
    assert result.results[0].source == str(valid.resolve())
    assert result.failures[0].error_type == "FileNotFoundError"


def test_pipeline_batch_strict_mode_propagates_first_error(tmp_path):
    valid = tmp_path / "valid.txt"
    valid.write_text("A valid document.", encoding="utf-8")
    missing = tmp_path / "missing.txt"

    with pytest.raises(FileNotFoundError):
        DocumentIngestionPipeline().ingest_many([valid, missing], strict=True)


def test_pipeline_persistent_search_survives_restart_and_replaces_source(tmp_path):
    source = tmp_path / "policy.txt"
    source.write_text("Invoice payment terms are net thirty days.", encoding="utf-8")
    database = tmp_path / "pipeline.sqlite3"
    embedder = DeterministicEmbedder()

    with SQLiteVectorStore(database) as store:
        pipeline = DocumentIngestionPipeline(embedder=embedder, vector_store=store)
        first = pipeline.ingest(source)
        assert len(store) == len(first.chunks)

        source.write_text("Contract renewal terms are annual.", encoding="utf-8")
        second = pipeline.ingest(source)
        assert len(store) == len(second.chunks)
        assert all("Contract" in chunk.content for chunk in store.list_chunks())

    with SQLiteVectorStore(database) as reopened:
        restored = DocumentIngestionPipeline(embedder=embedder, vector_store=reopened)
        hits = restored.search("contract renewal", k=3)
        assert hits
        assert hits[0].chunk.source == str(source.resolve())
        assert "Contract" in hits[0].chunk.content


def test_pipeline_uses_lexical_search_without_embedding_provider(tmp_path):
    source = tmp_path / "manual.txt"
    source.write_text("The service contract renews every year.", encoding="utf-8")
    pipeline = DocumentIngestionPipeline()
    pipeline.ingest(source)

    results = pipeline.search("service contract")

    assert results
    assert "service contract" in results[0].chunk.content


def test_pipeline_rejects_store_without_embedder(tmp_path):
    with (
        SQLiteVectorStore(tmp_path / "vectors.sqlite3") as store,
        pytest.raises(ValueError, match="embedder is required"),
    ):
        DocumentIngestionPipeline(vector_store=store)


def test_ingestion_config_validates_chunk_and_privacy_options():
    with pytest.raises(ValueError, match="overlap"):
        IngestionConfig(max_chars=10, overlap=10)
    with pytest.raises(ValueError, match="requires redact_pii"):
        IngestionConfig(pii_categories=("email",))


def test_pipeline_rejects_unknown_pii_categories_at_ingestion_time(tmp_path):
    source = tmp_path / "contact.txt"
    source.write_text("Contact: finance@example.com", encoding="utf-8")
    pipeline = DocumentIngestionPipeline(
        config=IngestionConfig(redact_pii=True, pii_categories=("passport",))
    )

    with pytest.raises(ValueError, match="unsupported PII categories"):
        pipeline.ingest(source)


def test_lexical_pipeline_reingestion_removes_stale_chunks(tmp_path):
    source = tmp_path / "changing.txt"
    source.write_text("Archived retention policy for old records.", encoding="utf-8")
    pipeline = DocumentIngestionPipeline()
    pipeline.ingest(source)
    assert pipeline.search("archived retention")

    source.write_text("Current renewal policy for active contracts.", encoding="utf-8")
    pipeline.ingest(source)

    assert pipeline.search("renewal policy")
    assert pipeline.search("archived retention") == ()


def test_embedding_validation_happens_before_index_replacement(tmp_path):
    source = tmp_path / "atomic.txt"
    source.write_text("Original invoice payment record.", encoding="utf-8")

    class InvalidEmbedder(DeterministicEmbedder):
        def embed_documents(self, texts):
            return [[float("nan"), 0.0, 0.0, 0.0] for _ in texts]

    database = tmp_path / "atomic.sqlite3"
    with SQLiteVectorStore(database) as store:
        pipeline = DocumentIngestionPipeline(
            config=IngestionConfig(max_chars=12, overlap=0),
            embedder=DeterministicEmbedder(),
            vector_store=store,
        )
        previous = pipeline.ingest(source)
        previous_chunks = store.list_chunks(source=str(source.resolve()))
        source.write_text(
            "Updated contract renewal record with enough content.", encoding="utf-8"
        )
        pipeline.embedder = InvalidEmbedder()
        with pytest.raises(ValueError, match="finite"):
            pipeline.ingest(source)
        assert store.list_chunks(source=str(source.resolve())) == previous_chunks
        assert len(previous.chunks) == len(previous_chunks)


def test_empty_reingestion_removes_persisted_source_chunks(tmp_path):
    source = tmp_path / "emptied.txt"
    source.write_text(
        "A document that initially has searchable content.", encoding="utf-8"
    )
    database = tmp_path / "empty-replacement.sqlite3"
    with SQLiteVectorStore(database) as store:
        pipeline = DocumentIngestionPipeline(
            embedder=DeterministicEmbedder(), vector_store=store
        )
        initial = pipeline.ingest(source)
        assert initial.stored_chunks > 0
        source.write_text("", encoding="utf-8")
        updated = pipeline.ingest(source)
        assert updated.chunks == ()
        assert len(store) == 0
        with pytest.raises(ValueError, match="at least one"):
            pipeline.search("initially searchable")


def test_pipeline_reuses_retriever_until_the_corpus_changes(tmp_path):
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"
    first.write_text("Invoice processing and payment workflow.", encoding="utf-8")
    second.write_text("Contract renewal workflow.", encoding="utf-8")
    pipeline = DocumentIngestionPipeline()
    pipeline.ingest(first)
    initial_retriever = pipeline.create_retriever()
    assert pipeline.create_retriever() is initial_retriever

    pipeline.ingest(second)

    assert pipeline.create_retriever() is not initial_retriever
    assert pipeline.search("contract renewal")


def test_ingestion_emits_stage_timing_summary(tmp_path, caplog):
    import logging

    from automated_document_parser import DocumentIngestionPipeline

    source = tmp_path / "observable.txt"
    source.write_text("An observable ingestion document.", encoding="utf-8")
    with caplog.at_level(logging.INFO, logger="automated_document_parser.ingestion"):
        result = DocumentIngestionPipeline().ingest(source)
    completed = [
        record
        for record in caplog.records
        if getattr(record, "event", None) == "ingestion_completed"
    ]
    assert len(completed) == 1
    assert completed[0].source_name == source.name
    assert completed[0].ingestion_id == result.ingestion_id
    assert completed[0].chunk_count == len(result.chunks)
    assert completed[0].duration_ms == result.stage_durations_ms["total"]
