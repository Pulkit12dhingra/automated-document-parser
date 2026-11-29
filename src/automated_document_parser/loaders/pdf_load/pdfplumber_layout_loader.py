"""Layout-aware PDF extraction using the MIT-licensed pdfplumber library."""

from __future__ import annotations

import logging
import statistics
from typing import Any

from langchain_core.documents import Document

from .base import BasePDFLoader

logger = logging.getLogger(__name__)


class PDFPlumberLayoutLoader(BasePDFLoader):
    """Extract ordered text blocks and tables with page-level coordinates.

    The backend emits one LangChain document per semantic element. Metadata
    contains page dimensions, element type, bounding box, reading order and
    font hints. Tables retain their original cell matrix in ``table_rows``.
    Reading order uses a heuristic for simple multi-column layouts; complex
    magazine-style layouts may require custom table or column settings.
    """

    def load(self) -> list[Document]:
        """Extract text and tables from a local PDF while preserving layout."""
        try:
            import pdfplumber
        except ImportError as exc:
            raise ImportError(
                "The layout-aware PDF backend requires pdfplumber. "
                "Install with: pip install 'automated-document-parser[pdf-layout]'"
            ) from exc

        source = str(self.file_path)
        extract_tables = self.kwargs.get("extract_tables", True)
        detect_headings = self.kwargs.get("detect_headings", True)
        table_settings = self.kwargs.get("table_settings")
        documents: list[Document] = []

        try:
            with pdfplumber.open(source, password=self.kwargs.get("password")) as pdf:
                pdf_metadata = dict(pdf.metadata or {})
                for page_index, page in enumerate(pdf.pages):
                    documents.extend(
                        self._extract_page(
                            page=page,
                            source=source,
                            page_number=page_index,
                            pdf_metadata=pdf_metadata,
                            extract_tables=extract_tables,
                            detect_headings=detect_headings,
                            table_settings=table_settings,
                        )
                    )
        except (OSError, ValueError) as exc:
            raise RuntimeError(
                f"Failed to extract PDF layout from {source}: {exc}"
            ) from exc

        return documents

    @staticmethod
    def _extract_page(
        *,
        page: Any,
        source: str,
        page_number: int,
        pdf_metadata: dict[str, Any],
        extract_tables: bool,
        detect_headings: bool,
        table_settings: dict[str, Any] | None,
    ) -> list[Document]:
        """Extract one page into ordered text and table elements."""
        tables: list[dict[str, Any]] = []
        table_regions: list[tuple[float, float, float, float]] = []

        if extract_tables:
            found_tables = page.find_tables(table_settings=table_settings)
            for table_index, table in enumerate(found_tables):
                rows = table.extract() or []
                normalised_rows = [
                    ["" if cell is None else str(cell) for cell in row] for row in rows
                ]
                if not any(
                    any(cell.strip() for cell in row) for row in normalised_rows
                ):
                    continue
                bbox = tuple(float(value) for value in table.bbox)
                table_regions.append(bbox)
                tables.append(
                    {
                        "top": bbox[1],
                        "x0": bbox[0],
                        "bbox": bbox,
                        "table_index": table_index,
                        "rows": normalised_rows,
                    }
                )

        words = page.extract_words(
            x_tolerance=2,
            y_tolerance=3,
            keep_blank_chars=False,
            use_text_flow=False,
            extra_attrs=["fontname", "size"],
        )
        visible_words = [
            word for word in words if not _inside_any_region(word, table_regions)
        ]
        lines = _group_words_into_lines(visible_words, page_width=float(page.width))
        lines, column_centres = _order_lines_by_columns(
            lines,
            page_width=float(page.width),
            page_height=float(page.height),
        )

        sizes = [
            float(word["size"])
            for line in lines
            for word in line["words"]
            if isinstance(word.get("size"), (int, float))
        ]
        typical_size = statistics.median(sizes) if sizes else 10.0
        elements: list[dict[str, Any]] = []

        for line in lines:
            line_words = line["words"]
            text = " ".join(str(word["text"]) for word in line_words).strip()
            if not text:
                continue
            font_sizes = [
                float(word["size"])
                for word in line_words
                if isinstance(word.get("size"), (int, float))
            ]
            font_names = [str(word.get("fontname", "")) for word in line_words]
            max_size = max(font_sizes, default=typical_size)
            is_bold = any("bold" in font.lower() for font in font_names)
            is_heading = detect_headings and (
                max_size >= typical_size * 1.25 or is_bold and max_size >= typical_size
            )
            elements.append(
                {
                    "top": line["top"],
                    "x0": line["x0"],
                    "text": text,
                    "element_type": "heading" if is_heading else "paragraph",
                    "bbox": (
                        min(float(word["x0"]) for word in line_words),
                        min(float(word["top"]) for word in line_words),
                        max(float(word["x1"]) for word in line_words),
                        max(float(word["bottom"]) for word in line_words),
                    ),
                    "font_size": max_size,
                    "font_names": sorted(set(font_names)),
                    "column_order": line.get("column_order", 0),
                }
            )

        for table in tables:
            table["column_order"] = (
                min(
                    range(len(column_centres)),
                    key=lambda index: abs(table["x0"] - column_centres[index]),
                )
                if column_centres
                else 0
            )
            elements.append(
                {
                    "top": table["top"],
                    "x0": table["x0"],
                    "text": _table_to_markdown(table["rows"]),
                    "element_type": "table",
                    "bbox": table["bbox"],
                    "table_index": table["table_index"],
                    "table_rows": table["rows"],
                    "column_order": table["column_order"],
                }
            )

        elements.sort(
            key=lambda item: (
                item.get("column_order", 0),
                item["top"],
                item["x0"],
            )
        )
        documents: list[Document] = []
        for reading_order, element in enumerate(elements):
            metadata = {
                "source": source,
                "page": page_number,
                "page_number": page_number,
                "page_width": float(page.width),
                "page_height": float(page.height),
                "element_type": element["element_type"],
                "bbox": list(element["bbox"]),
                "reading_order": reading_order,
                "extraction_method": "pdfplumber-layout",
                "reading_order_strategy": "column-aware-top-to-bottom-left-to-right",
                "pdf_metadata": pdf_metadata,
            }
            for key in ("font_size", "font_names", "table_index", "table_rows"):
                if key in element:
                    metadata[key] = element[key]
            documents.append(Document(page_content=element["text"], metadata=metadata))

        return documents

    def get_install_command(self) -> str:
        """Return the installation command for this layout-aware backend."""
        return "pip install 'automated-document-parser[pdf-layout]'"


def _group_words_into_lines(
    words: list[dict[str, Any]], *, page_width: float
) -> list[dict[str, Any]]:
    """Group words into visual lines without joining separate text columns."""
    ordered = sorted(words, key=lambda word: (float(word["top"]), float(word["x0"])))
    lines: list[dict[str, Any]] = []
    for word in ordered:
        word_top = float(word["top"])
        word_x0 = float(word["x0"])
        column_gap = max(24.0, page_width * 0.04)
        target = next(
            (
                line
                for line in reversed(lines[-6:])
                if abs(line["top"] - word_top) <= 3.0
                and word_x0 - max(float(item["x1"]) for item in line["words"])
                <= column_gap
            ),
            None,
        )
        if target is None:
            lines.append({"top": word_top, "x0": float(word["x0"]), "words": [word]})
        else:
            target["words"].append(word)
            target["top"] = min(target["top"], word_top)
            target["x0"] = min(target["x0"], float(word["x0"]))

    for line in lines:
        line["words"].sort(key=lambda word: float(word["x0"]))
    return lines


def _inside_any_region(
    word: dict[str, Any],
    regions: list[tuple[float, float, float, float]],
) -> bool:
    """Return whether a word's centre lies inside an extracted table region."""
    x = (float(word["x0"]) + float(word["x1"])) / 2
    y = (float(word["top"]) + float(word["bottom"])) / 2
    return any(x0 <= x <= x1 and top <= y <= bottom for x0, top, x1, bottom in regions)


def _table_to_markdown(rows: list[list[str]]) -> str:
    """Render table cells as readable Markdown without changing cell values."""
    if not rows:
        return ""
    escaped = [
        [cell.replace("|", "\\|").replace("\n", " ").strip() for cell in row]
        for row in rows
    ]
    width = max(len(row) for row in escaped)
    padded = [row + [""] * (width - len(row)) for row in escaped]
    header = padded[0]
    separator = ["---"] * width
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(separator) + " |",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in padded[1:])
    return "\n".join(lines)


def _order_lines_by_columns(
    lines: list[dict[str, Any]], *, page_width: float, page_height: float
) -> tuple[list[dict[str, Any]], list[float]]:
    """Detect repeated column starts and return a column-aware reading order.

    A column is inferred only when at least two lines support each candidate
    start position. Sparse headings and page furniture remain before or after
    the main body instead of creating spurious columns.
    """
    if len(lines) < 4:
        for line in lines:
            line["column_order"] = 0
        return sorted(lines, key=lambda line: (line["top"], line["x0"])), []

    body_lines = [
        line
        for line in lines
        if page_height * 0.05 <= line["top"] <= page_height * 0.95
    ]
    starts = sorted(float(line["x0"]) for line in body_lines)
    threshold = max(48.0, page_width * 0.14)
    clusters: list[list[float]] = []
    for start in starts:
        if not clusters or start - clusters[-1][-1] > threshold:
            clusters.append([start])
        else:
            clusters[-1].append(start)

    supported = [cluster for cluster in clusters if len(cluster) >= 2]
    if len(supported) < 2:
        for line in lines:
            line["column_order"] = 0
        return sorted(lines, key=lambda line: (line["top"], line["x0"])), []

    centres = [sum(cluster) / len(cluster) for cluster in supported]
    for line in lines:
        if line["top"] < page_height * 0.05:
            line["column_order"] = -1
        elif line["top"] > page_height * 0.95:
            line["column_order"] = len(centres)
        else:
            line["column_order"] = min(
                range(len(centres)),
                key=lambda index: abs(line["x0"] - centres[index]),
            )

    return sorted(
        lines,
        key=lambda line: (line["column_order"], line["top"], line["x0"]),
    ), centres
