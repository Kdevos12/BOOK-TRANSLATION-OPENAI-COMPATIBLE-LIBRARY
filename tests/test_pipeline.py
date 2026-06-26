from booktrans.config import Config
from booktrans.context import ContextManager
from booktrans.pipeline import TranslationPipeline
from booktrans.render.overlay import OverlayRenderer
from booktrans.render.reflow import ReflowRenderer
from booktrans.review import BackTranslationReviewer, NullReviewer
from tests.conftest import make_block
from booktrans.models import Document, Page

def test_auto_selects_overlay_for_french():
    p = TranslationPipeline(Config(target_lang="fr", renderer="auto"))
    assert isinstance(p._select_renderer(), OverlayRenderer)

def test_auto_selects_reflow_for_german():
    p = TranslationPipeline(Config(target_lang="de", renderer="auto"))
    assert isinstance(p._select_renderer(), ReflowRenderer)

def test_explicit_renderer_is_honored():
    p = TranslationPipeline(Config(target_lang="fr", renderer="reflow"))
    assert isinstance(p._select_renderer(), ReflowRenderer)


class _FakeLLM:
    def __init__(self, text="SUMMARY"):
        self.calls = 0
        self._t = text

    def complete(self, messages, temperature=0.2):
        self.calls += 1
        return self._t


def test_build_context_calls_begin_chapter_once_with_doc_text():
    doc = Document(path="x", pages=[Page(0, (1, 1), [make_block("Hello world.")])])
    llm = _FakeLLM()
    context = ContextManager(llm, n_paragraphs=2)
    TranslationPipeline._build_context(context, doc)
    assert llm.calls == 1
    assert context.window_for(make_block("y")).summary == "SUMMARY"
    assert context._chapter == "Hello world."


def test_run_qa_logs_issue_from_reviewer(caplog):
    doc = Document(path="x", pages=[Page(0, (1, 1), [make_block("The cat sat.")])])
    doc.pages[0].blocks[0].translation = "Le chien dort."
    reviewer = BackTranslationReviewer(_FakeLLM("The dog sleeps."))
    with caplog.at_level("WARNING"):
        TranslationPipeline._run_qa(reviewer, doc, "fr")
    assert any("QA issue" in r.message for r in caplog.records)
    assert any("mistranslation" in r.message for r in caplog.records)


def test_run_qa_is_noop_with_null_reviewer(caplog):
    doc = Document(path="x", pages=[Page(0, (1, 1), [make_block("The cat sat.")])])
    doc.pages[0].blocks[0].translation = "Le chien dort."
    with caplog.at_level("WARNING"):
        TranslationPipeline._run_qa(NullReviewer(), doc, "fr")
    assert not any("QA issue" in r.message for r in caplog.records)


def test_run_qa_skips_untranslatable_blocks():
    doc = Document(path="x", pages=[Page(0, (1, 1), [make_block("code()")])])
    doc.pages[0].blocks[0].translatable = False
    llm = _FakeLLM("anything")
    TranslationPipeline._run_qa(BackTranslationReviewer(llm), doc, "fr")
    assert llm.calls == 0
