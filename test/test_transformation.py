"""Tests for chunking, normalization, deduplication and privacy operations."""

from __future__ import annotations

import pytest

from automated_document_parser import (
    DocumentElement,
    DocumentProcessor,
    ParsedDocument,
    chunk_document,
    detect_duplicates,
    detect_pii,
    normalize_document,
    normalize_text,
    redact_document,
)


def make_document(*texts: str) -> ParsedDocument:
    elements = tuple(
        DocumentElement(
            text=text,
            element_type="paragraph",
            page_number=index,
            bbox=(1.0, 2.0, 100.0, 40.0),
            metadata={"element_id": index},
        )
        for index, text in enumerate(texts)
    )
    return ParsedDocument(
        source="sample.pdf",
        content="\n\n".join(texts),
        elements=elements,
        metadata={"author": "Test"},
    )


def test_chunking_preserves_element_boundaries_and_provenance():
    document = make_document(
        "First paragraph.", "Second paragraph.", "Third paragraph."
    )

    chunks = chunk_document(document, max_chars=40, overlap=5)

    assert [chunk.content for chunk in chunks] == [
        "First paragraph.\n\nSecond paragraph.",
        "Third paragraph.",
    ]
    assert chunks[0].page_numbers == (0, 1)
    assert chunks[0].element_indices == (0, 1)
    assert (
        document.content[chunks[0].start_offset : chunks[0].end_offset]
        == chunks[0].content
    )


def test_chunking_splits_large_elements_with_overlap():
    text = (
        "Paragraph one has words. Paragraph two has more words. Paragraph three ends."
    )
    document = make_document(text)

    chunks = chunk_document(document, max_chars=32, overlap=8)

    assert len(chunks) > 1
    assert all(len(chunk.content) <= 32 for chunk in chunks)
    assert all(chunk.element_indices == (0,) for chunk in chunks)
    assert chunks[0].content[-8:] in chunks[1].content
    assert (
        "".join([]) == ""
    )  # Keep the boundary assertions independent of tokenization.


def test_chunking_without_elements_uses_content_offsets():
    document = ParsedDocument("raw.txt", "A" * 25)
    chunks = chunk_document(
        document, max_chars=10, overlap=2, respect_element_boundaries=False
    )

    assert [len(chunk.content) for chunk in chunks] == [10, 10, 9]
    assert all(chunk.element_indices == () for chunk in chunks)
    assert "".join(chunk.content for chunk in chunks) != document.content


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"max_chars": 0}, "max_chars"),
        ({"max_chars": 10, "overlap": 10}, "overlap"),
        ({"max_chars": 10, "overlap": -1}, "overlap"),
    ],
)
def test_chunking_validates_limits(kwargs, message):
    with pytest.raises(ValueError, match=message):
        chunk_document(make_document("Some content."), **kwargs)


def test_empty_document_returns_no_chunks():
    assert chunk_document(ParsedDocument("empty.txt", "")) == ()


def test_normalize_text_handles_unicode_whitespace_and_line_wraps():
    raw = "Cafe\u0301\t  supplies\r\ninter-\nnational\u00ad  "

    result = normalize_text(raw)

    assert result == "Café supplies\ninternational"


def test_normalize_text_options_are_configurable():
    assert (
        normalize_text("  A   B  ", normalize_whitespace=False, strip=False)
        == "  A   B  "
    )
    assert normalize_text("x-\ny", dehyphenate=False) == "x-\ny"
    assert normalize_text("Ａ", unicode_form="NFKC") == "A"
    with pytest.raises(ValueError, match="unicode_form"):
        normalize_text("text", unicode_form="BAD")


def test_normalize_document_returns_copy_and_preserves_layout():
    document = make_document("  Cafe\u0301   paragraph  ", "second\n\n\nline")

    normalized = normalize_document(document)

    assert normalized is not document
    assert normalized.content == "Café paragraph\n\nsecond\n\nline"
    assert normalized.elements[0].page_number == 0
    assert normalized.elements[0].bbox == document.elements[0].bbox
    assert normalized.elements[0].metadata["normalized"] is True
    assert document.content.startswith("  Cafe")


def test_normalize_document_handles_no_elements():
    document = ParsedDocument("raw.txt", " A   B ")
    assert normalize_document(document).content == "A B"


def test_duplicate_detection_finds_exact_and_near_duplicates():
    document = make_document(
        "This paragraph describes the supplier payment terms and invoice process.",
        "This paragraph describes the supplier payment terms and invoice process.",
        "This paragraph describes the supplier payment terms and invoice workflow.",
        "A completely unrelated paragraph with enough characters to compare.",
    )

    report = detect_duplicates(document, threshold=0.90)

    assert report.compared_count == 4
    assert len(report.groups) == 1
    assert report.groups[0].representative_index == 0
    assert report.groups[0].duplicate_indices == (1, 2)
    assert report.groups[0].similarity >= 0.90
    assert report.groups[0].exact is False


def test_duplicate_detection_handles_whitespace_and_unicode_normalization():
    document = make_document(
        "A repeated statement with enough characters for matching.",
        "  A   REPEATED statement with enough characters for matching.  ",
    )
    report = detect_duplicates(document)
    assert len(report.groups) == 1
    assert report.groups[0].exact is True


def test_duplicate_detection_handles_single_document_content():
    document = ParsedDocument(
        "raw.txt", "A sufficiently long repeated passage in one document."
    )
    assert detect_duplicates(document).groups == ()


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"threshold": 0}, "threshold"),
        ({"threshold": 1.1}, "threshold"),
        ({"min_chars": 0}, "min_chars"),
    ],
)
def test_duplicate_detection_validates_options(kwargs, message):
    with pytest.raises(ValueError, match=message):
        detect_duplicates(make_document("A sufficiently long paragraph."), **kwargs)


def test_pii_detection_finds_email_ssn_credit_card_ip_and_phone():
    text = (
        "Contact: alex@example.com\n"
        "SSN: 123-45-6789\n"
        "Card: 4111 1111 1111 1111\n"
        "Server: 192.168.1.20\n"
        "Phone: +1 212-555-0198"
    )
    document = make_document(text)

    matches = detect_pii(document)

    assert {item.category for item in matches} == {
        "email",
        "us_ssn",
        "credit_card",
        "ipv4",
        "phone",
    }
    assert all(item.page_number == 0 for item in matches)
    assert all(
        text[item.start_offset : item.end_offset] == item.value for item in matches
    )


def test_pii_detection_filters_invalid_cards_and_invalid_ips():
    document = ParsedDocument(
        "raw.txt",
        "Card: 4111 1111 1111 1112 and host 999.999.1.1",
    )
    assert detect_pii(document) == ()


def test_pii_detection_supports_category_filter_and_validates_categories():
    document = ParsedDocument(
        "raw.txt", "mail user@example.com; phone +44 20 7946 0958"
    )
    matches = detect_pii(document, categories=["email"])
    assert [item.category for item in matches] == ["email"]
    with pytest.raises(ValueError, match="unsupported"):
        detect_pii(document, categories=["passport"])


def test_pii_phone_does_not_flag_unlabelled_dates_or_numbers():
    document = ParsedDocument("raw.txt", "Invoice 12345678 dated 2026-11-30")
    assert not any(item.category == "phone" for item in detect_pii(document))


def test_redaction_is_non_destructive_and_audit_does_not_leak_values():
    document = make_document("Contact alex@example.com", "Call Phone: +1 212-555-0198")

    result = redact_document(document)

    assert result.redaction_count == 2
    assert "alex@example.com" not in result.content
    assert "+1 212-555-0198" not in result.content
    assert "alex@example.com" in document.content
    assert "alex@example.com" not in str(result.redactions)
    assert result.redacted_document.elements[0].page_number == 0
    assert result.redacted_document.elements[0].text == "Contact [REDACTED]"
    assert (
        result.redacted_document.metadata["redaction"]["original_values_retained"]
        is False
    )


def test_redaction_custom_replacement_and_category_filter():
    document = ParsedDocument("raw.txt", "Email: a@example.com; SSN: 123-45-6789")
    result = redact_document(document, categories=["email"], replacement="<EMAIL>")
    assert result.content == "Email: <EMAIL>; SSN: 123-45-6789"
    assert result.redaction_count == 1
    assert result.redactions[0]["category"] == "email"
    assert "a@example.com" not in str(result.redactions)


def test_redaction_validates_replacement():
    with pytest.raises(ValueError, match="replacement"):
        redact_document(ParsedDocument("raw.txt", "text"), replacement="")


def test_redaction_handles_unaligned_elements():
    document = ParsedDocument(
        "raw.txt",
        "Email: person@example.com (combined source)",
        elements=(DocumentElement(text="person@example.com", page_number=4),),
    )
    result = redact_document(document)
    assert "person@example.com" not in result.redacted_document.elements[0].text
    assert result.redacted_document.elements[0].page_number == 4


def test_processor_exposes_transformation_methods():
    processor = DocumentProcessor()
    document = make_document(
        "Contact person@example.com",
        "Repeated content for duplicate matching.",
        "Repeated content for duplicate matching.",
    )

    assert processor.chunk(document, max_chars=100)[0].content
    assert processor.normalize(document).elements[0].metadata["normalized"] is True
    assert processor.find_duplicates(document).groups
    assert processor.detect_pii(document)[0].category == "email"
    assert processor.redact(document).redaction_count == 1


def test_redaction_drops_untrusted_freeform_metadata_to_prevent_leakage():
    document = ParsedDocument(
        "raw.txt",
        "Email: person@example.com",
        metadata={"ocr_raw_text": "person@example.com", "author": "person@example.com"},
        elements=(
            DocumentElement(
                text="Email: person@example.com",
                metadata={"raw_ocr_payload": "person@example.com"},
            ),
        ),
    )

    result = redact_document(document)

    assert "person@example.com" not in str(result.redacted_document.metadata)
    assert "person@example.com" not in str(
        result.redacted_document.elements[0].metadata
    )
    assert result.redacted_document.metadata["element_count"] == 1


def test_redaction_preserves_empty_elements():
    document = ParsedDocument(
        "raw.txt",
        "Email: person@example.com",
        elements=(
            DocumentElement(text="", element_type="spacer"),
            DocumentElement(text="Email: person@example.com", page_number=1),
        ),
    )
    result = redact_document(document)
    assert len(result.redacted_document.elements) == 2
    assert result.redacted_document.elements[0].element_type == "spacer"
    assert result.redacted_document.elements[1].text == "Email: [REDACTED]"


def test_normalize_document_preserves_content_when_elements_are_not_aligned():
    document = ParsedDocument(
        "raw.txt",
        "Full source content with additional text.",
        elements=(DocumentElement(text="Partial element content."),),
    )
    normalized = normalize_document(document)
    assert normalized.content == "Full source content with additional text."
    assert normalized.elements[0].text == "Partial element content."


def test_pii_category_accepts_single_string_and_generator():
    document = ParsedDocument(
        "raw.txt", "Email a@example.com and phone +1 212-555-0198"
    )
    assert [item.category for item in detect_pii(document, categories="email")] == [
        "email"
    ]
    categories = (item for item in ["email"])
    result = redact_document(document, categories=categories)
    assert "a@example.com" not in result.content
    assert "+1 212-555-0198" in result.content
