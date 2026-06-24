"""Renderer strategy interface — the seam isolating the fragile recomposition."""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import Document


class Renderer(ABC):
    """Recompose a translated ``Document`` back into a PDF, non-destructively."""

    @abstractmethod
    def render(self, original_pdf: str, document: Document, output_path: str) -> str:
        """Write the translated PDF to ``output_path`` and return it.

        The original file is never modified; work happens on a copy.
        """
        ...
