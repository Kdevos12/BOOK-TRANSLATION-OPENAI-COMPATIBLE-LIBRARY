from booktrans.context import ContextManager
from tests.conftest import make_block


class _FakeLLM:
    def __init__(self):
        self.calls = 0

    def complete(self, messages, temperature=0.2):
        self.calls += 1
        return "SUMMARY"


def test_summary_computed_once_per_chapter():
    llm = _FakeLLM()
    cm = ContextManager(llm, n_paragraphs=2)
    cm.begin_chapter(None, "Ch1")
    assert llm.calls == 1
    assert cm.window_for(make_block("x")).summary == "SUMMARY"


def test_window_holds_last_n_paragraphs():
    cm = ContextManager(_FakeLLM(), n_paragraphs=2)
    cm.begin_chapter(None, "Ch1")
    for t in ["A", "B", "C"]:
        cm.record(make_block(t))
    ctx = cm.window_for(make_block("D"))
    assert "A" not in ctx.prev_text and "B" in ctx.prev_text and "C" in ctx.prev_text
