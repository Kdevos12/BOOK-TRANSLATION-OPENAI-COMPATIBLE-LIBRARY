# booktrans Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fill the `booktrans` class skeleton with working implementations so a PDF book is translated non-destructively, context-aware, glossary-driven, via any OpenAI-compatible API.

**Architecture:** A DAG of transformations over one shared `Document` model: extract → classify (protect non-translatable) → glossary → translate (style + hybrid context + cache) → render (overlay/reflow) → cover stamp. Leaf components are pure and tested against hand-built fixtures; PDF I/O is tested against tiny PDFs generated in-test with PyMuPDF; LLM components are tested with an injected fake.

**Tech Stack:** Python ≥3.10, PyMuPDF (`fitz`), `openai` SDK (pointed at any `base_url`), stdlib `sqlite3`/`re`, `pytest`.

## Global Constraints

- Python ≥ 3.10; deps limited to `pymupdf>=1.24` and `openai>=1.0` (core). Keyword extraction fallback behind optional extra `keywords` (`keybert`, `scikit-learn`). Test dep: `pytest`.
- Package lives under `src/booktrans/`; tests under `tests/`. Run tests with `PYTHONPATH=src pytest`.
- The skeleton already exists (all classes/signatures present, bodies `raise NotImplementedError`). Tasks REPLACE bodies; do not change public signatures unless a task says so.
- Non-destructive: the original PDF is never opened for writing; renderers/stamper work on a copy.
- The cover transparency stamp is mandatory and on by default.
- LLM calls go only through `LLMClient`; never import `openai` elsewhere.
- Protected-span placeholder format is `⟦{KIND}{n}⟧` (see `prompt.PROTECT_TOKEN`), e.g. `⟦EQ1⟧`.
- Commit after every task with `git add <files> && git commit -m "..."`.

---

### Task 1: Test harness + data-model helpers

**Files:**
- Modify: `src/booktrans/models.py` (implement `Block.text`, `Document.iter_blocks`)
- Create: `tests/conftest.py` (shared fixtures)
- Test: `tests/test_models.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `Block.text -> str`; `Document.iter_blocks() -> Iterator[Block]`; fixture `sample_document() -> Document`; helper `make_block(text, kind=BlockKind.BODY, page_no=0) -> Block`.

- [ ] **Step 1: Write fixtures + failing test**

```python
# tests/conftest.py
import pytest
from booktrans.models import Span, Block, Page, Document, BlockKind

def make_block(text, kind=BlockKind.BODY, page_no=0):
    span = Span(text=text, bbox=(0, 0, 100, 10), font="Helvetica", size=10.0)
    return Block(spans=[span], bbox=(0, 0, 100, 10), page_no=page_no, kind=kind)

@pytest.fixture
def sample_document():
    p0 = Page(number=0, size=(595, 842),
              blocks=[make_block("Hello world."), make_block("Second para.")])
    p1 = Page(number=1, size=(595, 842), blocks=[make_block("Third para.")])
    return Document(path="x.pdf", pages=[p0, p1])
```

```python
# tests/test_models.py
from booktrans.models import Span, Block, BlockKind

def test_block_text_joins_spans():
    b = Block(spans=[Span("Hello ", (0,0,1,1), "F", 10),
                     Span("world.", (0,0,1,1), "F", 10)],
              bbox=(0,0,1,1), page_no=0)
    assert b.text == "Hello world."

def test_iter_blocks_reading_order(sample_document):
    texts = [b.text for b in sample_document.iter_blocks()]
    assert texts == ["Hello world.", "Second para.", "Third para."]
```

- [ ] **Step 2: Run to verify failure**

Run: `PYTHONPATH=src pytest tests/test_models.py -v`
Expected: FAIL (`NotImplementedError`).

- [ ] **Step 3: Implement**

```python
# models.py — replace Block.text body
    @property
    def text(self) -> str:
        return "".join(s.text for s in self.spans)

# models.py — replace Document.iter_blocks body
    def iter_blocks(self):
        for page in self.pages:
            yield from page.blocks
```

- [ ] **Step 4: Run to verify pass**

Run: `PYTHONPATH=src pytest tests/test_models.py -v` → PASS.

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/models.py tests/conftest.py tests/test_models.py
git commit -m "feat(models): implement Block.text and Document.iter_blocks"
```

---

### Task 2: TranslationCache (sqlite, resume)

**Files:**
- Modify: `src/booktrans/cache.py`
- Test: `tests/test_cache.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `TranslationCache(path).key(source_text, target_lang, model, style_hash) -> str`; `.get(key) -> str | None`; `.put(key, translation) -> None`; `.close()`.

- [ ] **Step 1: Failing test**

```python
# tests/test_cache.py
from booktrans.cache import TranslationCache

def test_put_get_roundtrip(tmp_path):
    c = TranslationCache(str(tmp_path / "c.sqlite"))
    k = c.key("Hello.", "fr", "m", "s")
    assert c.get(k) is None
    c.put(k, "Bonjour.")
    assert c.get(k) == "Bonjour."
    c.close()

def test_key_is_deterministic_and_sensitive(tmp_path):
    c = TranslationCache(str(tmp_path / "c.sqlite"))
    assert c.key("a", "fr", "m", "s") == c.key("a", "fr", "m", "s")
    assert c.key("a", "fr", "m", "s") != c.key("a", "de", "m", "s")
    c.close()

def test_persists_across_instances(tmp_path):
    p = str(tmp_path / "c.sqlite")
    c1 = TranslationCache(p); k = c1.key("a", "fr", "m", "s")
    c1.put(k, "A"); c1.close()
    c2 = TranslationCache(p)
    assert c2.get(k) == "A"; c2.close()
```

- [ ] **Step 2: Run → FAIL.** `PYTHONPATH=src pytest tests/test_cache.py -v`

- [ ] **Step 3: Implement**

```python
# cache.py
from __future__ import annotations
import hashlib
import sqlite3


class TranslationCache:
    def __init__(self, path: str) -> None:
        self._conn = sqlite3.connect(path)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS tr (k TEXT PRIMARY KEY, v TEXT)"
        )
        self._conn.commit()

    def key(self, source_text: str, target_lang: str, model: str, style_hash: str) -> str:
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
```

- [ ] **Step 4: Run → PASS.**

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/cache.py tests/test_cache.py
git commit -m "feat(cache): sqlite-backed translation cache for resume"
```

---

### Task 3: Typographer (FR/DE locale typography)

**Files:**
- Modify: `src/booktrans/typography.py`
- Test: `tests/test_typography.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `Typographer(target_lang).normalize(text) -> str`. Idempotent (applying twice == once).

- [ ] **Step 1: Failing test**

```python
# tests/test_typography.py
from booktrans.typography import Typographer

NBSP = " "

def test_french_space_before_high_punct():
    out = Typographer("fr").normalize("Bonjour ; ça va ?")
    assert f"Bonjour{NBSP};" in out
    assert f"va{NBSP}?" in out

def test_french_quotes():
    out = Typographer("fr").normalize('Il dit "oui".')
    assert "«" in out and "»" in out

def test_german_quotes():
    out = Typographer("de").normalize('Er sagt "ja".')
    assert "„" in out and "“" in out

def test_idempotent():
    t = Typographer("fr")
    once = t.normalize("Bonjour ; ça va ?")
    assert t.normalize(once) == once

def test_unknown_lang_is_noop():
    assert Typographer("xx").normalize("a ; b") == "a ; b"
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement** (ponytail: regex, no dependency)

```python
# typography.py
from __future__ import annotations
import re

NBSP = " "


class Typographer:
    def __init__(self, target_lang: str) -> None:
        self.lang = target_lang

    def normalize(self, text: str) -> str:
        if self.lang == "fr":
            return self._french(text)
        if self.lang == "de":
            return self._german(text)
        return text

    def _french(self, text: str) -> str:
        # NBSP before ; : ! ? » and after « — collapse any existing space first.
        text = re.sub(r"\s*([;:!?»])", NBSP + r"\1", text)
        text = re.sub(r"«\s*", "«" + NBSP, text)
        text = self._straight_to_guillemets(text, "«" + NBSP, NBSP + "»")
        return text

    def _german(self, text: str) -> str:
        return self._straight_to_guillemets(text, "„", "“")

    @staticmethod
    def _straight_to_guillemets(text: str, open_q: str, close_q: str) -> str:
        out, opening = [], True
        for ch in text:
            if ch == '"':
                out.append(open_q if opening else close_q)
                opening = not opening
            else:
                out.append(ch)
        return "".join(out)
```

- [ ] **Step 4: Run → PASS.**

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/typography.py tests/test_typography.py
git commit -m "feat(typography): deterministic FR/DE locale normalization"
```

---

### Task 4: Glossary (load/save/lookup/inject/enforce)

**Files:**
- Modify: `src/booktrans/glossary.py` (the `Glossary` class only; leave `GlossaryBuilder` for Task 8)
- Test: `tests/test_glossary.py`

**Interfaces:**
- Consumes: `GlossaryEntry` from models.
- Produces: `Glossary(entries: list[GlossaryEntry] | None)`; `.lookup(source) -> GlossaryEntry | None` (case-insensitive); `.as_prompt(target_lang, source_text=None) -> str`; `.check_usage(source_text, translation, target_lang) -> list[str]`; `.save(path)`; `Glossary.load(path) -> Glossary`.

- [ ] **Step 1: Failing test**

```python
# tests/test_glossary.py
from booktrans.glossary import Glossary
from booktrans.models import GlossaryEntry

def _g():
    return Glossary([
        GlossaryEntry("neural network", {"fr": "réseau de neurones"}, locked=True),
        GlossaryEntry("gradient", {"fr": "gradient", "de": "Gradient"}),
    ])

def test_lookup_case_insensitive():
    assert _g().lookup("Neural Network").targets["fr"] == "réseau de neurones"
    assert _g().lookup("missing") is None

def test_as_prompt_filters_by_source_text():
    out = _g().as_prompt("fr", source_text="A neural network learns.")
    assert "réseau de neurones" in out
    assert "gradient" not in out

def test_check_usage_flags_missing_locked_term():
    g = _g()
    bad = g.check_usage("A neural network.", "Un machin apprend.", "fr")
    assert "neural network" in bad
    ok = g.check_usage("A neural network.", "Un réseau de neurones apprend.", "fr")
    assert ok == []

def test_save_load_roundtrip(tmp_path):
    p = str(tmp_path / "g.json"); _g().save(p)
    g2 = Glossary.load(p)
    assert g2.lookup("gradient").targets["de"] == "Gradient"
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement**

```python
# glossary.py — replace the Glossary class body (keep imports + GlossaryBuilder stub)
import json
from dataclasses import asdict


class Glossary:
    def __init__(self, entries=None):
        self.entries = entries or []
        self._by_source = {e.source.lower(): e for e in self.entries}

    def lookup(self, source):
        return self._by_source.get(source.lower())

    def as_prompt(self, target_lang, source_text=None):
        lines = []
        for e in self.entries:
            tgt = e.targets.get(target_lang)
            if not tgt:
                continue
            if source_text and e.source.lower() not in source_text.lower():
                continue
            lines.append(f"- {e.source} -> {tgt}")
        return "\n".join(lines)

    def check_usage(self, source_text, translation, target_lang):
        missing = []
        for e in self.entries:
            if not e.locked:
                continue
            tgt = e.targets.get(target_lang)
            if not tgt:
                continue
            if e.source.lower() in source_text.lower() and tgt.lower() not in translation.lower():
                missing.append(e.source)
        return missing

    def save(self, path):
        with open(path, "w", encoding="utf-8") as fh:
            json.dump([asdict(e) for e in self.entries], fh, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path):
        from .models import GlossaryEntry
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return cls([GlossaryEntry(**d) for d in data])
```

- [ ] **Step 4: Run → PASS.**

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/glossary.py tests/test_glossary.py
git commit -m "feat(glossary): lookup, prompt injection, locked-term enforcement, JSON IO"
```

---

### Task 5: LLMClient (OpenAI-compatible wrapper)

**Files:**
- Modify: `src/booktrans/llm.py`
- Test: `tests/test_llm.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `LLMClient(model, base_url=None, api_key=None, timeout=60.0, max_retries=3)`; `.complete(messages, temperature=0.2) -> str`. The constructor builds `openai.OpenAI(base_url=..., api_key=..., max_retries=...)`; tests inject a fake via the `_client` attribute.

- [ ] **Step 1: Failing test** (no network — inject a fake client)

```python
# tests/test_llm.py
from booktrans.llm import LLMClient

class _FakeResp:
    def __init__(self, text):
        self.choices = [type("C", (), {"message": type("M", (), {"content": text})})]

class _FakeClient:
    def __init__(self, text): self._text = text; self.last = None
    @property
    def chat(self):
        outer = self
        class _Chat:
            class completions:
                @staticmethod
                def create(**kw):
                    outer.last = kw
                    return _FakeResp(outer._text)
        return _Chat
def test_complete_returns_message_content():
    c = LLMClient(model="m")
    c._client = _FakeClient("Bonjour.")
    out = c.complete([{"role": "user", "content": "Hi"}])
    assert out == "Bonjour."

def test_complete_passes_model_and_temperature():
    c = LLMClient(model="mymodel")
    fake = _FakeClient("x"); c._client = fake
    c.complete([{"role": "user", "content": "Hi"}], temperature=0.5)
    assert fake.last["model"] == "mymodel"
    assert fake.last["temperature"] == 0.5
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement**

```python
# llm.py
from __future__ import annotations


class LLMClient:
    def __init__(self, model, base_url=None, api_key=None, timeout=60.0, max_retries=3):
        from openai import OpenAI
        self.model = model
        self._client = OpenAI(base_url=base_url, api_key=api_key,
                              timeout=timeout, max_retries=max_retries)

    def complete(self, messages, temperature=0.2):
        resp = self._client.chat.completions.create(
            model=self.model, messages=messages, temperature=temperature,
        )
        return resp.choices[0].message.content
```

> Note: import `OpenAI` inside `__init__` so the package imports without the
> dependency installed and tests can inject `_client` before any call.

- [ ] **Step 4: Run → PASS.** (`pip install openai` only needed for real runs; the test injects `_client` but `__init__` still constructs a real client, so install `openai` in the dev env: `pip install openai`.)

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/llm.py tests/test_llm.py
git commit -m "feat(llm): minimal OpenAI-compatible client wrapper"
```

---

### Task 6: BlockClassifier (protect non-translatable)

**Files:**
- Modify: `src/booktrans/classify.py`
- Test: `tests/test_classify.py`

**Interfaces:**
- Consumes: `Document`, `Block`, `BlockKind`, `PROTECT_TOKEN`.
- Produces: `BlockClassifier().classify(document) -> None` (sets `kind`/`translatable` in place); `.protect_inline(text) -> tuple[str, dict[str,str]]`; `.restore_inline(text, mapping) -> str`. Code/equation blocks get `translatable=False`.

- [ ] **Step 1: Failing test**

```python
# tests/test_classify.py
from booktrans.classify import BlockClassifier
from booktrans.models import Span, Block, Document, Page, BlockKind

def _doc(span):
    return Document(path="x", pages=[Page(0, (1,1), [Block([span], (0,0,1,1), 0)])])

def test_code_block_marked_not_translatable():
    s = Span("    for i in range(10):", (0,0,1,1), "Courier", 10)
    d = _doc(s); BlockClassifier().classify(d)
    blk = d.pages[0].blocks[0]
    assert blk.kind == BlockKind.CODE and blk.translatable is False

def test_body_block_translatable():
    s = Span("This is a normal sentence.", (0,0,1,1), "Helvetica", 11)
    d = _doc(s); BlockClassifier().classify(d)
    assert d.pages[0].blocks[0].translatable is True

def test_protect_and_restore_url():
    c = BlockClassifier()
    masked, m = c.protect_inline("See https://x.org for details.")
    assert "https://x.org" not in masked and m
    assert c.restore_inline(masked, m) == "See https://x.org for details."
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement** (ponytail: font-name + regex heuristics, the lazy-correct version)

```python
# classify.py
from __future__ import annotations
import re
from .models import Block, BlockKind, Document
from .prompt import PROTECT_TOKEN

_URL = re.compile(r"https?://\S+")
_INLINE_MATH = re.compile(r"\$[^$]+\$")


class BlockClassifier:
    def classify(self, document: Document) -> None:
        for block in document.iter_blocks():
            if self._looks_like_code(block):
                block.kind = BlockKind.CODE
                block.translatable = False
            elif self._looks_like_equation(block):
                block.kind = BlockKind.EQUATION
                block.translatable = False

    def _looks_like_equation(self, block: Block) -> bool:
        fonts = " ".join(s.font for s in block.spans).lower()
        if any(m in fonts for m in ("cmmi", "cmsy", "math", "stix")):
            return True
        text = block.text
        symbols = sum(c in "=∑∫≤≥±×÷√αβγθλμσ→" for c in text)
        return bool(text) and symbols / max(len(text), 1) > 0.08

    def _looks_like_code(self, block: Block) -> bool:
        fonts = " ".join(s.font for s in block.spans).lower()
        mono = any(m in fonts for m in ("courier", "mono", "consol", "menlo"))
        codey = bool(re.search(r"(def |for .+:|;\s*$|\{\s*$|import )", block.text))
        return mono or (codey and block.text.startswith(" "))

    def protect_inline(self, text: str) -> tuple[str, dict[str, str]]:
        mapping: dict[str, str] = {}
        n = 0
        def sub(match):
            nonlocal n
            n += 1
            token = PROTECT_TOKEN.format(kind="X", n=n)
            mapping[token] = match.group(0)
            return token
        for pat in (_URL, _INLINE_MATH):
            text = pat.sub(sub, text)
        return text, mapping

    def restore_inline(self, text: str, mapping: dict[str, str]) -> str:
        for token, original in mapping.items():
            text = text.replace(token, original)
        return text
```

- [ ] **Step 4: Run → PASS.**

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/classify.py tests/test_classify.py
git commit -m "feat(classify): protect equations/code/URLs from translation"
```

---

### Task 7: StyleProfile + PromptBuilder

**Files:**
- Modify: `src/booktrans/prompt.py` (`PromptBuilder` methods; `StyleProfile` + `PROTECT_TOKEN` already exist)
- Test: `tests/test_prompt.py`

**Interfaces:**
- Consumes: `StyleProfile`, `Glossary`, `BookContext`.
- Produces: `PromptBuilder(style, source_lang, target_lang, examples=[])`; `.system_message() -> str`; `.user_message(source_text, glossary, context) -> str`; `.build(source_text, glossary, context) -> list[dict]` returning `[{"role":"system",...}, *few_shot, {"role":"user",...}]`.

- [ ] **Step 1: Failing test**

```python
# tests/test_prompt.py
from booktrans.prompt import PromptBuilder, StyleProfile
from booktrans.glossary import Glossary
from booktrans.models import GlossaryEntry, BookContext

def _pb():
    return PromptBuilder(StyleProfile(), source_lang="en", target_lang="fr")

def test_system_message_mentions_target_language_and_rules():
    sys = _pb().system_message()
    assert "French" in sys or "fr" in sys
    assert "only" in sys.lower()           # output discipline
    assert "⟦" in sys                       # placeholder rule

def test_user_message_includes_glossary_and_text():
    g = Glossary([GlossaryEntry("gradient", {"fr": "gradient"})])
    msg = _pb().user_message("The gradient.", g, BookContext(summary="ML book"))
    assert "gradient -> gradient" in msg
    assert "The gradient." in msg
    assert "ML book" in msg

def test_build_returns_system_then_user():
    msgs = _pb().build("Hi.", Glossary([]), BookContext())
    assert msgs[0]["role"] == "system"
    assert msgs[-1]["role"] == "user"
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement**

```python
# prompt.py — replace the three PromptBuilder methods
_LANG = {"en": "English", "fr": "French", "de": "German"}

    def system_message(self) -> str:
        s = self.style
        tgt = _LANG.get(self.target_lang, self.target_lang)
        src = _LANG.get(self.source_lang, self.source_lang)
        rules = [
            f"You are a professional book translator translating from {src} to {tgt}.",
            f"Register: {s.register}; audience: {s.audience}; formality: {s.formality}.",
        ]
        if s.preserve_voice:
            rules.append("Preserve the author's voice, tone and didactic rhythm.")
        if s.adapt_to_target_conventions:
            rules.append(f"Write idiomatic scholarly {tgt}; restructure sentences for "
                         f"the target language, do not transliterate source syntax.")
        if s.keep_idioms_natural:
            rules.append("Render idioms and metaphors by equivalence, never word-for-word.")
        if s.keep_entities_untranslated:
            rules.append("Keep proper names, cited work titles and product names untranslated.")
        rules += [
            "Never add or omit content.",
            "Keep any ⟦...⟧ placeholder tokens exactly as-is.",
            "Return ONLY the translation, with no comments or explanations.",
        ]
        if s.notes:
            rules.append(s.notes)
        return "\n".join(rules)

    def user_message(self, source_text, glossary, context) -> str:
        parts = []
        if context.summary:
            parts.append(f"[BOOK CONTEXT]\n{context.summary}")
        if context.current_chapter:
            parts.append(f"[CHAPTER]\n{context.current_chapter}")
        if context.prev_text:
            parts.append(f"[PRECEDING TEXT]\n{context.prev_text}")
        gloss = glossary.as_prompt(self.target_lang, source_text)
        if gloss:
            parts.append(f"[GLOSSARY — use these exactly]\n{gloss}")
        parts.append(f"[TEXT TO TRANSLATE]\n{source_text}")
        return "\n\n".join(parts)

    def build(self, source_text, glossary, context) -> list:
        msgs = [{"role": "system", "content": self.system_message()}]
        for src, tgt in self.examples:
            msgs.append({"role": "user", "content": f"[TEXT TO TRANSLATE]\n{src}"})
            msgs.append({"role": "assistant", "content": tgt})
        msgs.append({"role": "user",
                     "content": self.user_message(source_text, glossary, context)})
        return msgs
```

> Put `_LANG` at module top level (above the `StyleProfile` class), not inside the method.

- [ ] **Step 4: Run → PASS.**

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/prompt.py tests/test_prompt.py
git commit -m "feat(prompt): style-aware system/user message construction"
```

---

### Task 8: GlossaryBuilder (LLM term extraction)

**Files:**
- Modify: `src/booktrans/glossary.py` (`GlossaryBuilder` only)
- Test: `tests/test_glossary_builder.py`

**Interfaces:**
- Consumes: `LLMClient` (injected fake in tests), `Document`.
- Produces: `GlossaryBuilder(llm).build(document, target_lang) -> Glossary`. The builder asks the LLM for a JSON list of `{"source","target"}` and constructs `GlossaryEntry` objects with `targets={target_lang: target}` and `locked=True`.

- [ ] **Step 1: Failing test**

```python
# tests/test_glossary_builder.py
import json
from booktrans.glossary import GlossaryBuilder
from booktrans.models import Document, Page
from tests.conftest import make_block

class _FakeLLM:
    def __init__(self, text): self._text = text
    def complete(self, messages, temperature=0.2): return self._text

def test_build_parses_llm_json_into_glossary():
    payload = json.dumps([{"source": "gradient descent", "target": "descente de gradient"}])
    doc = Document(path="x", pages=[Page(0, (1,1), [make_block("gradient descent text")])])
    g = GlossaryBuilder(_FakeLLM(payload)).build(doc, "fr")
    e = g.lookup("gradient descent")
    assert e.targets["fr"] == "descente de gradient" and e.locked
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement**

```python
# glossary.py — replace GlossaryBuilder body
import json as _json

class GlossaryBuilder:
    def __init__(self, llm):
        self.llm = llm

    def build(self, document, target_lang):
        from .models import GlossaryEntry
        corpus = "\n".join(b.text for b in document.iter_blocks())[:12000]
        messages = [
            {"role": "system",
             "content": "Extract key technical/recurring terms from the text and give "
                        f"their best {target_lang} translation. Reply ONLY with a JSON "
                        'array of {"source","target"} objects.'},
            {"role": "user", "content": corpus},
        ]
        raw = self.llm.complete(messages)
        start, end = raw.find("["), raw.rfind("]")
        items = _json.loads(raw[start:end + 1]) if start != -1 else []
        entries = [GlossaryEntry(source=i["source"],
                                 targets={target_lang: i["target"]}, locked=True)
                   for i in items]
        return Glossary(entries)

    def _extract_terms(self, document):
        raise NotImplementedError  # optional TF-IDF/KeyBERT fallback (extra 'keywords')
```

- [ ] **Step 4: Run → PASS.** (`PYTHONPATH=.:src pytest tests/test_glossary_builder.py -v` so `tests.conftest` imports.)

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/glossary.py tests/test_glossary_builder.py
git commit -m "feat(glossary): LLM-based term extraction into multi-language glossary"
```

---

### Task 9: ContextManager (hybrid context)

**Files:**
- Modify: `src/booktrans/context.py`
- Test: `tests/test_context.py`

**Interfaces:**
- Consumes: `LLMClient` (fake in tests), `Document`, `Block`, `BookContext`.
- Produces: `ContextManager(llm, n_paragraphs=3)`; `.begin_chapter(document, chapter)` (1 LLM summary call, stores summary + chapter); `.window_for(block) -> BookContext` (summary + last-N recorded paragraphs joined); `.record(block)` (appends `block.text`, keeps last N).

- [ ] **Step 1: Failing test**

```python
# tests/test_context.py
from booktrans.context import ContextManager
from tests.conftest import make_block

class _FakeLLM:
    def __init__(self): self.calls = 0
    def complete(self, messages, temperature=0.2):
        self.calls += 1; return "SUMMARY"

def test_summary_computed_once_per_chapter():
    llm = _FakeLLM(); cm = ContextManager(llm, n_paragraphs=2)
    cm.begin_chapter(None, "Ch1")
    assert llm.calls == 1
    assert cm.window_for(make_block("x")).summary == "SUMMARY"

def test_window_holds_last_n_paragraphs():
    cm = ContextManager(_FakeLLM(), n_paragraphs=2)
    cm.begin_chapter(None, "Ch1")
    for t in ["A", "B", "C"]:
        cm.record(make_block(t))
    ctx = cm.window_for(make_block("D"))
    assert "A" not in ctx.prev_text and "B" in ctx.prev_text and "C" in ctx.prev_text
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement**

```python
# context.py
from __future__ import annotations
from .models import Block, BookContext


class ContextManager:
    def __init__(self, llm, n_paragraphs: int = 3):
        self.llm = llm
        self.n = n_paragraphs
        self._summary = ""
        self._chapter = ""
        self._recent: list[str] = []

    def begin_chapter(self, document, chapter: str) -> None:
        self._chapter = chapter
        self._recent = []
        messages = [
            {"role": "system", "content": "Summarize the chapter's topic in 2 sentences "
                                          "to guide a translator. Reply with the summary only."},
            {"role": "user", "content": chapter},
        ]
        self._summary = self.llm.complete(messages)

    def window_for(self, block: Block) -> BookContext:
        return BookContext(summary=self._summary, current_chapter=self._chapter,
                           prev_text="\n".join(self._recent))

    def record(self, block: Block) -> None:
        self._recent.append(block.text)
        self._recent = self._recent[-self.n:]
```

> Note: `begin_chapter` takes the chapter text/title to summarize. The pipeline
> passes representative chapter text; here the fake returns a constant.

- [ ] **Step 4: Run → PASS.**

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/context.py tests/test_context.py
git commit -m "feat(context): hybrid per-chapter summary + sliding raw window"
```

---

### Task 10: Translator (the loop)

**Files:**
- Modify: `src/booktrans/translate.py`
- Test: `tests/test_translate.py`

**Interfaces:**
- Consumes: `LLMClient`, `PromptBuilder`, `Glossary`, `ContextManager`, `TranslationCache`, `BlockClassifier`, `Typographer`.
- Produces: `Translator(llm, prompt, glossary, context, cache, classifier, typographer)`; `.translate(document) -> Document` (fills `Block.translation`); `._translate_block(block, target_lang) -> str`. Skips `translatable=False` blocks (their `translation` stays `None`). Uses cache; applies inline protect/restore, typography, and records context.

- [ ] **Step 1: Failing test**

```python
# tests/test_translate.py
from booktrans.translate import Translator
from booktrans.prompt import PromptBuilder, StyleProfile
from booktrans.glossary import Glossary
from booktrans.context import ContextManager
from booktrans.cache import TranslationCache
from booktrans.classify import BlockClassifier
from booktrans.typography import Typographer
from booktrans.models import Document, Page, BlockKind
from tests.conftest import make_block

class _FakeLLM:
    def __init__(self, mapping): self.mapping = mapping; self.calls = 0
    def complete(self, messages, temperature=0.2):
        self.calls += 1
        text = messages[-1]["content"]
        for k, v in self.mapping.items():
            if k in text: return v
        return "??"

def _translator(llm):
    pb = PromptBuilder(StyleProfile(), "en", "fr")
    return Translator(llm, pb, Glossary([]), ContextManager(_FakeLLM({})),
                      TranslationCache(":memory:"), BlockClassifier(), Typographer("fr"))

def test_translates_body_skips_code():
    doc = Document(path="x", pages=[Page(0, (1,1), [
        make_block("Hello."), make_block("for i in x:", kind=BlockKind.CODE),
    ])])
    doc.pages[0].blocks[1].translatable = False
    llm = _FakeLLM({"Hello.": "Bonjour."})
    _translator(llm).translate(doc)
    assert doc.pages[0].blocks[0].translation == "Bonjour."
    assert doc.pages[0].blocks[1].translation is None

def test_cache_prevents_second_llm_call():
    doc = Document(path="x", pages=[Page(0, (1,1), [make_block("Hello."), make_block("Hello.")])])
    llm = _FakeLLM({"Hello.": "Bonjour."})
    _translator(llm).translate(doc)
    assert llm.calls == 1  # second identical block served from cache
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement**

```python
# translate.py — replace Translator body (keep imports)
import hashlib

class Translator:
    def __init__(self, llm, prompt, glossary, context, cache, classifier, typographer):
        self.llm = llm
        self.prompt = prompt
        self.glossary = glossary
        self.context = context
        self.cache = cache
        self.classifier = classifier
        self.typographer = typographer
        self._style_hash = hashlib.sha256(
            self.prompt.system_message().encode("utf-8")).hexdigest()[:16]

    def translate(self, document):
        target = self.prompt.target_lang
        for block in document.iter_blocks():
            if not block.translatable:
                continue
            block.translation = self._translate_block(block, target)
            self.context.record(block)
        return document

    def _translate_block(self, block, target_lang):
        source = block.text
        key = self.cache.key(source, target_lang, self.llm.model, self._style_hash)
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        masked, mapping = self.classifier.protect_inline(source)
        messages = self.prompt.build(masked, self.glossary,
                                     self.context.window_for(block))
        out = self.llm.complete(messages)
        out = self.classifier.restore_inline(out, mapping)
        out = self.typographer.normalize(out)
        self.cache.put(key, out)
        return out
```

> `TranslationCache(":memory:")` works because sqlite accepts `:memory:` as a path.

- [ ] **Step 4: Run → PASS.**

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/translate.py tests/test_translate.py
git commit -m "feat(translate): cached, protected, typography-normalized block loop"
```

---

### Task 11: Extractor (PyMuPDF, layout-aware)

**Files:**
- Modify: `src/booktrans/extract.py`
- Test: `tests/test_extract.py`

**Interfaces:**
- Consumes: PyMuPDF, `Document`/`Page`/`Block`/`Span`.
- Produces: `Extractor().extract(pdf_path) -> Document` with one `Block` per PyMuPDF block, spans carrying font/size/bbox. (`_merge_spans_into_blocks`/`_detect_headers_footers` may stay as private helpers but are not required by tests in this task.)

- [ ] **Step 1: Failing test** (generate a tiny PDF in-test)

```python
# tests/test_extract.py
import fitz
from booktrans.extract import Extractor

def _make_pdf(path):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Hello world.", fontsize=11)
    doc.save(path); doc.close()

def test_extract_reads_text_and_geometry(tmp_path):
    p = str(tmp_path / "in.pdf"); _make_pdf(p)
    doc = Extractor().extract(p)
    blocks = list(doc.iter_blocks())
    assert any("Hello world." in b.text for b in blocks)
    b = blocks[0]
    assert b.spans[0].size > 0 and b.bbox[2] > b.bbox[0]
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement**

```python
# extract.py
from __future__ import annotations
import fitz
from .models import Span, Block, Page, Document


class Extractor:
    def extract(self, pdf_path: str) -> Document:
        pdf = fitz.open(pdf_path)
        pages = []
        for pno, page in enumerate(pdf):
            raw = page.get_text("dict")
            blocks = []
            for b in raw.get("blocks", []):
                if b.get("type") != 0:        # 0 == text block; skip images
                    continue
                spans = []
                for line in b.get("lines", []):
                    for sp in line.get("spans", []):
                        spans.append(Span(text=sp["text"], bbox=tuple(sp["bbox"]),
                                          font=sp.get("font", ""), size=sp.get("size", 0.0)))
                if not spans:
                    continue
                blocks.append(Block(spans=spans, bbox=tuple(b["bbox"]), page_no=pno))
            pages.append(Page(number=pno, size=(page.rect.width, page.rect.height),
                              blocks=blocks))
        doc = Document(path=pdf_path, pages=pages)
        pdf.close()
        return doc

    def _merge_spans_into_blocks(self, raw_page):  # reserved for finer paragraph merging
        raise NotImplementedError

    def _detect_headers_footers(self, document):   # reserved
        raise NotImplementedError
```

- [ ] **Step 4: Run → PASS.** (needs `pip install pymupdf`.)

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/extract.py tests/test_extract.py
git commit -m "feat(extract): PyMuPDF layout-aware extraction to Document"
```

---

### Task 12: OverlayRenderer (redact + fit)

**Files:**
- Modify: `src/booktrans/render/overlay.py`
- Test: `tests/test_overlay.py`

**Interfaces:**
- Consumes: PyMuPDF, `Document`, `Block`.
- Produces: `OverlayRenderer(min_font_size=5.0).render(original_pdf, document, output_path) -> output_path`. Writes a new file (original untouched); redacts each translatable block's bbox and inserts its `translation`, shrinking font until it fits.

- [ ] **Step 1: Failing test**

```python
# tests/test_overlay.py
import fitz
from booktrans.render.overlay import OverlayRenderer
from booktrans.extract import Extractor

def _make_pdf(path, text="Hello world."):
    doc = fitz.open(); doc.new_page().insert_text((72, 72), text, fontsize=11)
    doc.save(path); doc.close()

def test_overlay_writes_translation_and_preserves_original(tmp_path):
    src = str(tmp_path / "in.pdf"); out = str(tmp_path / "out.pdf"); _make_pdf(src)
    doc = Extractor().extract(src)
    for b in doc.iter_blocks():
        b.translation = "Bonjour le monde."
    OverlayRenderer().render(src, doc, out)
    rendered = fitz.open(out); text = rendered.get_page_text(0); rendered.close()
    assert "Bonjour le monde." in text
    original = fitz.open(src); assert "Hello world." in original.get_page_text(0); original.close()
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement**

```python
# render/overlay.py
from __future__ import annotations
import logging
import fitz
from ..models import Block, Document
from .base import Renderer

log = logging.getLogger(__name__)


class OverlayRenderer(Renderer):
    def __init__(self, min_font_size: float = 5.0):
        self.min_font_size = min_font_size

    def render(self, original_pdf: str, document: Document, output_path: str) -> str:
        pdf = fitz.open(original_pdf)               # opened read; saved to new path
        by_page: dict[int, list[Block]] = {}
        for b in document.iter_blocks():
            if b.translation:
                by_page.setdefault(b.page_no, []).append(b)
        for pno, blocks in by_page.items():
            page = pdf[pno]
            for b in blocks:
                self._redact_original(page, b)
            page.apply_redactions()
            for b in blocks:
                self._fit_text(page, b)
        pdf.save(output_path)
        pdf.close()
        return output_path

    def _redact_original(self, page, block: Block) -> None:
        page.add_redact_annot(fitz.Rect(block.bbox), fill=(1, 1, 1))

    def _fit_text(self, page, block: Block) -> float:
        rect = fitz.Rect(block.bbox)
        size = block.spans[0].size or 11.0
        while size >= self.min_font_size:
            rc = page.insert_textbox(rect, block.translation, fontsize=size,
                                     fontname="helv", align=0)
            if rc >= 0:
                return size
            size -= 0.5
        page.insert_textbox(rect, block.translation, fontsize=self.min_font_size,
                            fontname="helv")
        log.warning("overflow on page %s: %.20s...", block.page_no, block.translation)
        return self.min_font_size
```

> `insert_textbox` returns negative free-space when text doesn't fit; the loop
> shrinks the font. `apply_redactions()` must run before re-inserting text.

- [ ] **Step 4: Run → PASS.**

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/render/overlay.py tests/test_overlay.py
git commit -m "feat(render): overlay renderer with redaction and font auto-fit"
```

---

### Task 13: ReflowRenderer

**Files:**
- Modify: `src/booktrans/render/reflow.py`
- Test: `tests/test_reflow.py`

**Interfaces:**
- Consumes: PyMuPDF, `Document`.
- Produces: `ReflowRenderer().render(original_pdf, document, output_path) -> output_path`. Builds a fresh PDF, one page-stream of translated blocks (translatable blocks in order), letting text flow.

- [ ] **Step 1: Failing test**

```python
# tests/test_reflow.py
import fitz
from booktrans.render.reflow import ReflowRenderer
from booktrans.models import Document, Page
from tests.conftest import make_block

def test_reflow_emits_translations(tmp_path):
    out = str(tmp_path / "out.pdf")
    b = make_block("Hello."); b.translation = "Bonjour le monde réécrit."
    doc = Document(path="x", pages=[Page(0, (595, 842), [b])])
    ReflowRenderer().render("ignored", doc, out)
    r = fitz.open(out); txt = r.get_page_text(0); r.close()
    assert "Bonjour le monde réécrit." in txt
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement**

```python
# render/reflow.py
from __future__ import annotations
import fitz
from ..models import Document
from .base import Renderer


class ReflowRenderer(Renderer):
    def render(self, original_pdf: str, document: Document, output_path: str) -> str:
        out = fitz.open()
        for page in document.pages:
            new = out.new_page(width=page.size[0], height=page.size[1])
            text = "\n\n".join(b.translation for b in page.blocks if b.translation)
            margin = 56
            rect = fitz.Rect(margin, margin, page.size[0] - margin, page.size[1] - margin)
            new.insert_textbox(rect, text, fontsize=11, fontname="helv")
        out.save(output_path)
        out.close()
        return output_path
```

- [ ] **Step 4: Run → PASS.**

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/render/reflow.py tests/test_reflow.py
git commit -m "feat(render): reflow renderer for high-expansion targets"
```

---

### Task 14: CoverStamper

**Files:**
- Modify: `src/booktrans/stamp.py`
- Test: `tests/test_stamp.py`

**Interfaces:**
- Consumes: PyMuPDF.
- Produces: `CoverStamper(repo_url, target_lang).stamp(pdf_path) -> None` — adds a visible banner to page 0 in place.

- [ ] **Step 1: Failing test**

```python
# tests/test_stamp.py
import fitz
from booktrans.stamp import CoverStamper

def test_stamp_adds_repo_url_to_cover(tmp_path):
    p = str(tmp_path / "b.pdf")
    d = fitz.open(); d.new_page().insert_text((72, 400), "Title"); d.save(p); d.close()
    CoverStamper("https://github.com/x/booktrans", "fr").stamp(p)
    r = fitz.open(p); txt = r.get_page_text(0); r.close()
    assert "github.com/x/booktrans" in txt
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement**

```python
# stamp.py
from __future__ import annotations
import fitz

_BANNER = {
    "fr": "Traduction automatique — {url}",
    "de": "Automatische Übersetzung — {url}",
}


class CoverStamper:
    def __init__(self, repo_url: str, target_lang: str):
        self.repo_url = repo_url
        self.target_lang = target_lang

    def stamp(self, pdf_path: str) -> None:
        text = _BANNER.get(self.target_lang,
                           "Automatic translation — {url}").format(url=self.repo_url)
        pdf = fitz.open(pdf_path)
        page = pdf[0]
        rect = fitz.Rect(20, 20, page.rect.width - 20, 48)
        page.draw_rect(rect, color=(0, 0, 0), fill=(1, 1, 0.6))
        page.insert_textbox(rect, text, fontsize=9, fontname="helv", align=1)
        pdf.saveIncr()  # save in place
        pdf.close()
```

> `saveIncr()` writes incrementally to the same file (in-place). If the file was
> produced by a renderer in this run, that's fine — it's our output copy.

- [ ] **Step 4: Run → PASS.**

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/stamp.py tests/test_stamp.py
git commit -m "feat(stamp): mandatory transparency banner on cover"
```

---

### Task 15: TranslationPipeline (wire everything)

**Files:**
- Modify: `src/booktrans/pipeline.py`
- Test: `tests/test_pipeline.py`

**Interfaces:**
- Consumes: every component above + `Config`.
- Produces: `TranslationPipeline(config)`; `.run(pdf_path, output_path=None) -> str`; `._select_renderer() -> Renderer` (`"auto"` → `ReflowRenderer` for `de`, else `OverlayRenderer`; explicit `"overlay"`/`"reflow"` honored). For testability, `run` builds its `LLMClient` lazily and the test monkeypatches it.

- [ ] **Step 1: Failing test** (renderer selection is pure → test it directly; full `run` is integration, exercised in Step 3 note)

```python
# tests/test_pipeline.py
from booktrans.config import Config
from booktrans.pipeline import TranslationPipeline
from booktrans.render.overlay import OverlayRenderer
from booktrans.render.reflow import ReflowRenderer

def test_auto_selects_overlay_for_french():
    p = TranslationPipeline(Config(target_lang="fr", renderer="auto"))
    assert isinstance(p._select_renderer(), OverlayRenderer)

def test_auto_selects_reflow_for_german():
    p = TranslationPipeline(Config(target_lang="de", renderer="auto"))
    assert isinstance(p._select_renderer(), ReflowRenderer)

def test_explicit_renderer_is_honored():
    p = TranslationPipeline(Config(target_lang="fr", renderer="reflow"))
    assert isinstance(p._select_renderer(), ReflowRenderer)
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement**

```python
# pipeline.py
from __future__ import annotations
import os
from .config import Config
from .render.base import Renderer
from .render.overlay import OverlayRenderer
from .render.reflow import ReflowRenderer


class TranslationPipeline:
    def __init__(self, config: Config):
        self.config = config

    def run(self, pdf_path: str, output_path: str | None = None) -> str:
        from .llm import LLMClient
        from .extract import Extractor
        from .classify import BlockClassifier
        from .glossary import Glossary, GlossaryBuilder
        from .context import ContextManager
        from .cache import TranslationCache
        from .prompt import PromptBuilder
        from .typography import Typographer
        from .translate import Translator
        from .stamp import CoverStamper

        cfg = self.config
        output_path = output_path or self._default_output(pdf_path)
        llm = LLMClient(cfg.model, cfg.base_url, cfg.api_key)

        doc = Extractor().extract(pdf_path)
        BlockClassifier().classify(doc)

        if os.path.exists(cfg.glossary_path):
            glossary = Glossary.load(cfg.glossary_path)
        else:
            glossary = GlossaryBuilder(llm).build(doc, cfg.target_lang)
            glossary.save(cfg.glossary_path)

        prompt = PromptBuilder(cfg.style, cfg.source_lang, cfg.target_lang)
        translator = Translator(
            llm, prompt, glossary, ContextManager(llm, cfg.context_paragraphs),
            TranslationCache(cfg.cache_path), BlockClassifier(),
            Typographer(cfg.target_lang),
        )
        translator.translate(doc)

        self._select_renderer().render(pdf_path, doc, output_path)
        CoverStamper(cfg.repo_url, cfg.target_lang).stamp(output_path)
        return output_path

    def _select_renderer(self) -> Renderer:
        choice = self.config.renderer
        if choice == "overlay":
            return OverlayRenderer()
        if choice == "reflow":
            return ReflowRenderer()
        return ReflowRenderer() if self.config.target_lang == "de" else OverlayRenderer()

    @staticmethod
    def _default_output(pdf_path: str) -> str:
        base, ext = os.path.splitext(pdf_path)
        return f"{base}_translated{ext}"
```

> Full `run` is an integration path requiring a real PDF + a live OpenAI-compatible
> endpoint; verify it manually with the local API key during Task 16's manual check.

- [ ] **Step 4: Run → PASS.** (`tests/test_pipeline.py` covers selection logic.)

- [ ] **Step 5: Commit**

```bash
git add src/booktrans/pipeline.py tests/test_pipeline.py
git commit -m "feat(pipeline): wire stages and per-language renderer selection"
```

---

### Task 16: BackTranslationReviewer + manual end-to-end check

**Files:**
- Modify: `src/booktrans/review.py` (`BackTranslationReviewer` only)
- Test: `tests/test_review.py`
- Create: `examples/run_local.py` (manual smoke script — not a unit test)

**Interfaces:**
- Consumes: `LLMClient` (fake in tests), `Block`, `Issue`.
- Produces: `BackTranslationReviewer(llm).check(block, target_lang) -> list[Issue]` — back-translates `block.translation` and flags drift; returns `[]` when no `translation`.

- [ ] **Step 1: Failing test**

```python
# tests/test_review.py
from booktrans.review import BackTranslationReviewer, NullReviewer
from tests.conftest import make_block

class _FakeLLM:
    def __init__(self, text): self._t = text
    def complete(self, messages, temperature=0.2): return self._t

def test_null_reviewer_returns_empty():
    assert NullReviewer().check(make_block("x"), "fr") == []

def test_back_translation_flags_drift():
    b = make_block("The cat sat."); b.translation = "Le chien dort."
    issues = BackTranslationReviewer(_FakeLLM("The dog sleeps.")).check(b, "fr")
    assert issues and issues[0].kind == "mistranslation"

def test_no_translation_no_issue():
    assert BackTranslationReviewer(_FakeLLM("x")).check(make_block("y"), "fr") == []
```

- [ ] **Step 2: Run → FAIL.**

- [ ] **Step 3: Implement**

```python
# review.py — replace BackTranslationReviewer body
import difflib

class BackTranslationReviewer(Reviewer):
    def __init__(self, llm):
        self.llm = llm

    def check(self, block, target_lang):
        if not block.translation:
            return []
        back = self.llm.complete([
            {"role": "system", "content": "Translate to English. Reply only with the translation."},
            {"role": "user", "content": block.translation},
        ])
        ratio = difflib.SequenceMatcher(None, block.text.lower(), back.lower()).ratio()
        if ratio < 0.5:
            return [Issue(block=block, kind="mistranslation",
                          detail=f"back-translation diverges (ratio={ratio:.2f}): {back!r}")]
        return []
```

- [ ] **Step 4: Run → PASS.**

- [ ] **Step 5: Manual smoke script + full-suite run**

```python
# examples/run_local.py
from booktrans import Config, TranslationPipeline

cfg = Config(
    source_lang="en", target_lang="fr",
    base_url="http://localhost:PORT/v1",   # set to the local endpoint
    api_key="freellmapi-...",              # the local API key
    model="MODEL_NAME",
    repo_url="https://github.com/your-org/booktrans",
)
print(TranslationPipeline(cfg).run("sample.pdf"))
```

Run unit suite: `PYTHONPATH=.:src pytest -q` → all green.
Then run `python examples/run_local.py` against the local API + a small real PDF
and visually confirm the output PDF (translation present, cover stamped, layout intact).

- [ ] **Step 6: Commit**

```bash
git add src/booktrans/review.py tests/test_review.py examples/run_local.py
git commit -m "feat(review): back-translation QA reviewer + local smoke script"
```

---

## Self-Review

**Spec coverage:** extract (T11), classify/protection (T6), glossary multi-lang + enforce (T4) + builder (T8), LLM OpenAI-compatible (T5), hybrid context (T9), cache/resume (T2), style prompting (T7), translate loop (T10), typography (T3), overlay+reflow pluggable per-language (T12/T13/T15), cover stamp (T14), optional QA off by default (T16 + existing `NullReviewer`), pipeline (T15). All spec sections map to a task.

**Placeholder scan:** no "TBD/TODO" in implementation steps; the two remaining `NotImplementedError`s (`Extractor._merge_spans_into_blocks`, `GlossaryBuilder._extract_terms`) are explicitly reserved optional helpers, not on any tested path.

**Type consistency:** `complete(messages, temperature)`, `render(original_pdf, document, output_path)`, `key(source_text, target_lang, model, style_hash)`, `as_prompt(target_lang, source_text)`, `check(block, target_lang)` are used identically across tasks and match the skeleton signatures.

## Notes for the implementer

- Install dev deps once: `pip install pymupdf openai pytest`.
- Run tests from repo root with `PYTHONPATH=.:src pytest -q` (the `.` lets `tests.conftest` import).
- TDD order matters: T1→T16 is dependency-ordered; don't skip ahead.
- Keep public signatures as in the skeleton; only bodies change.
