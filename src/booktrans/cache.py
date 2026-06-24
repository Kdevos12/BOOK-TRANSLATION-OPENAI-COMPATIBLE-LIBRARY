"""Translation cache for crash-resume and free re-runs.

Books are large and translation is slow/costly. Keyed by
``hash(source_text + target_lang + model + style)`` so changing the model or
style invalidates correctly. Backed by stdlib sqlite3 — no dependency.
"""

from __future__ import annotations

import hashlib
import sqlite3


class TranslationCache:
    """Persistent source->translation store."""

    def __init__(self, path: str) -> None:
        self._conn = sqlite3.connect(path)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS tr (k TEXT PRIMARY KEY, v TEXT)"
        )
        self._conn.commit()

    def key(self, source_text: str, target_lang: str, model: str, style_hash: str) -> str:
        """Stable cache key."""
        raw = "\x00".join([source_text, target_lang, model, style_hash])
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, key: str) -> str | None:
        row = self._conn.execute("SELECT v FROM tr WHERE k=?", (key,)).fetchone()
        return row[0] if row else None

    def put(self, key: str, translation: str) -> None:
        self._conn.execute("INSERT OR REPLACE INTO tr (k, v) VALUES (?, ?)",
                           (key, translation))
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()
