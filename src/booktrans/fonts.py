"""Resolve a Unicode TrueType font for PDF text insertion.

PyMuPDF's base-14 fonts (e.g. "helv") only encode Latin-1, so any character a
translation emits outside that range — curly quotes, em-dash, ligatures (œ, fi),
many accented forms — renders as a literal '?'. We embed a system Unicode TTF
instead, falling back to "helv" only when none is found.

Override with $BOOKTRANS_FONT=/path/to/font.ttf. Resolved at import time, so set
it before the renderers are imported (run_local.py / the pipeline do this lazily).
"""
from __future__ import annotations

import os
import unicodedata

_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
]


def unicode_font() -> tuple[str, str | None]:
    """Return ``(fontname, fontfile)`` to pass to ``insert_textbox``.

    Honors ``$BOOKTRANS_FONT`` first, then common system TTFs. Falls back to
    ``("helv", None)`` (base-14, Latin-1 only) if nothing usable is found.
    """
    override = os.environ.get("BOOKTRANS_FONT")
    for path in ([override, *_CANDIDATES] if override else _CANDIDATES):
        if path and os.path.exists(path):
            return "booktrans", path
    return "helv", None


# Resolved once; `fontfile=None` is valid for the base-14 "helv" fallback.
FONT_NAME, FONT_FILE = unicode_font()


def _load_coverage(path: str | None) -> set[int] | None:
    """Codepoints the chosen font can render, or None if it can't be determined."""
    if not path:
        return None
    try:
        from fontTools.ttLib import TTFont
    except Exception:  # fontTools not installed — skip coverage-based sanitizing
        return None
    try:
        cov: set[int] = set()
        for table in TTFont(path)["cmap"].tables:
            cov.update(table.cmap)
        return cov or None
    except Exception:  # pragma: no cover - unreadable/odd font
        return None


_COVERAGE = _load_coverage(FONT_FILE)


def sanitize(text: str) -> str:
    """Make ``text`` renderable: fold/drop codepoints the font has no glyph for.

    Defends against a flaky LLM that emits stylized or junk Unicode (math-italic
    letters, ligatures, zero-width marks) which would otherwise render as blanks.
    Renderable characters are kept verbatim (accents, «», superscripts stay); each
    unrenderable one is compatibility-decomposed to its closest renderable form,
    and dropped only if nothing renderable remains. No-op if coverage is unknown.
    """
    text = unicodedata.normalize("NFC", text)
    if _COVERAGE is None:
        return text
    out = []
    for ch in text:
        if ord(ch) in _COVERAGE or ch in "\n\t":
            out.append(ch)
            continue
        decomposed = unicodedata.normalize("NFKD", ch)
        out.append("".join(c for c in decomposed
                           if ord(c) in _COVERAGE or c in "\n\t"))
    return "".join(out)
