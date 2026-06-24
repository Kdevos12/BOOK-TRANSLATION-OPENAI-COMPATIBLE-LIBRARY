"""Layout-aware extraction: PDF -> Document, via PyMuPDF."""

from __future__ import annotations

from .models import Document


class Extractor:
    """Read a born-digital PDF into the shared data model.

    Uses ``page.get_text("dict")`` to keep geometry (bbox), fonts, sizes and
    colors. Merges spans into paragraph-level ``Block``s, tags running
    headers/footers, and detects chapter boundaries for the context manager.
    """

    def extract(self, pdf_path: str) -> Document:
        """Parse ``pdf_path`` into a :class:`~booktrans.models.Document`."""
        raise NotImplementedError

    def _merge_spans_into_blocks(self, raw_page: dict) -> list:
        """Group PyMuPDF spans/lines into paragraph blocks with a unified bbox."""
        raise NotImplementedError

    def _detect_headers_footers(self, document: Document) -> None:
        """Tag blocks that repeat at the same position across pages."""
        raise NotImplementedError
