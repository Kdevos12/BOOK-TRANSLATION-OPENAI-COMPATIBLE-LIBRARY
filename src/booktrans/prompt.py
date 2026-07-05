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


_LANG = {"en": "English", "fr": "French", "de": "German"}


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
    keep_technical_terms: bool = True    # keep established source-lang technical terms w/o standard target translation; gloss once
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
        s = self.style
        tgt = _LANG.get(self.target_lang, self.target_lang)
        src = _LANG.get(self.source_lang, self.source_lang)
        rules = [
            f"You are a professional book translator translating from {src} to {tgt}.",
            f"Register: {s.register}; audience: {s.audience}; formality: {s.formality}.",
        ]
        if s.preserve_voice:
            rules.append("Preserve the author's voice, tone and didactic rhythm.")
        if s.adapt_to_target_conventions:
            rules.append(f"Write idiomatic scholarly {tgt}; restructure sentences for "
                         f"the target language, do not transliterate source syntax.")
        if s.keep_idioms_natural:
            rules.append("Render idioms and metaphors by equivalence, never word-for-word.")
        if s.keep_entities_untranslated:
            rules.append("Keep proper names, cited work titles and product names untranslated.")
        if s.keep_technical_terms:
            rules.append(
                f"For established technical or domain-specific terms with no widely "
                f"accepted {tgt} equivalent, keep the original {src} term rather than "
                f"inventing a nonstandard translation; on its first occurrence you may "
                f"add a short parenthetical note in {tgt} suggesting a possible rendering.")
        rules += [
            "Never add or omit content.",
            "Keep any ⟦...⟧ placeholder tokens exactly as-is.",
            "Return ONLY the translation, with no comments or explanations.",
        ]
        if s.notes:
            rules.append(s.notes)
        return "\n".join(rules)

    def user_message(
        self,
        source_text: str,
        glossary: Glossary,
        context: BookContext,
    ) -> str:
        """Build the per-block message: glossary terms in play + context + text."""
        parts = []
        if context.summary:
            parts.append(f"[BOOK CONTEXT]\n{context.summary}")
        if context.current_chapter:
            parts.append(f"[CHAPTER]\n{context.current_chapter}")
        if context.prev_text:
            parts.append(f"[PRECEDING TEXT]\n{context.prev_text}")
        gloss = glossary.as_prompt(self.target_lang, source_text)
        if gloss:
            parts.append(f"[GLOSSARY — use these exactly]\n{gloss}")
        parts.append(f"[TEXT TO TRANSLATE]\n{source_text}")
        return "\n\n".join(parts)

    def build(
        self,
        source_text: str,
        glossary: Glossary,
        context: BookContext,
    ) -> list[dict]:
        """Return OpenAI-style ``[{role, content}, ...]`` messages."""
        msgs = [{"role": "system", "content": self.system_message()}]
        for src, tgt in self.examples:
            msgs.append({"role": "user", "content": f"[TEXT TO TRANSLATE]\n{src}"})
            msgs.append({"role": "assistant", "content": tgt})
        msgs.append({"role": "user",
                     "content": self.user_message(source_text, glossary, context)})
        return msgs
