from booktrans.config import Config
from booktrans.pipeline import TranslationPipeline
from booktrans.render.overlay import OverlayRenderer
from booktrans.render.reflow import ReflowRenderer

def test_auto_selects_overlay_for_french():
    p = TranslationPipeline(Config(target_lang="fr", renderer="auto"))
    assert isinstance(p._select_renderer(), OverlayRenderer)

def test_auto_selects_reflow_for_german():
    p = TranslationPipeline(Config(target_lang="de", renderer="auto"))
    assert isinstance(p._select_renderer(), ReflowRenderer)

def test_explicit_renderer_is_honored():
    p = TranslationPipeline(Config(target_lang="fr", renderer="reflow"))
    assert isinstance(p._select_renderer(), ReflowRenderer)
