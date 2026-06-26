"""Optional QA pass over translations. Off by default (costs LLM calls).

The interface is wired into the pipeline so enabling QA later needs no
re-architecture. ``NullReviewer`` is the default and makes zero calls.
"""

from __future__ import annotations

import difflib
from abc import ABC, abstractmethod
from dataclasses import dataclass

from .llm import LLMClient
from .models import Block


@dataclass
class Issue:
    """A flagged problem in a translation."""

    block: Block
    kind: str       # e.g. "mistranslation" | "omission" | "term_violation" | "register"
    detail: str
    severity: str = "warning"


class Reviewer(ABC):
    """Check a translated block; return zero or more issues."""

    @abstractmethod
    def check(self, block: Block, target_lang: str) -> list[Issue]:
        ...


class NullReviewer(Reviewer):
    """Default: no-op, zero LLM calls."""

    def check(self, block: Block, target_lang: str) -> list[Issue]:
        return []


class BackTranslationReviewer(Reviewer):
    """Translate back to the source language and flag semantic drift (LLM-based)."""

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    def check(self, block: Block, target_lang: str) -> list[Issue]:
        if not block.translation:
            return []
        back = self.llm.complete([
            {"role": "system", "content": "Translate to English. Reply only with the translation."},
            {"role": "user", "content": block.translation},
        ])
        ratio = difflib.SequenceMatcher(None, block.text.lower(), back.lower()).ratio()
        if ratio <= 0.52:
            return [Issue(block=block, kind="mistranslation",
                          detail=f"back-translation diverges (ratio={ratio:.2f}): {back!r}")]
        return []
