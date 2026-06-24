"""Deterministic target-language typographic normalization.

Cheaper and more reliable than asking the LLM to remember locale typography.
Applied to each translation AFTER the LLM returns it.

Examples of what "looks native" requires:
  * French: « guillemets » with non-breaking spaces, NBSP before ; : ! ? »,
    decimal comma, thin space as thousands separator.
  * German: „Anführungszeichen", decimal comma, different quote nesting.
"""

from __future__ import annotations


class Typographer:
    """Per-locale post-processor for translated text."""

    def __init__(self, target_lang: str) -> None:
        raise NotImplementedError

    def normalize(self, text: str) -> str:
        """Apply target-language quotes, spacing, and number conventions."""
        raise NotImplementedError
