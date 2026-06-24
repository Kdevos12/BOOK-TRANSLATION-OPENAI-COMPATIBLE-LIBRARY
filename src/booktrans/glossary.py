"""Terminology glossary: build, persist, inject, enforce.

Consistency of terminology is the single biggest quality lever in academic
translation. The glossary is multi-language from day one so German reuses the
same extracted terms.

Workflow is auto + override, NON-blocking: the builder proposes translations and
writes ``glossary.json``; a human may edit it, but the pipeline does not stall.
"""

from __future__ import annotations

from .llm import LLMClient
from .models import Document, GlossaryEntry


class Glossary:
    """A collection of :class:`~booktrans.models.GlossaryEntry`, with logic."""

    def __init__(self, entries: list[GlossaryEntry] | None = None) -> None:
        raise NotImplementedError

    def lookup(self, source: str) -> GlossaryEntry | None:
        raise NotImplementedError

    def as_prompt(self, target_lang: str, source_text: str | None = None) -> str:
        """Render the relevant terms for prompt injection.

        If ``source_text`` is given, return only entries that actually appear in
        it (keeps the prompt small on large glossaries).
        """
        raise NotImplementedError

    def check_usage(self, source_text: str, translation: str, target_lang: str) -> list[str]:
        """Return locked terms whose mandated target form is missing from ``translation``."""
        raise NotImplementedError

    def save(self, path: str) -> None:
        raise NotImplementedError

    @classmethod
    def load(cls, path: str) -> "Glossary":
        raise NotImplementedError


class GlossaryBuilder:
    """Extract key terms from the whole book and propose translations."""

    def __init__(self, llm: LLMClient) -> None:
        raise NotImplementedError

    def build(self, document: Document, target_lang: str) -> Glossary:
        """Scan all blocks, extract terms, propose ``target_lang`` translations."""
        raise NotImplementedError

    def _extract_terms(self, document: Document) -> list[tuple[str, int]]:
        """Candidate terms + frequency. LLM by default; TF-IDF/KeyBERT fallback (extra)."""
        raise NotImplementedError
