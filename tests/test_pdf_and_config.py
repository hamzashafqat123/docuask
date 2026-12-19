import pytest

from app.config import Settings
from app.container import build_answerer
from app.errors import InvalidDocumentError
from app.pdfgen import build_pdf
from app.services.pdf import extract_pages, looks_like_pdf


def test_generated_pdf_round_trips_through_pypdf():
    data = build_pdf([["# Title", "First page text (with parens)."], ["Second page."]])
    assert looks_like_pdf(data)
    pages = extract_pages(data)
    assert [n for n, _ in pages] == [1, 2]
    assert "Title." in pages[0][1]  # heading gets a full stop so it is its own sentence
    assert "First page text (with parens)." in pages[0][1]
    assert pages[1][1] == "Second page."


def test_corrupt_pdf_raises_invalid_document():
    with pytest.raises(InvalidDocumentError):
        extract_pages(b"%PDF-1.4\n garbage")


def test_answerer_selection():
    assert build_answerer(Settings(anthropic_api_key=None, answerer="auto")).name == "extractive"
    assert build_answerer(Settings(anthropic_api_key="test-key", answerer="extractive")).name == "extractive"
    assert build_answerer(Settings(anthropic_api_key="test-key", answerer="auto")).name == "llm"
