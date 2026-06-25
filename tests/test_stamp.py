import fitz
from booktrans.stamp import CoverStamper


def test_stamp_adds_repo_url_to_cover(tmp_path):
    p = str(tmp_path / "b.pdf")
    d = fitz.open(); d.new_page().insert_text((72, 400), "Title"); d.save(p); d.close()
    CoverStamper("https://github.com/x/booktrans", "fr").stamp(p)
    r = fitz.open(p); txt = r.get_page_text(0); r.close()
    assert "github.com/x/booktrans" in txt
