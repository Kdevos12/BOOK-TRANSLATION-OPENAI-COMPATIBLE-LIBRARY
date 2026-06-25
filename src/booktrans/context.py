"""Hybrid context: cheap global summary + raw local window.

Balances precision against cost (the user's explicit ask): keep the last N raw
paragraphs for local flow (zero extra LLM calls) and one summary *per chapter*
(one call per chapter, not per page) for global coherence.
"""

from __future__ import annotations

from .models import Block, BookContext


class ContextManager:
    """Maintains a rolling :class:`~booktrans.models.BookContext`."""

    def __init__(self, llm, n_paragraphs: int = 3) -> None:
        self.llm = llm
        self.n = n_paragraphs
        self._summary = ""
        self._chapter = ""
        self._recent: list[str] = []

    def begin_chapter(self, document, chapter: str) -> None:
        """Compute (once) the chapter summary that anchors global context."""
        self._chapter = chapter
        self._recent = []
        messages = [
            {
                "role": "system",
                "content": "Summarize the chapter's topic in 2 sentences "
                "to guide a translator. Reply with the summary only.",
            },
            {"role": "user", "content": chapter},
        ]
        self._summary = self.llm.complete(messages)

    def window_for(self, block: Block) -> BookContext:
        """Return the context to inject for ``block``: summary + last-N paragraphs."""
        return BookContext(
            summary=self._summary,
            current_chapter=self._chapter,
            prev_text="\n".join(self._recent),
        )

    def record(self, block: Block) -> None:
        """Slide the raw window forward after a block is translated."""
        self._recent.append(block.text)
        self._recent = self._recent[-self.n :]
