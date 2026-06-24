"""Protect non-translatable content BEFORE it reaches the LLM.

A translated equation, code listing, or citation key destroys a textbook. This
stage is a hard gate, not a nicety. It marks each block's ``kind`` and flips
``translatable=False`` where appropriate, and exposes a placeholder protocol so
inline protected fragments (URLs, inline math, symbols) survive translation
verbatim.
"""

from __future__ import annotations

from .models import Block, Document


class BlockClassifier:
    """Classify blocks and shield non-translatable content."""

    def classify(self, document: Document) -> None:
        """In place: set ``Block.kind`` and ``translatable`` for every block."""
        raise NotImplementedError

    def _looks_like_equation(self, block: Block) -> bool:
        """Heuristics: math fonts (e.g. CMMI/STIX), symbol density, numbering like (4.2)."""
        raise NotImplementedError

    def _looks_like_code(self, block: Block) -> bool:
        """Heuristics: monospace font, indentation, code punctuation density."""
        raise NotImplementedError

    def protect_inline(self, text: str) -> tuple[str, dict[str, str]]:
        """Replace inline protected fragments (URLs, inline math, refs) with tokens.

        Returns the masked text plus a ``{token: original}`` map for restoration.
        Tokens follow :data:`booktrans.prompt.PROTECT_TOKEN`.
        """
        raise NotImplementedError

    def restore_inline(self, text: str, mapping: dict[str, str]) -> str:
        """Put protected fragments back after translation."""
        raise NotImplementedError
