"""Tests for the optional layout-aware PDF extraction backend."""

from __future__ import annotations

import sys

import pytest
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from automated_document_parser import DocumentProcessor, ParsedDocument
from automated_document_parser.loaders.pdf_load import PDFLoader
from automated_document_parser.loaders.pdf_load.pdfplumber_layout_loader import (
    PDFPlumberLayoutLoader,
)
from automated_document_parser.loaders.pdf_load.pdfplumber_loader import (
    PDFPlumberLoader,
)


@pytest.fixture
def layout_pdf(tmp_path):
    """Create a small PDF with heading, prose and a ruled two-column table."""
    path = tmp_path / "layout-sample.pdf"
    pdf = canvas.Canvas(str(path), pagesize=letter)
    pdf.setTitle("Layout extraction fixture")

    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(72, 730, "Quarterly Results")
    pdf.setFont("Helvetica", 11)
    pdf.drawString(72, 700, "Revenue increased during the reporting period.")
    pdf.drawString(72, 680, "Operating costs remained stable.")

    left, right = 72, 360
    top, bottom = 640, 580
    middle = 220
    for y in (top, top - 30, bottom):
        pdf.line(left, y, right, y)
    for x in (left, middle, right):
        pdf.line(x, top, x, bottom)

    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(left + 6, top - 20, "Metric")
    pdf.drawString(middle + 6, top - 20, "Value")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(left + 6, top - 50, "Revenue")
    pdf.drawString(middle + 6, top - 50, "$125M")
    pdf.showPage()
    pdf.save()
    return path


class TestPDFPlumberLayoutLoader:
    """Exercise layout extraction and optional dependency behaviour."""

    def test_extracts_headings_paragraphs_tables_and_coordinates(self, layout_pdf):
        loader = PDFPlumberLayoutLoader(layout_pdf)
        documents = loader.load()

        assert documents
        types = [document.metadata["element_type"] for document in documents]
        assert "heading" in types
        assert "paragraph" in types
        assert "table" in types

        heading = next(
            document
            for document in documents
            if document.metadata["element_type"] == "heading"
        )
        assert heading.page_content == "Quarterly Results"
        assert heading.metadata["page"] == 0
        assert heading.metadata["page_width"] == pytest.approx(612)
        assert len(heading.metadata["bbox"]) == 4
        assert heading.metadata["reading_order"] == 0

        table = next(
            document
            for document in documents
            if document.metadata["element_type"] == "table"
        )
        assert table.metadata["table_rows"] == [
            ["Metric", "Value"],
            ["Revenue", "$125M"],
        ]
        assert "Revenue" in table.page_content
        assert "$125M" in table.page_content

    def test_multi_column_text_is_read_left_column_then_right_column(self, tmp_path):
        path = tmp_path / "two-columns.pdf"
        pdf = canvas.Canvas(str(path), pagesize=letter)
        pdf.setFont("Helvetica", 11)
        for index, y in enumerate((700, 680, 660), start=1):
            pdf.drawString(72, y, f"Left column line {index}")
            pdf.drawString(330, y, f"Right column line {index}")
        pdf.save()

        documents = PDFPlumberLayoutLoader(path, extract_tables=False).load()
        text = [document.page_content for document in documents]

        assert text == [
            "Left column line 1",
            "Left column line 2",
            "Left column line 3",
            "Right column line 1",
            "Right column line 2",
            "Right column line 3",
        ]
        assert documents[0].metadata["reading_order_strategy"] == (
            "column-aware-top-to-bottom-left-to-right"
        )

    def test_can_disable_table_and_heading_detection(self, layout_pdf):
        documents = PDFPlumberLayoutLoader(
            layout_pdf, extract_tables=False, detect_headings=False
        ).load()

        assert documents
        assert all(
            document.metadata["element_type"] == "paragraph" for document in documents
        )
        assert any("Revenue" in document.page_content for document in documents)

    def test_page_loader_extracts_tables_without_langchain_community(self, layout_pdf):
        documents = PDFPlumberLoader(layout_pdf).load()

        assert len(documents) == 1
        assert documents[0].metadata["table_count"] == 1
        assert documents[0].metadata["table_rows"][0][1] == ["Revenue", "$125M"]
        assert "Quarterly Results" in documents[0].page_content
        assert "$125M" in documents[0].page_content

    def test_pdf_loader_registry_exposes_layout_backend(self, layout_pdf):
        documents = PDFLoader(layout_pdf, method="pdfplumber-layout").load()
        assert any(
            document.metadata["element_type"] == "table" for document in documents
        )

    def test_missing_optional_dependency_has_install_guidance(
        self, layout_pdf, monkeypatch
    ):
        monkeypatch.setitem(sys.modules, "pdfplumber", None)
        with pytest.raises(
            ImportError, match=r"automated-document-parser\[pdf-layout\]"
        ):
            PDFPlumberLayoutLoader(layout_pdf).load()

    def test_document_processor_preserves_layout_metadata(self, layout_pdf):
        result = DocumentProcessor().process(
            layout_pdf,
            pdf_loader_method="pdfplumber-layout",
        )

        assert isinstance(result, ParsedDocument)
        assert any(element.element_type == "heading" for element in result.elements)
        table = next(
            element for element in result.elements if element.element_type == "table"
        )
        assert table.bbox is not None
        assert table.page_number == 0
        assert table.reading_order is not None
        assert table.metadata["table_rows"][1] == ["Revenue", "$125M"]
