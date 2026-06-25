from booktrans.translate import Translator
from booktrans.prompt import PromptBuilder, StyleProfile
from booktrans.glossary import Glossary
from booktrans.context import ContextManager
from booktrans.cache import TranslationCache
from booktrans.classify import BlockClassifier
from booktrans.typography import Typographer
from booktrans.models import Document, Page, BlockKind
from tests.conftest import make_block


class _FakeLLM:
    def __init__(self, mapping): self.mapping = mapping; self.calls = 0; self.model = "fake-model"
    def complete(self, messages, temperature=0.2):
        self.calls += 1
        text = messages[-1]["content"]
        for k, v in self.mapping.items():
            if k in text: return v
        return "??"


def _translator(llm):
    pb = PromptBuilder(StyleProfile(), "en", "fr")
    return Translator(llm, pb, Glossary([]), ContextManager(_FakeLLM({})),
                      TranslationCache(":memory:"), BlockClassifier(), Typographer("fr"))


def test_translates_body_skips_code():
    doc = Document(path="x", pages=[Page(0, (1,1), [
        make_block("Hello."), make_block("for i in x:", kind=BlockKind.CODE),
    ])])
    doc.pages[0].blocks[1].translatable = False
    llm = _FakeLLM({"Hello.": "Bonjour."})
    _translator(llm).translate(doc)
    assert doc.pages[0].blocks[0].translation == "Bonjour."
    assert doc.pages[0].blocks[1].translation is None


def test_cache_prevents_second_llm_call():
    doc = Document(path="x", pages=[Page(0, (1,1), [make_block("Hello."), make_block("Hello.")])])
    llm = _FakeLLM({"Hello.": "Bonjour."})
    _translator(llm).translate(doc)
    assert llm.calls == 1  # second identical block served from cache
