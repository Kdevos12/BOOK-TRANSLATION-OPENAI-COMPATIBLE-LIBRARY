from booktrans import Config, TranslationPipeline

cfg = Config(
    source_lang="en", target_lang="fr",
    base_url="http://localhost:PORT/v1",   # set to the local endpoint
    api_key="freellmapi-...",              # the local API key
    model="MODEL_NAME",
    repo_url="https://github.com/your-org/booktrans",
)
print(TranslationPipeline(cfg).run("sample.pdf"))
