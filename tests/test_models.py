from booktrans.models import Span, Block, BlockKind


def test_block_text_joins_spans():
    b = Block(spans=[Span("Hello ", (0,0,1,1), "F", 10),
                     Span("world.", (0,0,1,1), "F", 10)],
              bbox=(0,0,1,1), page_no=0)
    assert b.text == "Hello world."


def test_iter_blocks_reading_order(sample_document):
    texts = [b.text for b in sample_document.iter_blocks()]
    assert texts == ["Hello world.", "Second para.", "Third para."]
