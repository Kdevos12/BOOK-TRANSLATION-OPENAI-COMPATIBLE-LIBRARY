from booktrans.prompt import PromptBuilder, StyleProfile
from booktrans.glossary import Glossary
from booktrans.models import GlossaryEntry, BookContext


def _pb():
    return PromptBuilder(StyleProfile(), source_lang="en", target_lang="fr")


def test_system_message_mentions_target_language_and_rules():
    sys = _pb().system_message()
    assert "French" in sys or "fr" in sys
    assert "only" in sys.lower()           # output discipline
    assert "⟦" in sys                       # placeholder rule


def test_user_message_includes_glossary_and_text():
    g = Glossary([GlossaryEntry("gradient", {"fr": "gradient"})])
    msg = _pb().user_message("The gradient.", g, BookContext(summary="ML book"))
    assert "gradient -> gradient" in msg
    assert "The gradient." in msg
    assert "ML book" in msg


def test_build_returns_system_then_user():
    msgs = _pb().build("Hi.", Glossary([]), BookContext())
    assert msgs[0]["role"] == "system"
    assert msgs[-1]["role"] == "user"
