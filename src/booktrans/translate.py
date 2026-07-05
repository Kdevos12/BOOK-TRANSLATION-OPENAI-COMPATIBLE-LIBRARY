"""The translation loop — orchestrates one block at a time.

Per translatable block:
  1. mask inline protected fragments (classifier)
  2. check the cache
  3. build prompt (style/persona + glossary excerpt + hybrid context + block)
  4. call the LLM
  5. restore protected fragments, normalize typography
  6. enforce locked glossary terms
  7. store on the block and in the cache, slide the context window
"""

from __future__ import annotations

import hashlib
import logging

from .cache import TranslationCache
from .classify import BlockClassifier
from .context import ContextManager
from .glossary import Glossary
from .llm import LLMClient
from .models import Document
from .prompt import PromptBuilder
from .typography import Typographer

try:  # ponytail: optional dep — progress bar if installed, plain loop otherwise
    from tqdm import tqdm
except ImportError:  # pragma: no cover
    def tqdm(it, **kw):
        return it

log = logging.getLogger(__name__)


class Translator:
    """Drives translation over a whole :class:`~booktrans.models.Document`."""

    def __init__(
        self,
        llm: LLMClient,
        prompt: PromptBuilder,
        glossary: Glossary,
        context: ContextManager,
        cache: TranslationCache,
        classifier: BlockClassifier,
        typographer: Typographer,
    ) -> None:
        self.llm = llm
        self.prompt = prompt
        self.glossary = glossary
        self.context = context
        self.cache = cache
        self.classifier = classifier
        self.typographer = typographer
        self._style_hash = hashlib.sha256(
            self.prompt.system_message().encode("utf-8")).hexdigest()[:16]

    def translate(self, document: Document) -> Document:
        """Fill ``Block.translation`` for every translatable block, in place."""
        target = self.prompt.target_lang
        blocks = [b for b in document.iter_blocks() if b.translatable]
        for block in tqdm(blocks, desc="Translating", unit="block"):
            block.translation = self._translate_block(block, target)
            self.context.record(block)
        return document

    def _translate_block(self, block, target_lang: str) -> str:
        """Single-block path: mask -> cache -> prompt -> LLM -> restore -> normalize -> enforce."""
        source = block.text
        key = self.cache.key(source, target_lang, self.llm.model, self._style_hash)
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        masked, mapping = self.classifier.protect_inline(source)
        messages = self.prompt.build(masked, self.glossary,
                                     self.context.window_for(block))
        out = self.llm.complete(messages)
        # Normalize BEFORE restoring protected spans: typography (e.g. FR NBSP
        # before ':') must not touch restored URLs/equations. Tokens are inert.
        out = self.typographer.normalize(out)
        out = self.classifier.restore_inline(out, mapping)
        missing = self.glossary.check_usage(source, out, target_lang)
        if missing:
            log.warning("glossary terms missing in translation: %s", missing)
        self.cache.put(key, out)
        return out
