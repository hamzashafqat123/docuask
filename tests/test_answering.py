from types import SimpleNamespace
from unittest.mock import MagicMock

import anthropic
import httpx2
import pytest

from app.errors import AnswererError
from app.services.answering import NOT_FOUND_TEXT, ExtractiveAnswerer, LLMAnswerer
from app.services.retrieval import ChunkRecord, ScoredChunk


def scored(i, text, doc=1, page=1, score=1.0, name=None):
    return ScoredChunk(ChunkRecord(i, doc, name or f"doc{doc}.pdf", page, text), score)


RESULTS = [
    scored(
        1,
        "Parental leave is 16 weeks at full pay. Sick leave is 10 days.",
        doc=1,
        page=2,
        score=3.0,
        name="handbook.pdf",
    ),
    scored(2, "Hotels are covered up to 180 dollars per night.", doc=2, page=4, score=1.0, name="travel.pdf"),
]


# ---- extractive answerer -------------------------------------------------------------


def test_extractive_answer_quotes_the_best_sentence_with_correct_citation():
    answer = ExtractiveAnswerer().answer("How long is parental leave?", RESULTS)
    assert answer.found
    assert answer.text.startswith("Parental leave is 16 weeks at full pay. [1]")
    cit = answer.citations[0]
    assert (cit.index, cit.document_id, cit.document_name, cit.page) == (1, 1, "handbook.pdf", 2)
    assert "16 weeks" in cit.snippet
    assert cit.score == 3.0


def test_extractive_citation_points_to_the_page_the_sentence_came_from():
    answer = ExtractiveAnswerer().answer("hotel per night", RESULTS)
    assert answer.citations[0].document_name == "travel.pdf"
    assert answer.citations[0].page == 4
    assert "180 dollars" in answer.citations[0].snippet


def test_every_marker_in_the_answer_has_a_citation():
    answer = ExtractiveAnswerer(max_sentences=3, keep_ratio=0.0).answer("leave hotel night", RESULTS)
    import re

    markers = {int(m) for m in re.findall(r"\[(\d+)\]", answer.text)}
    assert markers == {c.index for c in answer.citations}


def test_extractive_without_results_says_not_found():
    answer = ExtractiveAnswerer().answer("What is the capital of Mars?", [])
    assert not answer.found
    assert answer.text == NOT_FOUND_TEXT
    assert answer.citations == []


# ---- LLM answerer (the Anthropic client is always mocked) ----------------------------


def fake_response(text, stop_reason="end_turn"):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason=stop_reason)


def mock_client(response):
    client = MagicMock()
    client.beta.messages.create.return_value = response
    return client


def test_llm_answerer_sends_chunks_and_maps_markers_to_citations():
    client = mock_client(fake_response("Hotels are covered up to 180 dollars per night [2]."))
    answer = LLMAnswerer(client, model="claude-sonnet-5-5").answer("Hotel limit?", RESULTS)

    kwargs = client.beta.messages.create.call_args.kwargs
    assert kwargs["model"] == "claude-sonnet-5-5"
    assert "only the numbered document excerpts" in kwargs["system"]
    prompt = kwargs["messages"][0]["content"]
    assert 'document="travel.pdf" page="4"' in prompt and "Question: Hotel limit?" in prompt

    assert answer.found and answer.answerer == "llm"
    assert [(c.index, c.document_name, c.page) for c in answer.citations] == [(2, "travel.pdf", 4)]


def test_llm_not_in_documents_returns_not_found():
    client = mock_client(fake_response("not in the documents"))
    answer = LLMAnswerer(client).answer("Capital of Mars?", RESULTS)
    assert not answer.found and answer.citations == []


def test_llm_answer_without_markers_cites_all_retrieved_chunks():
    client = mock_client(fake_response("Sixteen weeks."))
    answer = LLMAnswerer(client).answer("Parental leave?", RESULTS)
    assert [c.index for c in answer.citations] == [1, 2]


def test_llm_ignores_out_of_range_markers():
    client = mock_client(fake_response("Sixteen weeks [1] [7]."))
    answer = LLMAnswerer(client).answer("Parental leave?", RESULTS)
    assert [c.index for c in answer.citations] == [1]


def test_llm_is_not_called_when_nothing_was_retrieved():
    client = MagicMock()
    answer = LLMAnswerer(client).answer("anything", [])
    assert not answer.found
    client.beta.messages.create.assert_not_called()


def test_llm_refusal_becomes_answerer_error():
    client = mock_client(fake_response("", stop_reason="refusal"))
    with pytest.raises(AnswererError):
        LLMAnswerer(client).answer("Parental leave?", RESULTS)


def test_llm_api_error_becomes_answerer_error():
    client = MagicMock()
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    client.beta.messages.create.side_effect = anthropic.APIConnectionError(request=request)
    with pytest.raises(AnswererError, match="Could not reach"):
        LLMAnswerer(client).answer("Parental leave?", RESULTS)
