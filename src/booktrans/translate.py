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

from .cache import TranslationCache
from .classify import BlockClassifier
from .context import ContextManager
from .glossary import Glossary
from .llm import LLMClient
from .models import Document
from .prompt import PromptBuilder
from .typography import Typographer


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
        raise NotImplementedError

    def translate(self, document: Document) -> Document:
        """Fill ``Block.translation`` for every translatable block, in place."""
        raise NotImplementedError

    def _translate_block(self, block, target_lang: str) -> str:
        """Single-block path: mask -> cache -> prompt -> LLM -> restore -> normalize -> enforce."""
        raise NotImplementedError
