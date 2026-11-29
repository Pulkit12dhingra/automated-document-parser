"""Tests for evidence-linked document intelligence."""

from __future__ import annotations

import pytest

from automated_document_parser import (
    DocumentElement,
    DocumentIntelligence,
    DocumentProcessor,
    Evidence,
    ParsedDocument,
    StructuredExtraction,
)


@pytest.fixture
def invoice_document(tmp_path):
    source = tmp_path / "vendor-invoice.txt"
    content = (
        "TAX INVOICE\n"
        "Invoice Number: INV-2026-0042\n"
        "Invoice Date: 30 November 2026\n"
        "Vendor: Acme Industrial Supplies Ltd\n"
        "Customer: Northwind Manufacturing\n"
        "Contact Person: Jane Doe\n"
        "Email: billing@acme.example\n"
        "Phone: +1 212 555 0198\n"
        "GSTIN: 22AAAAA0000A1Z5\n"
        "Subtotal: $1,200.00\n"
        "Tax: $96.00\n"
        "Total Amount: $1,296.00\n"
        "Due Date: 15 December 2026"
    )
    return ParsedDocument(
        source=str(source),
        content=content,
        elements=(
            DocumentElement(
                text=content,
                element_type="text",
                page_number=0,
                bbox=(10.0, 20.0, 400.0, 600.0),
                metadata={"source": str(source)},
            ),
        ),
    )


def test_classifies_invoice_with_explainable_signals(invoice_document):
    result = DocumentIntelligence().classify(invoice_document)

    assert result.label == "invoice"
    assert 0 < result.confidence <= 1
    assert result.candidates[0].label == "invoice"
    assert any(signal.startswith("text:") for signal in result.candidates[0].signals)


def test_classification_unknown_for_unrecognized_content(tmp_path):
    document = ParsedDocument(str(tmp_path / "misc.txt"), "A few unrelated words.")

    result = DocumentIntelligence().classify(document)

    assert result.label == "unknown"
    assert result.confidence == 0
    assert result.candidates == ()


def test_classification_validates_top_k(invoice_document):
    with pytest.raises(ValueError, match="top_k"):
        DocumentIntelligence().classify(invoice_document, top_k=0)


def test_extracts_entities_with_exact_offsets_and_page_evidence(invoice_document):
    entities = DocumentIntelligence().extract_entities(invoice_document)
    by_type = {}
    for entity in entities:
        by_type.setdefault(entity.entity_type, []).append(entity)

    invoice_number = by_type["invoice_number"][0]
    assert invoice_number.value == "INV-2026-0042"
    assert invoice_number.evidence.page_number == 0
    assert invoice_number.evidence.bbox == (10.0, 20.0, 400.0, 600.0)
    start = invoice_number.evidence.start_offset
    end = invoice_number.evidence.end_offset
    assert invoice_document.content[start:end] == invoice_number.evidence.quote

    assert by_type["email"][0].normalized_value == "billing@acme.example"
    assert by_type["currency"][0].normalized_value == "USD 1200.00"
    assert by_type["date"][0].normalized_value == "2026-11-30"
    assert by_type["tax_id"][0].normalized_value == "22AAAAA0000A1Z5"
    assert by_type["person"][0].value == "Jane Doe"
    assert "Acme Industrial Supplies Ltd" in by_type["organization"][0].value


def test_extracts_schema_fields_and_retains_evidence(invoice_document):
    schema = {
        "title": "Invoice",
        "type": "object",
        "properties": {
            "invoice_number": {"type": "string"},
            "invoice_date": {"type": "string", "aliases": ["Invoice Date"]},
            "vendor": {"type": "string"},
            "total": {"type": "number"},
            "email": {"type": "string"},
            "due_date": {"type": "string"},
        },
        "required": ["invoice_number", "invoice_date", "total"],
    }

    result = DocumentIntelligence().extract(invoice_document, schema)

    assert isinstance(result, StructuredExtraction)
    assert result.schema_name == "Invoice"
    assert result.values["invoice_number"] == "INV-2026-0042"
    assert result.values["vendor"] == "Acme Industrial Supplies Ltd"
    assert result.values["total"] == 1296.0
    assert result.values["email"] == "billing@acme.example"
    assert result.missing_required == ()
    field = result.fields["total"]
    assert field.status == "extracted"
    assert field.confidence > 0.9
    assert field.evidence[0].quote == "$1,296.00"
    assert field.evidence[0].page_number == 0
    assert '"evidence"' in result.to_json()


def test_schema_reports_missing_required_fields(invoice_document):
    result = DocumentIntelligence().extract(
        invoice_document,
        {
            "properties": {
                "invoice_number": {"type": "string"},
                "purchase_order_number": {"type": "string"},
            },
            "required": ["invoice_number", "purchase_order_number"],
        },
    )

    assert result.values["purchase_order_number"] is None
    assert result.fields["purchase_order_number"].status == "missing"
    assert result.missing_required == ("purchase_order_number",)


def test_schema_reports_ambiguous_duplicate_label_values(tmp_path):
    content = "Invoice Number: INV-1\nInvoice Number: INV-2"
    document = ParsedDocument(str(tmp_path / "duplicate.txt"), content)

    result = DocumentIntelligence().extract(
        document,
        {"properties": {"invoice_number": {"type": "string"}}},
    )

    assert result.fields["invoice_number"].status == "ambiguous"
    assert result.values["invoice_number"] is None
    assert len(result.fields["invoice_number"].evidence) == 2


def test_schema_reports_type_mismatch(tmp_path):
    document = ParsedDocument(str(tmp_path / "amount.txt"), "Total: not-a-number")
    result = DocumentIntelligence().extract(
        document,
        {"properties": {"total": {"type": "number"}}},
    )

    assert result.fields["total"].status == "type_mismatch"
    assert result.values["total"] is None


def test_schema_requires_properties_object(invoice_document):
    with pytest.raises(TypeError, match="properties"):
        DocumentIntelligence().extract(invoice_document, {"type": "object"})


def test_processor_exposes_intelligence_methods(invoice_document):
    processor = DocumentProcessor()

    assert processor.classify(invoice_document).label == "invoice"
    assert processor.extract_entities(invoice_document)
    assert (
        processor.extract(
            invoice_document,
            {"properties": {"invoice_number": {"type": "string"}}},
        ).values["invoice_number"]
        == "INV-2026-0042"
    )


def test_processor_accepts_custom_schema_extractor(invoice_document):
    class FakeExtractor:
        def extract(self, document, schema):
            return StructuredExtraction(
                values={"custom": "value"},
                fields={
                    "custom": __import__("automated_document_parser").FieldExtraction(
                        value="value",
                        confidence=1.0,
                        status="extracted",
                        evidence=(Evidence("value", document.source),),
                    )
                },
            )

    processor = DocumentProcessor(schema_extractor=FakeExtractor())
    result = processor.extract(invoice_document, {"properties": {"custom": {}}})
    assert result.values["custom"] == "value"


def test_schema_invalid_property_name_is_rejected(invoice_document):
    with pytest.raises(ValueError, match="property names"):
        DocumentIntelligence().extract(invoice_document, {"properties": {"": {}}})


@pytest.mark.parametrize(
    "schema, message",
    [
        ({"properties": {"total": {"type": "object"}}}, "unsupported type"),
        ({"properties": {"total": {"aliases": 42}}}, "aliases"),
        ({"properties": {}, "required": "total"}, "required"),
        ({"properties": {"total": {}}, "required": ["missing"]}, "not defined"),
    ],
)
def test_schema_validation_rejects_unsupported_definitions(
    invoice_document, schema, message
):
    with pytest.raises((TypeError, ValueError), match=message):
        DocumentIntelligence().extract(invoice_document, schema)


def test_evidence_maps_combined_content_offsets_to_correct_element(tmp_path):
    first = DocumentElement(text="Cover page", page_number=0)
    second = DocumentElement(text="Invoice Number: INV-42", page_number=1)
    document = ParsedDocument(
        str(tmp_path / "two-pages.txt"),
        "Cover page\n\nInvoice Number: INV-42",
        elements=(first, second),
    )

    entity = next(
        item
        for item in DocumentIntelligence().extract_entities(document)
        if item.entity_type == "invoice_number"
    )
    assert entity.evidence.element_index == 1
    assert entity.evidence.page_number == 1
    assert entity.evidence.quote == "INV-42"


def test_filename_only_classification_is_supported(tmp_path):
    document = ParsedDocument(str(tmp_path / "supplier-invoice.pdf"), "")
    assert DocumentIntelligence().classify(document).label == "invoice"


def test_ambiguous_numeric_date_is_not_silently_normalized(tmp_path):
    document = ParsedDocument(str(tmp_path / "date.txt"), "Date: 01/02/2026")
    entity = next(
        item
        for item in DocumentIntelligence().extract_entities(document)
        if item.entity_type == "date"
    )
    assert entity.normalized_value == "01/02/2026"


def test_custom_backend_must_return_structured_extraction(invoice_document):
    class InvalidBackend:
        def extract(self, document, schema):
            return {"field": "value"}

    with pytest.raises(TypeError, match="StructuredExtraction"):
        DocumentIntelligence(schema_extractor=InvalidBackend()).extract(
            invoice_document, {"properties": {"field": {}}}
        )


def test_schema_coerces_integer_and_boolean_fields(tmp_path):
    document = ParsedDocument(
        str(tmp_path / "form.txt"),
        "Employee Count: 42\nApproved: yes",
    )
    result = DocumentIntelligence().extract(
        document,
        {
            "properties": {
                "employee_count": {"type": "integer"},
                "approved": "boolean",
            }
        },
    )
    assert result.values == {"employee_count": 42, "approved": True}
    assert all(field.status == "extracted" for field in result.fields.values())


def test_schema_enum_mismatch_is_not_returned_as_valid_value(tmp_path):
    document = ParsedDocument(str(tmp_path / "status.txt"), "Status: pending")
    result = DocumentIntelligence().extract(
        document,
        {"properties": {"status": {"type": "string", "enum": ["paid", "overdue"]}}},
    )
    assert result.values["status"] is None
    assert result.fields["status"].status == "type_mismatch"


def test_schema_rejects_non_string_alias_members(invoice_document):
    with pytest.raises(TypeError, match="only strings"):
        DocumentIntelligence().extract(
            invoice_document,
            {"properties": {"vendor": {"aliases": ["supplier", 42]}}},
        )


def test_schema_rejects_non_mapping_schema(invoice_document):
    with pytest.raises(TypeError, match="schema must be a mapping"):
        DocumentIntelligence().extract(invoice_document, "not-a-schema")


def test_ambiguous_classification_caps_top_candidate_confidence(tmp_path):
    document = ParsedDocument(str(tmp_path / "mixed.txt"), "Invoice contract")
    result = DocumentIntelligence().classify(document)
    assert result.confidence <= 0.60
    assert result.candidates[0].confidence == result.confidence


def test_evidence_offsets_skip_empty_elements_consistently(tmp_path):
    document = ParsedDocument(
        str(tmp_path / "empty-page.txt"),
        "Invoice Number: INV-7",
        elements=(
            DocumentElement(text=""),
            DocumentElement(text="Invoice Number: INV-7", page_number=2),
        ),
    )
    entity = next(
        item
        for item in DocumentIntelligence().extract_entities(document)
        if item.entity_type == "invoice_number"
    )
    assert entity.evidence.element_index == 1
    assert entity.evidence.page_number == 2


def test_schema_enum_must_be_a_list(invoice_document):
    with pytest.raises(TypeError, match="enum"):
        DocumentIntelligence().extract(
            invoice_document,
            {"properties": {"invoice_number": {"enum": "INV-1"}}},
        )


def test_schema_number_coerces_currency_codes_and_parentheses(tmp_path):
    document = ParsedDocument(
        str(tmp_path / "totals.txt"),
        "Total: USD 1,200.50\nTax: (₹250.00)",
    )
    result = DocumentIntelligence().extract(
        document,
        {"properties": {"total": {"type": "number"}, "tax": {"type": "number"}}},
    )
    assert result.values["total"] == 1200.5
    assert result.values["tax"] == -250.0


def test_phone_pattern_does_not_duplicate_numeric_document_identifiers(tmp_path):
    document = ParsedDocument(str(tmp_path / "id.txt"), "Invoice Number: 12345678")
    entities = DocumentIntelligence().extract_entities(document)
    assert [entity.entity_type for entity in entities] == ["invoice_number"]
