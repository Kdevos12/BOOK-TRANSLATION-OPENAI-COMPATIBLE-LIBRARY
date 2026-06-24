"""Prompt construction and authorial-style control.

This module encodes the difference between *machine transcription* and a *good
book translation*. Even though LLMs excel at understanding context, a literal
prompt ("translate this") yields flat, source-shaped prose. The ``StyleProfile``
and ``PromptBuilder`` here steer the model toward register-appropriate,
voice-preserving, target-language-idiomatic output.

See the design doc, section "What makes a good book translation", for the full
rationale behind each rule.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .models import BookContext

if TYPE_CHECKING:
    from .glossary import Glossary


@dataclass
class StyleProfile:
    """Knobs that shape *how* the text is translated, not *what* it says.

    Injected into the system prompt. Defaults target academic textbook prose.
    """

    register: str = "academic"          # academic | technical | narrative | conversational
    audience: str = "university students"
    preserve_voice: bool = True         # mirror the author's tone, rhythm, didactic style
    adapt_to_target_conventions: bool = True  # write like a native scholar, not transliterated English
    formality: str = "formal"           # formal | neutral | informal (e.g. FR vouvoiement)
    keep_idioms_natural: bool = True     # render idioms/metaphors by equivalence, not word-for-word
    keep_entities_untranslated: bool = True  # author names, cited titles, product names
    notes: str = ""                      # free-form per-book guidance (series tone, etc.)


# Placeholder format for protected (non-translatable) spans — equations, code,
# citations, URLs. The classifier swaps these out before the LLM sees the text;
# the model is instructed to keep them verbatim; they are restored afterward.
PROTECT_TOKEN = "⟦{kind}{n}⟧"  # e.g. ⟦EQ1⟧, ⟦CODE2⟧


@dataclass
class PromptBuilder:
    """Turns a block + its surroundings into chat messages for the LLM.

    Separation of concerns:
      * **system** message = translator persona + invariant style/format rules
        (stable across the whole book → cache-friendly).
      * **user** message = glossary excerpt + sliding context + the block.
    """

    style: StyleProfile
    source_lang: str
    target_lang: str
    examples: list[tuple[str, str]] = field(default_factory=list)  # optional few-shot anchors

    def system_message(self) -> str:
        """Build the persona + invariant rules.

        Must encode: professional book translator into the target language;
        preserve authorial voice/register; adapt to target-language scholarly
        conventions (not transliterate); render idioms by equivalence; keep
        protected placeholders verbatim; never add/omit content; never explain;
        return only the translation.
        """
        raise NotImplementedError

    def user_message(
        self,
        source_text: str,
        glossary: Glossary,
        context: BookContext,
    ) -> str:
        """Build the per-block message: glossary terms in play + context + text."""
        raise NotImplementedError

    def build(
        self,
        source_text: str,
        glossary: Glossary,
        context: BookContext,
    ) -> list[dict]:
        """Return OpenAI-style ``[{role, content}, ...]`` messages."""
        raise NotImplementedError
