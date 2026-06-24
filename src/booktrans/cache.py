"""Translation cache for crash-resume and free re-runs.

Books are large and translation is slow/costly. Keyed by
``hash(source_text + target_lang + model + style)`` so changing the model or
style invalidates correctly. Backed by stdlib sqlite3 — no dependency.
"""

from __future__ import annotations


class TranslationCache:
    """Persistent source->translation store."""

    def __init__(self, path: str) -> None:
        raise NotImplementedError

    def key(self, source_text: str, target_lang: str, model: str, style_hash: str) -> str:
        """Stable cache key."""
        raise NotImplementedError

    def get(self, key: str) -> str | None:
        raise NotImplementedError

    def put(self, key: str, translation: str) -> None:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError
