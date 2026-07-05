"""Mandatory transparency stamp on the cover.

Out of respect for human translators and to serve open-source communities, the
output always carries a visible note that it is an automatic translation, plus a
link to the repository.
"""

from __future__ import annotations
import fitz

from .fonts import FONT_FILE, FONT_NAME, sanitize

_BANNER = {
    "fr": "Traduction automatique - {url}",
    "de": "Automatische Übersetzung - {url}",
}


class CoverStamper:
    """Draw the transparency banner on page 1 of the output PDF."""

    def __init__(self, repo_url: str, target_lang: str) -> None:
        self.repo_url = repo_url
        self.target_lang = target_lang

    def stamp(self, pdf_path: str) -> None:
        """Add the 'Automatic translation - <repo_url>' banner to the cover, in place."""
        text = sanitize(_BANNER.get(self.target_lang,
                        "Automatic translation - {url}").format(url=self.repo_url))
        pdf = fitz.open(pdf_path)
        if len(pdf) == 0:
            pdf.close()
            return
        try:
            page = pdf[0]
            rect = fitz.Rect(20, 20, page.rect.width - 20, 48)
            page.draw_rect(rect, color=(0, 0, 0), fill=(1, 1, 0.6))
            page.insert_textbox(rect, text, fontsize=9,
                                fontname=FONT_NAME, fontfile=FONT_FILE, align=1)
            pdf.saveIncr()  # save in place
        finally:
            pdf.close()
