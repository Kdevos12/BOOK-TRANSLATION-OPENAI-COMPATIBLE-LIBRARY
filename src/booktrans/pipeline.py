"""Top-level orchestrator wiring every stage together."""

from __future__ import annotations

from .config import Config
from .render.base import Renderer


class TranslationPipeline:
    """End-to-end: PDF in, translated + stamped PDF out.

    Stages: extract -> classify -> glossary -> translate -> [review] -> render
    -> stamp. Construct from a :class:`~booktrans.config.Config`; call
    :meth:`run`.
    """

    def __init__(self, config: Config) -> None:
        raise NotImplementedError

    def run(self, pdf_path: str, output_path: str | None = None) -> str:
        """Translate ``pdf_path`` and return the path to the output PDF."""
        raise NotImplementedError

    def _select_renderer(self) -> Renderer:
        """Resolve ``config.renderer``: 'auto' -> overlay (FR) / reflow (DE)."""
        raise NotImplementedError
