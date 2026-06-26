"""Top-level orchestrator wiring every stage together."""

from __future__ import annotations

import logging
import os
from .config import Config
from .render.base import Renderer
from .render.overlay import OverlayRenderer
from .render.reflow import ReflowRenderer

log = logging.getLogger(__name__)


class TranslationPipeline:
    """End-to-end: PDF in, translated + stamped PDF out.

    Stages: extract -> classify -> glossary -> translate -> review -> render
    -> stamp. The review stage is a no-op (``NullReviewer``) unless
    ``config.qa`` is set. Construct from a :class:`~booktrans.config.Config`;
    call :meth:`run`.
    """

    def __init__(self, config: Config) -> None:
        self.config = config

    def run(self, pdf_path: str, output_path: str | None = None) -> str:
        """Translate ``pdf_path`` and return the path to the output PDF."""
        from .llm import LLMClient
        from .extract import Extractor
        from .classify import BlockClassifier
        from .glossary import Glossary, GlossaryBuilder
        from .context import ContextManager
        from .cache import TranslationCache
        from .prompt import PromptBuilder
        from .typography import Typographer
        from .translate import Translator
        from .review import BackTranslationReviewer, NullReviewer
        from .stamp import CoverStamper

        cfg = self.config
        output_path = output_path or self._default_output(pdf_path)
        llm = LLMClient(cfg.model, cfg.base_url, cfg.api_key)

        doc = Extractor().extract(pdf_path)
        BlockClassifier().classify(doc)

        if os.path.exists(cfg.glossary_path):
            glossary = Glossary.load(cfg.glossary_path)
        else:
            glossary = GlossaryBuilder(llm).build(doc, cfg.target_lang)
            glossary.save(cfg.glossary_path)

        # Document-granularity "chapter": no chapter detection exists yet
        # (Extractor._detect_headers_footers is a reserved stub), so the
        # whole document is treated as one chapter for context purposes.
        context = ContextManager(llm, cfg.context_paragraphs)
        self._build_context(context, doc)

        prompt = PromptBuilder(cfg.style, cfg.source_lang, cfg.target_lang)
        translator = Translator(
            llm, prompt, glossary, context,
            TranslationCache(cfg.cache_path), BlockClassifier(),
            Typographer(cfg.target_lang),
        )
        translator.translate(doc)

        reviewer = BackTranslationReviewer(llm) if cfg.qa else NullReviewer()
        self._run_qa(reviewer, doc, cfg.target_lang)

        self._select_renderer().render(pdf_path, doc, output_path)
        CoverStamper(cfg.repo_url, cfg.target_lang).stamp(output_path)
        return output_path

    @staticmethod
    def _build_context(context, doc) -> None:
        """Anchor ``context`` to the document's chapter (one chapter == one doc)."""
        context.begin_chapter(
            doc, "\n".join(b.text for b in doc.iter_blocks())[:2000]
        )

    @staticmethod
    def _run_qa(reviewer, doc, target_lang: str) -> None:
        """Run ``reviewer`` over every translatable block, logging any issues."""
        for block in doc.iter_blocks():
            if not block.translatable:
                continue
            for issue in reviewer.check(block, target_lang):
                log.warning("QA issue [%s] page %s: %s",
                            issue.kind, block.page_no, issue.detail)

    def _select_renderer(self) -> Renderer:
        """Resolve ``config.renderer``: 'auto' -> overlay (FR) / reflow (DE)."""
        choice = self.config.renderer
        if choice == "overlay":
            return OverlayRenderer()
        if choice == "reflow":
            return ReflowRenderer()
        return ReflowRenderer() if self.config.target_lang == "de" else OverlayRenderer()

    @staticmethod
    def _default_output(pdf_path: str) -> str:
        base, ext = os.path.splitext(pdf_path)
        return f"{base}_translated{ext}"
