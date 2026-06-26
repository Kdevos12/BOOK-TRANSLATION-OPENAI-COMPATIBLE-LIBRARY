import json
from booktrans.glossary import GlossaryBuilder
from booktrans.models import Document, Page
from tests.conftest import make_block


class _FakeLLM:
    def __init__(self, text):
        self._text = text

    def complete(self, messages, temperature=0.2):
        return self._text


def test_build_parses_llm_json_into_glossary():
    payload = json.dumps([{"source": "gradient descent", "target": "descente de gradient"}])
    doc = Document(path="x", pages=[Page(0, (1, 1), [make_block("gradient descent text")])])
    g = GlossaryBuilder(_FakeLLM(payload)).build(doc, "fr")
    e = g.lookup("gradient descent")
    assert e.targets["fr"] == "descente de gradient" and e.locked


def test_build_survives_malformed_llm_json():
    payload = "Sure! Here you go: [ {oops not json"
    doc = Document(path="x", pages=[Page(0, (1, 1), [make_block("gradient descent text")])])
    g = GlossaryBuilder(_FakeLLM(payload)).build(doc, "fr")
    assert g.entries == []
