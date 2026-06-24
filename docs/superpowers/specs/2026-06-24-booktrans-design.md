# booktrans — Design

**Date:** 2026-06-24
**Status:** Approved (architecture + class skeleton phase)

## 1. Goal

A Python library that translates a full PDF book (academic textbooks first)
non-destructively, preserving layout, with **context-awareness** and a
**maintained terminology glossary**. First target pair: English → French,
then English → German. Translation backend is **any OpenAI-compatible API**
(including local endpoints), via the `openai` SDK pointed at a custom
`base_url`.

A transparency stamp is mandatory on the cover: "Automatic translation —
<repo_url>", out of respect for human translators and to serve open-source
communities.

## 2. Non-goals (YAGNI)

- No CLI yet — the `TranslationPipeline` API is the surface. Add a CLI once the
  pipeline works end-to-end.
- No LangChain / LlamaIndex / LiteLLM. The `openai` SDK + a small home-grown
  state object cover OpenAI-compatible endpoints and sliding context.
- No async. Add only if throughput on real books demands it.
- No OCR / scanned-PDF support in v1 (born-digital PDFs only). Marker/OCR is a
  later pluggable extractor.

## 3. Core principle

The pipeline is a **DAG of transformations over one shared data model**
(`Document`). Each stage reads/writes that model, so each stage is testable in
isolation with a hand-built `Document` — no real PDF needed to test the
`Translator`.

```
PDF ─Extractor─> Document
                    │
        BlockClassifier ─> protects equations/code/citations/URLs
                    │
        GlossaryBuilder ─> glossary.json  (editable, NON-blocking)
                    │
   Translator.loop(blocks, Glossary, ContextManager, TranslationCache)
                    │
          [Reviewer]  (optional, off by default)
                    │
        Renderer.render(original_pdf, translated_doc)  [Overlay | Reflow]
                    │
            CoverStamper ─> output_<lang>.pdf
```

## 4. Data model (`models.py`)

Pure dataclasses, no logic.

- `Span` — text fragment + `font`, `size`, `color`, `flags` (bold/italic),
  `bbox`.
- `Block` — a paragraph = list of `Span` + `bbox` + `page_no` + `kind`
  (`body | heading | header_footer | caption | equation | code | citation`) +
  `translatable: bool` + `translation: str | None`.
- `Page` — `number`, `size`, `blocks`.
- `Document` — `path`, `pages`, `meta` (detected language, title, chapter map).
- `GlossaryEntry` — `source`, `targets: dict[lang, str]`, `note`,
  `frequency`, `locked: bool`.
- `Glossary` — collection of entries + `as_prompt(lang)` /
  `check_usage(source, translation, lang)`.
- `BookContext` — `summary` (per-chapter), `current_chapter`, `prev_text`
  (sliding raw window).

## 5. Components

| Module | Class | Responsibility | Depends on |
|---|---|---|---|
| `extract.py` | `Extractor` | PyMuPDF `get_text("dict")` → `Document`. Merge spans into paragraph blocks, tag header/footer, detect chapter boundaries. | PyMuPDF |
| `classify.py` | `BlockClassifier` | **Protect non-translatable content.** Detect/mark equations, code listings, citations, URLs, figure/table labels → set `Block.kind` + `translatable=False`. Runs before the LLM ever sees a block. | — |
| `glossary.py` | `GlossaryBuilder`, `Glossary` | Scan all blocks, extract key terms (LLM by default; TF-IDF fallback via optional extra), propose translations, read/write `glossary.json`. Multi-language entries. `as_prompt(lang)` injects; `check_usage` enforces locked terms post-translation. | `LLMClient` |
| `llm.py` | `LLMClient` | Thin wrapper over `openai` SDK (`base_url`, `api_key`, `model`). `complete(messages) -> str` with retry/timeout. | openai |
| `context.py` | `ContextManager` | **Hybrid context.** Raw last-N paragraphs (0 extra calls) for local flow + one summary **per chapter** (1 call/chapter, not per page) for global context. `window_for(block)`. | `LLMClient` |
| `cache.py` | `TranslationCache` | sqlite (stdlib) keyed by `hash(source_text + lang + model)` → translation. Enables crash-resume and free re-runs over hundreds of pages. | sqlite3 |
| `prompt.py` | `StyleProfile`, `PromptBuilder` | **Style & prompting.** Persona + invariant rules (system), glossary/context/block (user), few-shot anchors, protected-placeholder protocol. Encodes voice/register preservation. | — |
| `typography.py` | `Typographer` | Deterministic post-LLM target-locale typography (quotes, NBSP, decimal comma). Cheaper/safer than trusting the model. | — |
| `translate.py` | `Translator` | The loop: per translatable block → mask → check cache → build prompt → `LLMClient` → restore → normalize typography → enforce locked terms → store. Skips `translatable=False`. | `LLMClient`, `PromptBuilder`, `Glossary`, `ContextManager`, `TranslationCache`, `Typographer` |
| `review.py` | `Reviewer` (ABC), `Issue` | **Optional QA**, off by default. Interface for back-translation / LLM self-check. `NullReviewer` is the default (0 calls). | `LLMClient` |
| `render/base.py` | `Renderer` (ABC) | `render(original_pdf, doc) -> output_path`. | PyMuPDF |
| `render/overlay.py` | `OverlayRenderer` | Redaction of original text + `insert_textbox` at same bbox + **font auto-shrink** on overflow (PyMuPDF returns negative when text doesn't fit). | PyMuPDF |
| `render/reflow.py` | `ReflowRenderer` | Markdown-ish rebuild → clean PDF. Robust for high-expansion targets (German). | PyMuPDF |
| `stamp.py` | `CoverStamper` | Mandatory cover banner: "Automatic translation — <repo_url>". | PyMuPDF |
| `pipeline.py` | `TranslationPipeline`, `Config` | Wire all stages; resolve renderer per target language. | all |

## 6. Key engineering decisions

- **Renderer choice is per target language, not global.** `Config.renderer =
  "auto"` resolves to `overlay` for FR and `reflow` for DE (German +30%
  expansion + long compounds defeat font auto-shrink). Overridable.
- **Text expansion (FR +20%):** `OverlayRenderer` loops shrinking `fontsize`
  while `insert_textbox` reports overflow; on hitting a floor it logs a warning
  rather than clipping silently.
- **Non-destructive:** always operate on a copy; the original is never opened
  for writing.
- **Granularity = paragraph** to avoid mid-sentence cuts and give the LLM
  coherent units.
- **Protection before translation:** a translated equation destroys a textbook.
  `BlockClassifier` is a hard gate, not a nicety.
- **Cache + resume** is mandatory infra, not gold-plating: books are large and
  translation is slow/costly.
- **Glossary is multi-language from day one** (`targets: dict[lang, str]`) so
  German reuses the same extracted terms.

## 6b. What makes a good book translation (prompting & style)

Translation is not fact transcription. A literal "translate this" prompt yields
flat, source-shaped prose even from a strong LLM. A good book translation
*re-authors* the text in the target language while preserving the author's
voice. The points below are the quality dimensions we steer for; each maps to a
concrete mechanism in the code.

1. **Authorial voice & register.** Mirror the author's tone, rhythm and
   didactic stance (a textbook teaches; keep that). → `StyleProfile.register`,
   `preserve_voice`, injected into the **system** prompt.
2. **Adapt to target-language scholarly conventions, don't transliterate.**
   Academic French favors nominal style, periodic sentences, `vous`/pedagogical
   `nous`; German favors nominalization and verb-final order. Restructure
   sentences for the target, never preserve English syntax slavishly. →
   `StyleProfile.adapt_to_target_conventions`, system-prompt rules.
3. **Terminological consistency.** The same concept gets the same term every
   time. → `Glossary` injection (`as_prompt`) + post-hoc `check_usage` for
   locked terms.
4. **Idioms & metaphors by equivalence, not word-for-word.** →
   `StyleProfile.keep_idioms_natural`.
5. **Discourse cohesion & connectives.** "however / thus / indeed" need
   idiomatic target connectives; logical flow must survive across sentences. →
   sliding context (`ContextManager`) + system-prompt rule.
6. **Anaphora, gender & agreement across blocks.** French gender, German cases
   depend on antecedents that may sit in a previous block. → hybrid context
   window feeds the prior paragraphs.
7. **Fidelity: no additions, no omissions.** No invented explanations, no
   dropped clauses. → explicit system-prompt constraint; optional
   `BackTranslationReviewer` catches drift.
8. **Target-language typography ("looks native").** FR « » + NBSP before
   `; : ! ? »`, decimal comma; DE „ "; thin-space thousands. Done
   **deterministically** post-LLM, not trusted to the model. → `Typographer`.
9. **In-text references.** Translate the label word, keep the numbering:
   "see Chapter 3" → "voir chapitre 3", "Figure 2.1" stays "2.1". → classifier
   protects the number; prompt translates the label.
10. **Capitalization conventions.** English Title Case headings → French/German
    sentence case. → system-prompt rule + `Typographer`.
11. **Keep named entities untranslated.** Author names, cited work titles,
    product names. → `StyleProfile.keep_entities_untranslated` + inline
    protection.
12. **Output discipline.** Return only the translation, preserve protected
    placeholders verbatim, never comment. → system-prompt contract.

**Prompt architecture.** System message = stable persona + invariant rules
(cache-friendly across the whole book). User message = relevant glossary
excerpt + hybrid context + the block. Optional few-shot examples
(`PromptBuilder.examples`) anchor style/terminology when a book has a strong
idiosyncratic voice. Protected fragments travel as `⟦EQ1⟧`-style tokens
(`PROTECT_TOKEN`) and are restored after the call.

## 7. Config surface (`Config`)

`source_lang`, `target_lang`, `model`, `base_url`, `api_key`,
`renderer` (`"auto" | "overlay" | "reflow"`), `repo_url` (stamp),
`glossary_path`, `cache_path`, `context_paragraphs` (N), `qa` (bool, default
False), `style` (`StyleProfile`: register, audience, formality, voice/idiom/
entity toggles).

## 8. Deliverable for this phase

Design doc (this file) + Python class skeleton: every module/class/method with
full signatures, type hints, and docstrings; bodies `raise
NotImplementedError`. Plus `pyproject.toml` (deps `pymupdf`, `openai`; extras
`keybert`/`scikit-learn`). No method logic yet — engineering before
implementation.

## 9. Testing strategy (for the implementation phase)

Each stage tested against a hand-built `Document` fixture. `BlockClassifier`,
`Glossary.check_usage`, and the overlay font-fit loop are the highest-value
units to test first (pure logic, failure is silent and destructive).
