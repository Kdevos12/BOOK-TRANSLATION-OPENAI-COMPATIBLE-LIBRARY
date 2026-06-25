"""Layout-aware extraction: PDF -> Document, via PyMuPDF."""

from __future__ import annotations

import fitz

from .models import Document, Page, Block, Span


class Extractor:
    """Read a born-digital PDF into the shared data model.

    Uses ``page.get_text("dict")`` to keep geometry (bbox), fonts, sizes and
    colors. Merges spans into paragraph-level ``Block``s, tags running
    headers/footers, and detects chapter boundaries for the context manager.
    """

    def extract(self, pdf_path: str) -> Document:
        """Parse ``pdf_path`` into a :class:`~booktrans.models.Document`."""
        pdf = fitz.open(pdf_path)
        pages = []
        for pno, page in enumerate(pdf):
            raw = page.get_text("dict")
            blocks = []
            for b in raw.get("blocks", []):
                if b.get("type") != 0:        # 0 == text block; skip images
                    continue
                spans = []
                for line in b.get("lines", []):
                    for sp in line.get("spans", []):
                        spans.append(Span(text=sp["text"], bbox=tuple(sp["bbox"]),
                                          font=sp.get("font", ""), size=sp.get("size", 0.0)))
                if not spans:
                    continue
                blocks.append(Block(spans=spans, bbox=tuple(b["bbox"]), page_no=pno))
            pages.append(Page(number=pno, size=(page.rect.width, page.rect.height),
                              blocks=blocks))
        doc = Document(path=pdf_path, pages=pages)
        pdf.close()
        return doc

    def _merge_spans_into_blocks(self, raw_page: dict) -> list:
        """Group PyMuPDF spans/lines into paragraph blocks with a unified bbox."""
        raise NotImplementedError

    def _detect_headers_footers(self, document: Document) -> None:
        """Tag blocks that repeat at the same position across pages."""
        raise NotImplementedError
