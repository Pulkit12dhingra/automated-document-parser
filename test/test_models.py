"""Tests for normalised document and element models."""

from langchain_core.documents import Document

from automated_document_parser import DocumentElement, ParsedDocument


def test_from_documents_preserves_layout_fields(tmp_path):
    source = tmp_path / "report.pdf"
    documents = [
        Document(
            page_content="Section heading",
            metadata={
                "source": str(source),
                "page": 2,
                "element_type": "heading",
                "bbox": [10, 20, 200, 40],
                "reading_order": 3,
                "confidence": 0.98,
            },
        )
    ]

    parsed = ParsedDocument.from_documents(documents, source)
    element = parsed.elements[0]

    assert element == DocumentElement(
        text="Section heading",
        element_type="heading",
        page_number=2,
        bbox=(10.0, 20.0, 200.0, 40.0),
        reading_order=3,
        confidence=0.98,
        metadata=documents[0].metadata,
    )
    assert parsed.to_langchain_documents()[0].metadata["bbox"] == [10, 20, 200, 40]
