from booktrans.review import BackTranslationReviewer, NullReviewer
from tests.conftest import make_block


class _FakeLLM:
    def __init__(self, text): self._t = text
    def complete(self, messages, temperature=0.2): return self._t


def test_null_reviewer_returns_empty():
    assert NullReviewer().check(make_block("x"), "fr") == []


def test_back_translation_flags_drift():
    b = make_block("The cat sat."); b.translation = "Le chien dort."
    issues = BackTranslationReviewer(_FakeLLM("The dog sleeps.")).check(b, "fr")
    assert issues and issues[0].kind == "mistranslation"


def test_no_translation_no_issue():
    assert BackTranslationReviewer(_FakeLLM("x")).check(make_block("y"), "fr") == []
