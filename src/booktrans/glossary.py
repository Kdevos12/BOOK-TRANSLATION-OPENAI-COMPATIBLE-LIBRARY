"""Terminology glossary: build, persist, inject, enforce.

Consistency of terminology is the single biggest quality lever in academic
translation. The glossary is multi-language from day one so German reuses the
same extracted terms.

Workflow is auto + override, NON-blocking: the builder proposes translations and
writes ``glossary.json``; a human may edit it, but the pipeline does not stall.
"""

from __future__ import annotations

import json
from dataclasses import asdict

from .llm import LLMClient
from .models import Document, GlossaryEntry


class Glossary:
    """A collection of :class:`~booktrans.models.GlossaryEntry`, with logic."""

    def __init__(self, entries: list[GlossaryEntry] | None = None) -> None:
        self.entries = entries or []
        self._by_source = {e.source.lower(): e for e in self.entries}

    def lookup(self, source: str) -> GlossaryEntry | None:
        return self._by_source.get(source.lower())

    def as_prompt(self, target_lang: str, source_text: str | None = None) -> str:
        """Render the relevant terms for prompt injection.

        If ``source_text`` is given, return only entries that actually appear in
        it (keeps the prompt small on large glossaries).
        """
        lines = []
        for e in self.entries:
            tgt = e.targets.get(target_lang)
            if not tgt:
                continue
            if source_text and e.source.lower() not in source_text.lower():
                continue
            lines.append(f"- {e.source} -> {tgt}")
        return "\n".join(lines)

    def check_usage(self, source_text: str, translation: str, target_lang: str) -> list[str]:
        """Return locked terms whose mandated target form is missing from ``translation``."""
        missing = []
        for e in self.entries:
            if not e.locked:
                continue
            tgt = e.targets.get(target_lang)
            if not tgt:
                continue
            if e.source.lower() in source_text.lower() and tgt.lower() not in translation.lower():
                missing.append(e.source)
        return missing

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump([asdict(e) for e in self.entries], fh, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: str) -> "Glossary":
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return cls([GlossaryEntry(**d) for d in data])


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
