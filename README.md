# booktrans

Non-destructive, context-aware, glossary-driven translation of full PDF books,
powered by any **OpenAI-compatible** API (including local endpoints).

Built for complex academic textbooks. First language pair English → French,
then English → German.

> **Status:** architecture + class skeleton. Method bodies are not implemented
> yet (`raise NotImplementedError`). See
> [`docs/superpowers/specs/2026-06-24-booktrans-design.md`](docs/superpowers/specs/2026-06-24-booktrans-design.md)
> for the full design.

## What it does

`PDF → extract → protect non-translatable → glossary → translate (context +
style) → render → cover stamp → PDF`

- **Layout-aware** extraction (PyMuPDF).
- **Protects** equations, code, citations, URLs — never translated.
- **Glossary** (multi-language) for terminology consistency.
- **Hybrid context** — raw local window + per-chapter summary.
- **Style-preserving prompting** — translates the author's voice, not just facts.
- **Pluggable rendering** — overlay (faithful) or reflow (robust for German).
- **Cache + resume** for large books.
- **Transparency stamp** on the cover, by design.

## Intended use

```python
from booktrans import Config, TranslationPipeline

cfg = Config(
    source_lang="en",
    target_lang="fr",
    base_url="http://localhost:8000/v1",   # any OpenAI-compatible server
    api_key="...",
    model="...",
    repo_url="https://github.com/your-org/booktrans",
)
TranslationPipeline(cfg).run("textbook.pdf", "textbook_fr.pdf")
```

## License

MIT.
