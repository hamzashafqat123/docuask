from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.container import Container
from app.main import create_app
from app.pdfgen import build_pdf
from app.services.answering import LLMAnswerer
from tests.conftest import upload


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "version": "1.0.0", "documents": 0, "answerer": "extractive"}


def test_demo_page_and_openapi_are_served(client):
    page = client.get("/")
    assert page.status_code == 200 and "DocuAsk" in page.text
    spec = client.get("/openapi.json").json()
    assert {"/api/documents", "/api/ask", "/api/health", "/api/documents/{document_id}"} <= set(spec["paths"])
    assert client.get("/docs").status_code == 200


def test_upload_list_and_delete(client, handbook_pdf):
    res = upload(client, "handbook.pdf", handbook_pdf)
    assert res.status_code == 201
    doc = res.json()[0]
    assert doc["name"] == "handbook.pdf" and doc["page_count"] == 3 and doc["chunk_count"] >= 3

    listed = client.get("/api/documents").json()
    assert [d["id"] for d in listed] == [doc["id"]]
    assert listed[0]["chunk_count"] == doc["chunk_count"]

    assert client.delete(f"/api/documents/{doc['id']}").status_code == 204
    assert client.get("/api/documents").json() == []


def test_upload_multiple_files_in_one_request(client, handbook_pdf, expenses_pdf):
    res = client.post(
        "/api/documents",
        files=[
            ("files", ("a.pdf", handbook_pdf, "application/pdf")),
            ("files", ("b.pdf", expenses_pdf, "application/pdf")),
        ],
    )
    assert res.status_code == 201
    assert [d["name"] for d in res.json()] == ["a.pdf", "b.pdf"]


def test_ask_returns_answer_with_page_citation(client, handbook_pdf, expenses_pdf):
    upload(client, "handbook.pdf", handbook_pdf)
    upload(client, "travel.pdf", expenses_pdf)

    res = client.post("/api/ask", json={"question": "How long is parental leave?"})
    assert res.status_code == 200
    body = res.json()
    assert body["found"] is True and "16 weeks" in body["answer"]
    top = body["citations"][0]
    assert top["document_name"] == "handbook.pdf" and top["page"] == 2
    assert "16 weeks" in top["snippet"] and top["score"] > 0

    res = client.post("/api/ask", json={"question": "What is the hotel limit per night?"})
    top = res.json()["citations"][0]
    assert (top["document_name"], top["page"]) == ("travel.pdf", 2)


def test_ask_can_be_restricted_to_documents(client, handbook_pdf, expenses_pdf):
    hb = upload(client, "handbook.pdf", handbook_pdf).json()[0]
    upload(client, "travel.pdf", expenses_pdf)
    res = client.post("/api/ask", json={"question": "hotel per night", "document_ids": [hb["id"]]})
    assert all(c["document_id"] == hb["id"] for c in res.json()["citations"])


def test_deleted_document_is_removed_from_the_index(client, expenses_pdf):
    doc = upload(client, "travel.pdf", expenses_pdf).json()[0]
    assert client.post("/api/ask", json={"question": "hotel per night"}).json()["found"]
    client.delete(f"/api/documents/{doc['id']}")
    body = client.post("/api/ask", json={"question": "hotel per night"}).json()
    assert body["found"] is False and body["citations"] == []


def test_question_not_in_documents(client, handbook_pdf):
    upload(client, "handbook.pdf", handbook_pdf)
    body = client.post("/api/ask", json={"question": "What is the capital of Mars?"}).json()
    assert body["found"] is False
    assert body["answer"].startswith("Not in the documents")


# ---- validation and error format ------------------------------------------------------


def assert_problem(res, status):
    assert res.status_code == status
    assert res.headers["content-type"].startswith("application/problem+json")
    body = res.json()
    assert body["status"] == status and body["title"] and body["detail"]
    return body


def test_non_pdf_upload_is_rejected(client):
    body = assert_problem(upload(client, "notes.txt", b"hello", "text/plain"), 415)
    assert "not a PDF" in body["detail"]


def test_fake_pdf_extension_is_rejected(client):
    assert_problem(upload(client, "fake.pdf", b"this is not a pdf"), 415)


def test_pdf_without_text_is_rejected(client):
    assert_problem(upload(client, "blank.pdf", build_pdf([[]])), 422)


def test_too_large_upload_is_rejected(client, handbook_pdf):
    assert_problem(upload(client, "big.pdf", handbook_pdf + b"0" * 1_000_000), 413)


def test_upload_without_file_is_validation_error(client):
    assert_problem(client.post("/api/documents"), 422)


def test_empty_question_is_rejected(client):
    body = assert_problem(client.post("/api/ask", json={"question": ""}), 422)
    assert body["errors"][0]["field"] == "question"


def test_blank_question_is_rejected_with_clear_message(client):
    body = assert_problem(client.post("/api/ask", json={"question": "   "}), 422)
    assert body["errors"][0]["message"] == "Question must not be empty."


def test_top_k_out_of_range(client):
    assert_problem(client.post("/api/ask", json={"question": "hi", "top_k": 0}), 422)


def test_delete_unknown_document_is_404(client):
    assert_problem(client.delete("/api/documents/999"), 404)


def test_unknown_route_uses_problem_json(client):
    assert_problem(client.get("/api/nope"), 404)


# ---- the LLM answerer wired through the API (mocked client) ---------------------------


def test_ask_with_mocked_llm_answerer(settings, handbook_pdf):
    fake = MagicMock()
    fake.beta.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(type="text", text="Parental leave is 16 weeks [1].")], stop_reason="end_turn"
    )
    container = Container(settings, answerer=LLMAnswerer(fake))
    with TestClient(create_app(container=container)) as client:
        upload(client, "handbook.pdf", handbook_pdf)
        body = client.post("/api/ask", json={"question": "How long is parental leave?"}).json()
    assert body["answerer"] == "llm"
    assert body["citations"][0]["page"] == 2
    fake.beta.messages.create.assert_called_once()


def test_llm_failure_maps_to_502(settings, handbook_pdf):
    fake = MagicMock()
    fake.beta.messages.create.return_value = SimpleNamespace(content=[], stop_reason="refusal")
    container = Container(settings, answerer=LLMAnswerer(fake))
    with TestClient(create_app(container=container)) as client:
        upload(client, "handbook.pdf", handbook_pdf)
        assert_problem(client.post("/api/ask", json={"question": "parental leave"}), 502)
