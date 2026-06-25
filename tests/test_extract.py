"""Tests for PDF extraction via PyMuPDF."""

import fitz
from booktrans.extract import Extractor


def _make_pdf(path):
    """Create a tiny test PDF with a single text block."""
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Hello world.", fontsize=11)
    doc.save(path)
    doc.close()


def test_extract_reads_text_and_geometry(tmp_path):
    """Verify extraction captures text, bbox, and font size."""
    p = str(tmp_path / "in.pdf")
    _make_pdf(p)
    doc = Extractor().extract(p)
    blocks = list(doc.iter_blocks())
    assert any("Hello world." in b.text for b in blocks)
    b = blocks[0]
    assert b.spans[0].size > 0 and b.bbox[2] > b.bbox[0]
