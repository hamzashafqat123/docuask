from app.services.retrieval import BM25Retriever, ChunkRecord, IndexManager
from app.services.text import split_sentences, tokenize


def rec(i: int, text: str, doc: int = 1, page: int = 1) -> ChunkRecord:
    return ChunkRecord(
        chunk_id=i, document_id=doc, document_name=f"doc{doc}.pdf", page_number=page, text=text
    )


CORPUS = [
    rec(1, "Employees receive 25 days of paid vacation per year.", page=2),
    rec(2, "Hotels are covered up to 180 dollars per night.", doc=2, page=2),
    rec(3, "The office has a coffee machine and a quiet room."),
    rec(4, "Vacation requests need four weeks notice. Vacation days carry over.", page=2),
]


def test_tokenize_drops_stopwords_and_stems_plurals():
    assert tokenize("How many vacation Days do I get?") == ["vacation", "day"]
    assert tokenize("policies") == ["policy"]


def test_split_sentences():
    assert split_sentences("One two. Three four! Five?") == ["One two.", "Three four!", "Five?"]


def test_most_relevant_chunk_ranks_first():
    r = BM25Retriever()
    r.index(CORPUS)
    results = r.search("hotel cost per night")
    assert results[0].chunk.chunk_id == 2
    assert all(a.score >= b.score for a, b in zip(results, results[1:], strict=False))


def test_term_frequency_increases_score():
    r = BM25Retriever()
    r.index(CORPUS)
    ids = [res.chunk.chunk_id for res in r.search("vacation")]
    assert ids[0] == 4  # mentions "vacation" twice
    assert set(ids) == {1, 4}


def test_rare_terms_weigh_more_than_common_terms():
    r = BM25Retriever()
    r.index(CORPUS)
    assert r.idf("coffee") > r.idf("vacation")


def test_no_match_returns_empty_and_k_limits_results():
    r = BM25Retriever()
    r.index(CORPUS)
    assert r.search("submarine") == []
    assert r.search("the and of") == []  # only stopwords
    assert len(r.search("vacation hotel coffee", k=2)) == 2


def test_document_filter():
    r = BM25Retriever()
    r.index(CORPUS)
    assert r.search("hotel vacation", document_ids=[1])[0].chunk.document_id == 1
    assert all(res.chunk.document_id == 2 for res in r.search("hotel vacation", document_ids=[2]))


def test_empty_index_is_safe():
    r = BM25Retriever()
    r.index([])
    assert r.search("anything") == []


def test_index_manager_rebuilds_only_when_stale():
    calls = []

    def loader():
        calls.append(1)
        return CORPUS

    manager = IndexManager(BM25Retriever(), loader)
    manager.search("vacation")
    manager.search("hotel")
    assert len(calls) == 1
    manager.invalidate()
    manager.search("hotel")
    assert len(calls) == 2
