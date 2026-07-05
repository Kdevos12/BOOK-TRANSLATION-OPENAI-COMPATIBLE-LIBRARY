from booktrans.typography import Typographer

NBSP = " "

def test_french_space_before_high_punct():
    out = Typographer("fr").normalize("Bonjour ; ça va ?")
    assert f"Bonjour{NBSP};" in out
    assert f"va{NBSP}?" in out

def test_french_quotes():
    out = Typographer("fr").normalize('Il dit "oui".')
    assert "«" in out and "»" in out

def test_german_quotes():
    out = Typographer("de").normalize('Er sagt "ja".')
    # German quotes: „ (open) and " (close)
    assert chr(0x201e) in out and chr(0x201d) in out

def test_idempotent():
    t = Typographer("fr")
    once = t.normalize("Bonjour ; ça va ?")
    assert t.normalize(once) == once

def test_unknown_lang_is_noop():
    assert Typographer("xx").normalize("a ; b") == "a ; b"

def test_french_colon_url_safe():
    # A ':' inside '://' must not get a NBSP (else a literal URL is mangled).
    out = Typographer("fr").normalize("voir https://example.org maintenant")
    assert "https://example.org" in out
    assert "https ://" not in out and f"https{NBSP}:" not in out

def test_french_normal_colon_still_gets_nbsp():
    out = Typographer("fr").normalize("note : ceci")
    assert f"note{NBSP}:" in out
