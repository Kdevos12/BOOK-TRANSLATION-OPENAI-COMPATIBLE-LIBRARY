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
