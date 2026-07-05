"""In-place overlay renderer: mask original text, draw translation at same bbox.

Visually faithful (keeps images/layout exact) but fragile under text expansion.
Default for French. Handles the +20% expansion by shrinking the font until the
translated text fits the original box.
"""

from __future__ import annotations

import logging
import fitz

from ..fonts import FONT_FILE, FONT_NAME, sanitize
from ..models import Block, Document
from .base import Renderer

log = logging.getLogger(__name__)


class OverlayRenderer(Renderer):
    """Redaction + ``insert_textbox`` + font auto-shrink."""

    def __init__(self, min_font_size: float = 5.0) -> None:
        self.min_font_size = min_font_size

    def render(self, original_pdf: str, document: Document, output_path: str) -> str:
        pdf = fitz.open(original_pdf)               # opened read; saved to new path
        by_page: dict[int, list[Block]] = {}
        for b in document.iter_blocks():
            if b.translation:
                by_page.setdefault(b.page_no, []).append(b)
        for pno, blocks in by_page.items():
            page = pdf[pno]
            for b in blocks:
                self._redact_original(page, b)
            page.apply_redactions()
            for b in blocks:
                self._fit_text(page, b)
        pdf.save(output_path)
        pdf.close()
        return output_path

    def _redact_original(self, page, block: Block) -> None:
        """Cover the source text (redaction annotation) without disturbing images."""
        page.add_redact_annot(fitz.Rect(block.bbox), fill=(1, 1, 1))

    def _fit_text(self, page, block: Block) -> float:
        """Insert ``block.translation`` into ``block.bbox``, shrinking font on overflow.

        PyMuPDF's ``insert_textbox`` returns a negative value when text doesn't
        fit; loop reducing the size down to ``min_font_size``, then log a warning
        rather than clipping silently. Returns the size actually used.
        """
        rect = fitz.Rect(block.bbox)
        text = sanitize(block.translation)
        size = (block.spans[0].size if block.spans else None) or 11.0
        while size >= self.min_font_size:
            rc = page.insert_textbox(rect, text, fontsize=size,
                                     fontname=FONT_NAME, fontfile=FONT_FILE, align=0)
            if rc >= 0:
                return size
            size -= 0.5
        page.insert_textbox(rect, text, fontsize=self.min_font_size,
                            fontname=FONT_NAME, fontfile=FONT_FILE, align=0)
        log.warning("overflow on page %s: %.20s...", block.page_no, block.translation)
        return self.min_font_size
