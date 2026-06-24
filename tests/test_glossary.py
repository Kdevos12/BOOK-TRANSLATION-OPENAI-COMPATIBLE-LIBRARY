from booktrans.glossary import Glossary
from booktrans.models import GlossaryEntry

def _g():
    return Glossary([
        GlossaryEntry("neural network", {"fr": "réseau de neurones"}, locked=True),
        GlossaryEntry("gradient", {"fr": "gradient", "de": "Gradient"}),
    ])

def test_lookup_case_insensitive():
    assert _g().lookup("Neural Network").targets["fr"] == "réseau de neurones"
    assert _g().lookup("missing") is None

def test_as_prompt_filters_by_source_text():
    out = _g().as_prompt("fr", source_text="A neural network learns.")
    assert "réseau de neurones" in out
    assert "gradient" not in out

def test_check_usage_flags_missing_locked_term():
    g = _g()
    bad = g.check_usage("A neural network.", "Un machin apprend.", "fr")
    assert "neural network" in bad
    ok = g.check_usage("A neural network.", "Un réseau de neurones apprend.", "fr")
    assert ok == []

def test_save_load_roundtrip(tmp_path):
    p = str(tmp_path / "g.json"); _g().save(p)
    g2 = Glossary.load(p)
    assert g2.lookup("gradient").targets["de"] == "Gradient"
