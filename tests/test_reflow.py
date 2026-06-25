import fitz
from booktrans.render.reflow import ReflowRenderer
from booktrans.models import Document, Page
from tests.conftest import make_block


def test_reflow_emits_translations(tmp_path):
    out = str(tmp_path / "out.pdf")
    b = make_block("Hello."); b.translation = "Bonjour le monde réécrit."
    doc = Document(path="x", pages=[Page(0, (595, 842), [b])])
    ReflowRenderer().render("ignored", doc, out)
    r = fitz.open(out); txt = r.get_page_text(0); r.close()
    assert "Bonjour le monde réécrit." in txt
