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

def test_protect_and_restore_inline_math():
    c = BlockClassifier()
    original = "Let $x = 1$ hold here."
    masked, m = c.protect_inline(original)
    assert "$x = 1$" not in masked and m
    assert c.restore_inline(masked, m) == original

def test_equation_block_classification():
    s = Span("x = 1", (0,0,1,1), "CMMI10", 10)
    d = _doc(s); BlockClassifier().classify(d)
    blk = d.pages[0].blocks[0]
    assert blk.kind == BlockKind.EQUATION and blk.translatable is False
