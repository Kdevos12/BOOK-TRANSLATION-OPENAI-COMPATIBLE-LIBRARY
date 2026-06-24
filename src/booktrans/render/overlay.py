"""In-place overlay renderer: mask original text, draw translation at same bbox.

Visually faithful (keeps images/layout exact) but fragile under text expansion.
Default for French. Handles the +20% expansion by shrinking the font until the
translated text fits the original box.
"""

from __future__ import annotations

from ..models import Block, Document
from .base import Renderer


class OverlayRenderer(Renderer):
    """Redaction + ``insert_textbox`` + font auto-shrink."""

    def __init__(self, min_font_size: float = 5.0) -> None:
        raise NotImplementedError

    def render(self, original_pdf: str, document: Document, output_path: str) -> str:
        raise NotImplementedError

    def _redact_original(self, page, block: Block) -> None:
        """Cover the source text (redaction annotation) without disturbing images."""
        raise NotImplementedError

    def _fit_text(self, page, block: Block) -> float:
        """Insert ``block.translation`` into ``block.bbox``, shrinking font on overflow.

        PyMuPDF's ``insert_textbox`` returns a negative value when text doesn't
        fit; loop reducing the size down to ``min_font_size``, then log a warning
        rather than clipping silently. Returns the size actually used.
        """
        raise NotImplementedError
