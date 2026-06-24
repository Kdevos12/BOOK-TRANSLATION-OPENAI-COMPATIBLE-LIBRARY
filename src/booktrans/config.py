"""Central configuration for a translation run."""

from __future__ import annotations

from dataclasses import dataclass, field

from .prompt import StyleProfile


@dataclass
class Config:
    """Everything a :class:`~booktrans.pipeline.TranslationPipeline` needs.

    The LLM backend is any OpenAI-compatible endpoint: set ``base_url`` to a
    local server (e.g. ``http://localhost:8000/v1``) and ``model`` to whatever
    that server exposes.
    """

    source_lang: str = "en"
    target_lang: str = "fr"

    # OpenAI-compatible backend.
    model: str = "gpt-4o-mini"
    base_url: str | None = None
    api_key: str | None = None

    # Rendering: "auto" resolves per target language (overlay for FR,
    # reflow for high-expansion targets like DE).
    renderer: str = "auto"  # "auto" | "overlay" | "reflow"

    # Transparency stamp on the cover.
    repo_url: str = "https://github.com/your-org/booktrans"

    # Persistence / resumability.
    glossary_path: str = "glossary.json"
    cache_path: str = "booktrans_cache.sqlite"

    # Hybrid context window: number of preceding raw paragraphs to include.
    context_paragraphs: int = 3

    # Optional post-translation QA pass (off by default — costs LLM calls).
    qa: bool = False

    # Authorial voice / register controls injected into the system prompt.
    style: StyleProfile = field(default_factory=StyleProfile)
