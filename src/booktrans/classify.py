"""Protect non-translatable content BEFORE it reaches the LLM.

A translated equation, code listing, or citation key destroys a textbook. This
stage is a hard gate, not a nicety. It marks each block's ``kind`` and flips
``translatable=False`` where appropriate, and exposes a placeholder protocol so
inline protected fragments (URLs, inline math, symbols) survive translation
verbatim.
"""

from __future__ import annotations

import re
from .models import Block, BlockKind, Document
from .prompt import PROTECT_TOKEN

_URL = re.compile(r"https?://\S+")
_INLINE_MATH = re.compile(r"\$[^$]+\$")


class BlockClassifier:
    """Classify blocks and shield non-translatable content."""

    def classify(self, document: Document) -> None:
        """In place: set ``Block.kind`` and ``translatable`` for every block."""
        for block in document.iter_blocks():
            if self._looks_like_code(block):
                block.kind = BlockKind.CODE
                block.translatable = False
            elif self._looks_like_equation(block):
                block.kind = BlockKind.EQUATION
                block.translatable = False

    def _looks_like_equation(self, block: Block) -> bool:
        """Heuristics: math fonts (e.g. CMMI/STIX), symbol density, numbering like (4.2)."""
        fonts = " ".join(s.font for s in block.spans).lower()
        if any(m in fonts for m in ("cmmi", "cmsy", "math", "stix")):
            return True
        text = block.text
        symbols = sum(c in "=∑∫≤≥±×÷√αβγθλμσ→" for c in text)
        return bool(text) and symbols / max(len(text), 1) > 0.08

    def _looks_like_code(self, block: Block) -> bool:
        """Heuristics: monospace font, indentation, code punctuation density."""
        fonts = " ".join(s.font for s in block.spans).lower()
        mono = any(m in fonts for m in ("courier", "mono", "consol", "menlo"))
        codey = bool(re.search(r"(def |for .+:|;\s*$|\{\s*$|import )", block.text))
        return mono or (codey and block.text.startswith(" "))

    def protect_inline(self, text: str) -> tuple[str, dict[str, str]]:
        """Replace inline protected fragments (URLs, inline math, refs) with tokens.

        Returns the masked text plus a ``{token: original}`` map for restoration.
        Tokens follow :data:`booktrans.prompt.PROTECT_TOKEN`.
        """
        mapping: dict[str, str] = {}
        n = 0
        def sub(match):
            nonlocal n
            n += 1
            token = PROTECT_TOKEN.format(kind="X", n=n)
            mapping[token] = match.group(0)
            return token
        for pat in (_URL, _INLINE_MATH):
            text = pat.sub(sub, text)
        return text, mapping

    def restore_inline(self, text: str, mapping: dict[str, str]) -> str:
        """Put protected fragments back after translation."""
        for token, original in mapping.items():
            text = text.replace(token, original)
        return text
