"""Reflow renderer: rebuild a clean PDF from translated blocks.

Does not reproduce the original pixel-for-pixel, but text flows naturally with
no overflow. Default for high-expansion targets like German (long compounds,
+30% length defeat font auto-shrink).
"""

from __future__ import annotations

import fitz

from ..models import Document
from .base import Renderer


class ReflowRenderer(Renderer):
    """Lay out translated blocks into a freshly generated PDF."""

    def render(self, original_pdf: str, document: Document, output_path: str) -> str:
        out = fitz.open()
        for page in document.pages:
            new = out.new_page(width=page.size[0], height=page.size[1])
            text = "\n\n".join(b.translation for b in page.blocks if b.translation)
            margin = 56
            rect = fitz.Rect(margin, margin, page.size[0] - margin, page.size[1] - margin)
            new.insert_textbox(rect, text, fontsize=11, fontname="helv")
        out.save(output_path)
        out.close()
        return output_path
