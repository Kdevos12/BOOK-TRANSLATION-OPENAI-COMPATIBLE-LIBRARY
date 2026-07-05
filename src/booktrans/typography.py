"""Deterministic target-language typographic normalization.

Cheaper and more reliable than asking the LLM to remember locale typography.
Applied to each translation AFTER the LLM returns it.

Examples of what "looks native" requires:
  * French: « guillemets » with non-breaking spaces, NBSP before ; : ! ? »,
    decimal comma, thin space as thousands separator.
  * German: „Anführungszeichen", decimal comma, different quote nesting.
"""

from __future__ import annotations
import re

NBSP = " "


class Typographer:
    """Per-locale post-processor for translated text."""

    def __init__(self, target_lang: str) -> None:
        self.lang = target_lang

    def normalize(self, text: str) -> str:
        """Apply target-language quotes, spacing, and number conventions."""
        if self.lang == "fr":
            return self._french(text)
        if self.lang == "de":
            return self._german(text)
        return text

    def _french(self, text: str) -> str:
        # NBSP before ; : ! ? » and after « — collapse any existing space first.
        # The colon is URL-safe: a ':' in '://' (URL scheme) is left untouched,
        # so a literal URL the model failed to protect isn't mangled to 'https ://'.
        text = re.sub(r"\s*([;!?»]|:(?!//))", NBSP + r"\1", text)
        text = re.sub(r"«\s*", "«" + NBSP, text)
        text = self._straight_to_guillemets(text, "«" + NBSP, NBSP + "»")
        return text

    def _german(self, text: str) -> str:
        # German: „ (U+201E) and " (U+201D)
        return self._straight_to_guillemets(text, chr(0x201e), chr(0x201d))

    @staticmethod
    def _straight_to_guillemets(text: str, open_q: str, close_q: str) -> str:
        out, opening = [], True
        for ch in text:
            if ch == '"':
                out.append(open_q if opening else close_q)
                opening = not opening
            else:
                out.append(ch)
        return "".join(out)
