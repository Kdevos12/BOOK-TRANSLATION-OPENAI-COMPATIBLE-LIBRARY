"""Hybrid context: cheap global summary + raw local window.

Balances precision against cost (the user's explicit ask): keep the last N raw
paragraphs for local flow (zero extra LLM calls) and one summary *per chapter*
(one call per chapter, not per page) for global coherence.
"""

from __future__ import annotations

from .llm import LLMClient
from .models import Block, BookContext, Document


class ContextManager:
    """Maintains a rolling :class:`~booktrans.models.BookContext`."""

    def __init__(self, llm: LLMClient, n_paragraphs: int = 3) -> None:
        raise NotImplementedError

    def begin_chapter(self, document: Document, chapter: str) -> None:
        """Compute (once) the chapter summary that anchors global context."""
        raise NotImplementedError

    def window_for(self, block: Block) -> BookContext:
        """Return the context to inject for ``block``: summary + last-N paragraphs."""
        raise NotImplementedError

    def record(self, block: Block) -> None:
        """Slide the raw window forward after a block is translated."""
        raise NotImplementedError
