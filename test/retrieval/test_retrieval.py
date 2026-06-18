"""Tests for lightweight hybrid retrieval primitives."""

import pytest

from automated_document_parser import (
    DocumentChunk,
    DocumentElement,
    DocumentProcessor,
    HashingEmbedder,
    HybridRetriever,
    InMemoryVectorStore,
    ParsedDocument,
    chunk_document_by_tokens,
    cosine_similarity,
    evaluate_retrieval,
)


class WordTokenizer:
    def count_tokens(self, text: str) -> int:
        return len(text.split())


class ReverseReranker:
    def score(self, query, documents):
        return [float(index) for index, _ in enumerate(documents)]


def chunks():
    return (
        DocumentChunk(
            "Invoice INV-100 total amount 500 USD",
            0,
            "invoice.pdf",
            0,
            36,
            (0,),
            (0,),
            ("paragraph",),
        ),
        DocumentChunk(
            "Contract renewal terms and agreement",
            1,
            "contract.pdf",
            0,
            38,
            (2,),
            (1,),
            ("paragraph",),
        ),
        DocumentChunk(
            "Payment receipt for invoice INV-100",
            2,
            "receipt.pdf",
            0,
            35,
            (0,),
            (0,),
            ("paragraph",),
        ),
    )


def test_token_chunking_respects_budget_and_offsets():
    document = ParsedDocument("source.txt", "one two three four five six seven")
    result = chunk_document_by_tokens(
        document, tokenizer=WordTokenizer(), max_tokens=3, overlap_tokens=1
    )
    assert result
    assert all(len(chunk.content.split()) <= 3 for chunk in result)
    assert all(
        document.content[chunk.start_offset : chunk.end_offset] == chunk.content
        for chunk in result
    )
    assert result[0].content.rstrip().endswith("three")
    assert result[1].content.startswith("three")
    assert result[0].end_offset == result[1].start_offset + len("three ")


def test_token_chunking_validates_configuration_and_single_oversize():
    document = ParsedDocument("x", "long")
    with pytest.raises(ValueError):
        chunk_document_by_tokens(
            document, tokenizer=WordTokenizer(), max_tokens=2, overlap_tokens=2
        )
    with pytest.raises(ValueError):
        chunk_document_by_tokens(document, tokenizer=WordTokenizer(), max_tokens=0)


def test_token_chunking_empty_document():
    assert (
        chunk_document_by_tokens(ParsedDocument("x", ""), tokenizer=WordTokenizer())
        == ()
    )


def test_bm25_hybrid_retrieval_returns_provenance():
    retriever = HybridRetriever(chunks(), embedder=HashingEmbedder())
    results = retriever.search("invoice INV-100", k=2)
    assert len(results) == 2
    assert results[0].rank == 1
    assert results[0].lexical_score is not None
    assert results[0].vector_score is not None
    assert results[0].chunk.source in {"invoice.pdf", "receipt.pdf"}
    assert results[0].chunk.page_numbers == (0,)


def test_lexical_only_retrieval_and_empty_index():
    assert HybridRetriever([]).search("anything") == ()
    result = HybridRetriever(chunks()).search("renewal terms", k=1)
    assert result[0].chunk.source == "contract.pdf"
    assert result[0].vector_score is None


def test_candidate_k_validation_and_empty_query():
    retriever = HybridRetriever(chunks())
    with pytest.raises(ValueError):
        retriever.search("invoice", k=2, candidate_k=1)
    with pytest.raises(ValueError):
        retriever.search("  ")


def test_reranker_orders_candidates_and_checks_shape():
    result = HybridRetriever(chunks(), reranker=ReverseReranker()).search(
        "invoice", k=3
    )
    assert result[0].reranker_score == 1.0

    class BadReranker:
        def score(self, query, documents):
            return []

    with pytest.raises(ValueError):
        HybridRetriever(chunks(), reranker=BadReranker()).search("invoice")


def test_vector_store_validates_dimensions_and_similarity():
    store = InMemoryVectorStore()
    store.add(chunks()[:2], [[1.0, 0.0], [0.0, 1.0]])
    assert store.search([1.0, 0.0], 1)[0][0].chunk_index == 0
    assert cosine_similarity([1, 0], [0, 1]) == 0.0
    with pytest.raises(ValueError):
        store.search([1.0], 1)
    with pytest.raises(ValueError):
        store.add(chunks()[:1], [[1.0], [0.0]])


def test_processor_facade_for_token_chunking_and_retriever():
    processor = DocumentProcessor()
    document = ParsedDocument(
        "x", "one two three four", elements=(DocumentElement("one two three four"),)
    )
    token_chunks = processor.chunk_by_tokens(
        document, tokenizer=WordTokenizer(), max_tokens=2, overlap_tokens=0
    )
    retriever = processor.create_retriever(token_chunks)
    assert processor.search(retriever, "three", k=1)[0].chunk.content == "three four"


def test_retrieval_metrics():
    metrics = evaluate_retrieval(
        ["a", "b", "c"], {"b", "c"}, k=2, graded_relevance={"a": 0, "b": 2, "c": 1}
    )
    assert metrics["precision_at_k"] == 0.5
    assert metrics["recall_at_k"] == 0.5
    assert metrics["mrr"] == 0.5
    assert 0 < metrics["ndcg_at_k"] <= 1


def test_token_chunking_preserves_element_provenance():
    document = ParsedDocument(
        "report.pdf",
        "first section\n\nsecond section",
        elements=(
            DocumentElement("first section", element_type="heading", page_number=1),
            DocumentElement("second section", element_type="paragraph", page_number=2),
        ),
    )
    result = chunk_document_by_tokens(
        document, tokenizer=WordTokenizer(), max_tokens=2, overlap_tokens=0
    )
    assert result[0].page_numbers == (1,)
    assert result[0].element_types == ("heading",)
    assert result[-1].page_numbers == (2,)
    assert result[-1].element_indices == (1,)


def test_token_chunking_whitespace_only_document():
    assert (
        chunk_document_by_tokens(
            ParsedDocument("x", "  \n\t"), tokenizer=WordTokenizer()
        )
        == ()
    )


def test_reranker_rejects_non_finite_scores():
    class NonFiniteReranker:
        def score(self, query, documents):
            return [float("nan") for _ in documents]

    with pytest.raises(ValueError, match="finite"):
        HybridRetriever(chunks(), reranker=NonFiniteReranker()).search("invoice")
