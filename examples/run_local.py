import os
import sys
from booktrans import Config, TranslationPipeline

# Usage: FREELLMAPI_KEY=... PYTHONPATH=.:src python3 examples/run_local.py /path/to/book.pdf
pdf_path = sys.argv[1] if len(sys.argv) > 1 else "sample.pdf"

cfg = Config(
    source_lang="en", target_lang="fr",
    base_url="http://localhost:3001/v1",   # local FreeLLMApi endpoint
    api_key=os.environ.get("FREELLMAPI_KEY", ""),  # export FREELLMAPI_KEY; never hardcode the key
    model="auto",                          # FreeLLMApi ignores model (auto-selects); any non-empty string
    repo_url="https://github.com/your-org/booktrans",
)
print(TranslationPipeline(cfg).run(pdf_path))
