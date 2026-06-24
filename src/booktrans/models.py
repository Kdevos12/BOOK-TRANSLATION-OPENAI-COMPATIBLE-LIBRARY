"""Shared data model — pure dataclasses, no logic.

Every pipeline stage reads/writes these structures, so each stage can be tested
in isolation against a hand-built ``Document`` (no real PDF required).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

# (x0, y0, x1, y1) in PDF points, top-left origin as used by PyMuPDF.
BBox = tuple[float, float, float, float]
RGB = tuple[float, float, float]


class BlockKind(str, Enum):
    """What a block is, which decides whether and how it gets translated."""

    BODY = "body"
    HEADING = "heading"
    HEADER_FOOTER = "header_footer"
    CAPTION = "caption"
    EQUATION = "equation"
    CODE = "code"
    CITATION = "citation"


@dataclass
class Span:
    """A run of text sharing one style, as emitted by PyMuPDF's dict extractor."""

    text: str
    bbox: BBox
    font: str
    size: float
    color: RGB = (0.0, 0.0, 0.0)
    flags: int = 0  # bold/italic/etc. bitfield from PyMuPDF


@dataclass
class Block:
    """A paragraph — the unit of translation."""

    spans: list[Span]
    bbox: BBox
    page_no: int
    kind: BlockKind = BlockKind.BODY
    translatable: bool = True
    translation: str | None = None

    @property
    def text(self) -> str:
        """Concatenated source text of the block."""
        return "".join(s.text for s in self.spans)


@dataclass
class Page:
    number: int
    size: tuple[float, float]  # (width, height) in points
    blocks: list[Block] = field(default_factory=list)


@dataclass
class Document:
    """In-memory representation of a whole PDF book."""

    path: str
    pages: list[Page] = field(default_factory=list)
    meta: dict = field(default_factory=dict)  # detected_lang, title, chapter map

    def iter_blocks(self):
        """Yield every block across all pages in reading order."""
        for page in self.pages:
            yield from page.blocks


@dataclass
class GlossaryEntry:
    """One terminology term with per-target-language translations."""

    source: str
    targets: dict[str, str] = field(default_factory=dict)  # {"fr": ..., "de": ...}
    note: str = ""
    frequency: int = 0
    locked: bool = False  # if True, translation MUST use this exact target


@dataclass
class BookContext:
    """Hybrid translation context: cheap global summary + raw local window."""

    summary: str = ""  # per-chapter summary (1 LLM call per chapter)
    current_chapter: str = ""
    prev_text: str = ""  # last-N raw paragraphs (no extra LLM call)
