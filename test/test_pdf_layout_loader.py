"""Tests for the optional layout-aware PDF extraction backend."""

from __future__ import annotations

import sys
from pathlib import Path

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


class TestOptionalOCRAndImageExtraction:
    """Test OCR fallback and image-region artifact extraction without Tesseract."""

    def test_ocr_page_groups_words_and_normalizes_confidence(self, monkeypatch):
        from types import SimpleNamespace

        from automated_document_parser.loaders.pdf_load.pdfplumber_layout_loader import (
            _ocr_page,
        )

        class FakePage:
            width = 612
            height = 792

        fake_output = SimpleNamespace(DICT="dict")
        fake_tesseract = SimpleNamespace(
            Output=fake_output,
            image_to_data=lambda *args, **kwargs: {
                "text": ["Scanned", "invoice"],
                "conf": ["90", "80"],
                "block_num": [1, 1],
                "par_num": [1, 1],
                "line_num": [1, 1],
                "left": [20, 150],
                "top": [40, 40],
                "width": [110, 100],
                "height": [30, 30],
            },
        )
        monkeypatch.setitem(sys.modules, "pytesseract", fake_tesseract)
        monkeypatch.setattr(
            "automated_document_parser.loaders.pdf_load.pdfplumber_layout_loader._render_pdf_page",
            lambda source, page_number, resolution: SimpleNamespace(
                width=1224, height=1584
            ),
        )

        elements = _ocr_page(
            FakePage(),
            source="scan.pdf",
            page_number=0,
            resolution=200,
            languages="eng",
            config="",
        )

        assert len(elements) == 1
        assert elements[0]["text"] == "Scanned invoice"
        assert elements[0]["element_type"] == "paragraph"
        assert elements[0]["extraction_method"] == "tesseract-ocr"
        assert elements[0]["confidence"] == pytest.approx(0.85)
        assert elements[0]["bbox"] == pytest.approx((10, 20, 125, 35))

    def test_ocr_missing_dependency_has_install_guidance(self, monkeypatch):
        from automated_document_parser.loaders.pdf_load.pdfplumber_layout_loader import (
            _ocr_page,
        )

        monkeypatch.setitem(sys.modules, "pytesseract", None)
        with pytest.raises(ImportError, match=r"\[ocr\].*Tesseract"):
            _ocr_page(
                object(),
                source="scan.pdf",
                page_number=0,
                resolution=200,
                languages="eng",
                config="",
            )

    def test_image_regions_are_saved_as_rendered_crops(self, tmp_path, monkeypatch):
        from PIL import Image

        from automated_document_parser.loaders.pdf_load.pdfplumber_layout_loader import (
            _extract_image_regions,
        )

        class FakePage:
            width = 612
            height = 792

            def __init__(self):
                self.images = [{"x0": 10, "top": 20, "x1": 110, "bottom": 120}]

        monkeypatch.setattr(
            "automated_document_parser.loaders.pdf_load.pdfplumber_layout_loader._render_pdf_page",
            lambda source, page_number, resolution: Image.new(
                "RGB", (612, 792), "white"
            ),
        )
        elements = _extract_image_regions(
            FakePage(),
            source="report.pdf",
            page_number=0,
            output_dir=tmp_path,
            resolution=200,
        )

        assert len(elements) == 1
        asset = Path(elements[0]["asset_path"])
        assert asset.exists()
        assert asset.name.endswith("_page_0001_image_001.png")
        assert elements[0]["element_type"] == "image"
        assert elements[0]["bbox"] == (10, 20, 110, 120)
        assert elements[0]["image_extraction_method"] == "rendered-page-region-crop"

    def test_install_guidance_reflects_enabled_optional_capabilities(self, tmp_path):
        ocr_loader = PDFPlumberLayoutLoader("scan.pdf", ocr_fallback=True)
        assert "[pdf-layout,ocr]" in ocr_loader.get_install_command()
        assert "Tesseract" in ocr_loader.get_install_command()

        image_loader = PDFPlumberLayoutLoader("scan.pdf", image_output_dir=tmp_path)
        assert "[pdf-layout,pdf-images]" in image_loader.get_install_command()

        combined_loader = PDFPlumberLayoutLoader(
            "scan.pdf", ocr_fallback=True, image_output_dir=tmp_path
        )
        assert "[pdf-layout,ocr,pdf-images]" in combined_loader.get_install_command()

    def test_pdfium_renders_pdf_pages_for_visual_processing(self, layout_pdf):
        from automated_document_parser.loaders.pdf_load.pdfplumber_layout_loader import (
            _render_pdf_page,
        )

        rendered = _render_pdf_page(str(layout_pdf), 0, 144)
        assert rendered.width == 1224
        assert rendered.height == 1584

    def test_missing_pdfium_dependency_has_install_guidance(self, monkeypatch):
        from automated_document_parser.loaders.pdf_load.pdfplumber_layout_loader import (
            _render_pdf_page,
        )

        monkeypatch.setitem(sys.modules, "pypdfium2", None)
        with pytest.raises(ImportError, match=r"\[ocr\].*pdf-images"):
            _render_pdf_page("scan.pdf", 0, 200)

    def test_extracts_embedded_pdf_image_region_to_artifact(self, tmp_path):
        from PIL import Image

        image_path = tmp_path / "embedded.png"
        Image.new("RGB", (300, 180), "navy").save(image_path)
        pdf_path = tmp_path / "image-report.pdf"
        pdf = canvas.Canvas(str(pdf_path), pagesize=(600, 400))
        pdf.drawImage(str(image_path), 100, 100, width=300, height=180)
        pdf.save()

        output_dir = tmp_path / "extracted"
        docs = PDFPlumberLayoutLoader(
            pdf_path,
            extract_tables=False,
            image_output_dir=output_dir,
        ).load()

        image_elements = [
            doc for doc in docs if doc.metadata["element_type"] == "image"
        ]
        assert len(image_elements) == 1
        asset = Path(image_elements[0].metadata["asset_path"])
        assert asset.exists()
        assert asset.parent == output_dir
        assert image_elements[0].metadata["image_extraction_method"] == (
            "rendered-page-region-crop"
        )

    def test_ocr_fallback_is_invoked_only_for_text_poor_pages(self, monkeypatch):
        import automated_document_parser.loaders.pdf_load.pdfplumber_layout_loader as module

        class FakePage:
            width = 612
            height = 792

            def __init__(self):
                self.images = []

            @staticmethod
            def find_tables(table_settings=None):
                return []

            @staticmethod
            def extract_words(**kwargs):
                return []

        called = []

        def fake_ocr(*args, **kwargs):
            called.append(kwargs)
            return [
                {
                    "top": 10,
                    "x0": 10,
                    "text": "OCR result",
                    "element_type": "paragraph",
                    "bbox": (10, 10, 100, 30),
                    "confidence": 0.91,
                    "extraction_method": "tesseract-ocr",
                }
            ]

        monkeypatch.setattr(module, "_ocr_page", fake_ocr)
        monkeypatch.setattr(
            module,
            "_render_pdf_page",
            lambda source, page_number, resolution: object(),
        )
        docs = module.PDFPlumberLayoutLoader._extract_page(
            page=FakePage(),
            source="scan.pdf",
            page_number=0,
            pdf_metadata={},
            extract_tables=False,
            detect_headings=True,
            table_settings=None,
            ocr_fallback=True,
            ocr_min_characters=20,
        )

        assert len(called) == 1
        assert docs[0].page_content == "OCR result"
        assert docs[0].metadata["confidence"] == pytest.approx(0.91)
        assert docs[0].metadata["extraction_method"] == "tesseract-ocr"

        class NativeTextPage(FakePage):
            @staticmethod
            def extract_words(**kwargs):
                return [
                    {
                        "text": "This native text is already sufficient",
                        "x0": 10,
                        "x1": 240,
                        "top": 10,
                        "bottom": 22,
                        "size": 10,
                        "fontname": "Helvetica",
                    }
                ]

        module.PDFPlumberLayoutLoader._extract_page(
            page=NativeTextPage(),
            source="digital.pdf",
            page_number=0,
            pdf_metadata={},
            extract_tables=False,
            detect_headings=True,
            table_settings=None,
            ocr_fallback=True,
            ocr_min_characters=20,
        )
        assert len(called) == 1

    def test_real_tesseract_ocr_on_scanned_pdf_when_system_tools_exist(self, tmp_path):
        import shutil

        if not shutil.which("tesseract"):
            pytest.skip("Tesseract is required for the OCR integration test")

        from PIL import Image, ImageDraw, ImageFont

        image_path = tmp_path / "scan.png"
        image = Image.new("RGB", (1600, 500), "white")
        draw = ImageDraw.Draw(image)
        draw.text(
            (80, 160),
            "INVOICE NUMBER 48291",
            fill="black",
            font=ImageFont.load_default(size=72),
        )
        image.save(image_path)

        pdf_path = tmp_path / "scanned.pdf"
        pdf = canvas.Canvas(str(pdf_path), pagesize=(800, 250))
        pdf.drawImage(str(image_path), 0, 0, width=800, height=250)
        pdf.save()

        docs = PDFPlumberLayoutLoader(
            pdf_path,
            extract_tables=False,
            ocr_fallback=True,
            ocr_min_characters=20,
            ocr_resolution=250,
        ).load()

        ocr_docs = [
            doc for doc in docs if doc.metadata["extraction_method"] == "tesseract-ocr"
        ]
        assert ocr_docs
        assert "48291" in " ".join(doc.page_content for doc in ocr_docs)
        assert all(0 <= doc.metadata["confidence"] <= 1 for doc in ocr_docs)
