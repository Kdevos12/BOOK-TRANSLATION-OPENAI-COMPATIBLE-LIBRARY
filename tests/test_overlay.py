import fitz
from booktrans.render.overlay import OverlayRenderer
from booktrans.extract import Extractor


def _make_pdf(path, text="Hello world."):
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), text, fontsize=11)
    doc.save(path)
    doc.close()


def test_overlay_writes_translation_and_preserves_original(tmp_path):
    src = str(tmp_path / "in.pdf")
    out = str(tmp_path / "out.pdf")
    _make_pdf(src)
    doc = Extractor().extract(src)
    for b in doc.iter_blocks():
        b.translation = "Bonjour le monde."
    OverlayRenderer().render(src, doc, out)
    rendered = fitz.open(out)
    text = rendered.get_page_text(0)
    rendered.close()
    assert "Bonjour le monde." in text
    original = fitz.open(src)
    assert "Hello world." in original.get_page_text(0)
    original.close()
