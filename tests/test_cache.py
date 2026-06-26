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
    c1 = TranslationCache(p)
    k = c1.key("a", "fr", "m", "s")
    c1.put(k, "A")
    c1.close()
    c2 = TranslationCache(p)
    assert c2.get(k) == "A"
    c2.close()
