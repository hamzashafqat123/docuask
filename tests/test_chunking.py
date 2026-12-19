import pytest

from app.services.chunking import chunk_page, chunk_pages


def words(n: int) -> str:
    return " ".join(f"w{i}" for i in range(n))


def test_short_page_is_one_chunk():
    chunks = chunk_page("alpha beta gamma", page_number=3, chunk_size=10, overlap=2)
    assert len(chunks) == 1
    assert chunks[0].text == "alpha beta gamma"
    assert chunks[0].page_number == 3
    assert chunks[0].position == 0


def test_chunks_overlap_by_configured_words():
    chunks = chunk_page(words(25), page_number=1, chunk_size=10, overlap=3)
    first, second = chunks[0].text.split(), chunks[1].text.split()
    assert first[-3:] == second[:3]
    assert [c.position for c in chunks] == list(range(len(chunks)))


def test_every_word_is_covered_and_last_chunk_reaches_the_end():
    text = words(47)
    chunks = chunk_page(text, page_number=1, chunk_size=10, overlap=4)
    covered = {w for c in chunks for w in c.text.split()}
    assert covered == set(text.split())
    assert chunks[-1].text.split()[-1] == "w46"


def test_exact_fit_has_no_trailing_duplicate_chunk():
    chunks = chunk_page(words(10), page_number=1, chunk_size=10, overlap=3)
    assert len(chunks) == 1


def test_empty_page_produces_no_chunks():
    assert chunk_page("   ", page_number=1) == []


def test_chunks_never_cross_pages():
    chunks = chunk_pages([(1, words(15)), (2, "only page two")], chunk_size=10, overlap=2)
    assert {c.page_number for c in chunks} == {1, 2}
    assert [c.text for c in chunks if c.page_number == 2] == ["only page two"]


@pytest.mark.parametrize("size,overlap", [(0, 0), (10, 10), (10, -1)])
def test_invalid_parameters_are_rejected(size, overlap):
    with pytest.raises(ValueError):
        chunk_page("a b c", 1, chunk_size=size, overlap=overlap)
