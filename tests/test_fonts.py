from booktrans.fonts import sanitize, _COVERAGE


def test_sanitize_keeps_plain_french():
    s = "Café à la crème « oui »"  # all in any reasonable font
    assert sanitize(s) == s


def test_sanitize_idempotent():
    s = "Le coefficient binomial « x »"
    assert sanitize(sanitize(s)) == sanitize(s)


def test_sanitize_drops_unrenderable_when_coverage_known():
    # U+4E00 (CJK 一): absent from Latin fonts, no decomposition -> dropped clean
    # (so a model emitting unrenderable junk leaves a gap, never a blank box).
    if _COVERAGE is None or 0x4E00 in _COVERAGE:
        return  # coverage undeterminable, or font happens to cover it
    assert sanitize("a一b") == "ab"


def test_sanitize_folds_math_italic_to_ascii_when_coverage_known():
    # U+1D44F MATHEMATICAL ITALIC SMALL B -> 'b' via NFKD if the font lacks it.
    if _COVERAGE is None or 0x1D44F in _COVERAGE:
        return
    assert sanitize("\U0001d44f") == "b"
