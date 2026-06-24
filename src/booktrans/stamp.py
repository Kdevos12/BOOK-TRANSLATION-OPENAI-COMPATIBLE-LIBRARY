"""Mandatory transparency stamp on the cover.

Out of respect for human translators and to serve open-source communities, the
output always carries a visible note that it is an automatic translation, plus a
link to the repository.
"""

from __future__ import annotations


class CoverStamper:
    """Draw the transparency banner on page 1 of the output PDF."""

    def __init__(self, repo_url: str, target_lang: str) -> None:
        raise NotImplementedError

    def stamp(self, pdf_path: str) -> None:
        """Add the 'Automatic translation — <repo_url>' banner to the cover, in place."""
        raise NotImplementedError
