"""Reflow renderer: rebuild a clean PDF from translated blocks.

Does not reproduce the original pixel-for-pixel, but text flows naturally with
no overflow. Default for high-expansion targets like German (long compounds,
+30% length defeat font auto-shrink).
"""

from __future__ import annotations

from ..models import Document
from .base import Renderer


class ReflowRenderer(Renderer):
    """Lay out translated blocks into a freshly generated PDF."""

    def render(self, original_pdf: str, document: Document, output_path: str) -> str:
        raise NotImplementedError
