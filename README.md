# DocuAsk

Ask questions about your PDFs and get answers that cite the exact page.

[![CI](https://github.com/hamzashafqat123/docuask/actions/workflows/ci.yml/badge.svg)](https://github.com/hamzashafqat123/docuask/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-0e4f4a.svg)](LICENSE)

![DocuAsk demo page](docs/screenshot.png)

Author: Hamza Shafqat · https://hamza-shafqat.pages.dev

## What it does

- Upload one or more PDFs. The text of every page is extracted, split into overlapping chunks and indexed.
- Ask a question in plain English. The most relevant chunks are found with BM25 ranking.
- Every answer comes with citations: document name, page number, the supporting snippet and a relevance score.
- Works fully offline by default. If `ANTHROPIC_API_KEY` is set, answers are written by Claude from the retrieved pages only.
- A one-page demo UI at `/` and interactive API docs at `/docs`.

## Why it's interesting

- **Citations are correct by construction.** Chunks never cross a page boundary, so every chunk, and therefore every citation, belongs to exactly one page. The answer text uses `[n]` markers that map one-to-one onto the returned citations.
- **Two seams for swapping components.** `Retriever` (BM25 today, embeddings later) and `Answerer` (extractive or LLM) are small protocols. The rest of the code depends only on them.
- **Retrieval written from scratch.** BM25 (k1 = 1.5, b = 0.75) is about 60 lines with no dependencies, so the ranking is easy to read and test. The index is rebuilt lazily from the database after an upload or delete.
- **The offline answer never makes anything up.** The extractive answerer quotes the sentences that best cover the question terms, weighting rare terms higher. If nothing matches, it says so.
- **The LLM answerer is grounded and fully mocked in tests.** Claude gets numbered excerpts and is told to cite them or reply "not in the documents". The client is injected, so the tests never touch the network. Errors use RFC 7807 `application/problem+json` throughout.

## Architecture

```mermaid
flowchart LR
    UI["Demo page (/)"] --> API
    Client["API client"] --> API
    subgraph App["FastAPI app"]
        API["api.py<br/>routes + DI"] --> DS["DocumentService"]
        API --> QA["QAService"]
        DS --> PDF["pdf.py<br/>pypdf, per page"]
        DS --> CH["chunking.py<br/>overlapping windows"]
        QA --> IM["IndexManager"]
        IM --> R{{"Retriever<br/>BM25Retriever"}}
        QA --> A{{"Answerer"}}
        A --> EX["ExtractiveAnswerer<br/>(offline default)"]
        A --> LLM["LLMAnswerer"]
    end
    DS --> DB[("SQLite / PostgreSQL<br/>documents, pages, chunks")]
    IM -. "loads chunks when stale" .-> DB
    LLM -. "only if ANTHROPIC_API_KEY" .-> Claude["Anthropic Messages API"]
```

The HTTP layer (`app/api.py`) only validates input and calls services. `DocumentService` owns ingestion: check the file, extract text per page, chunk, store, then mark the search index stale. `QAService` runs a question through the `Retriever` and hands the scored chunks to the `Answerer`. `Container` (`app/container.py`) is the composition root: it builds the engine, index and answerer once and FastAPI injects them per request, which is how the tests swap in a temporary database and a mocked LLM client.

## Tech stack

Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, pypdf, SQLite (PostgreSQL in Docker), Anthropic Python SDK (optional), pytest, ruff, GitHub Actions, Docker.

## API overview

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Status, version, document count and active answerer |
| POST | `/api/documents` | Upload one or more PDFs (`multipart/form-data`, field `files`) |
| GET | `/api/documents` | List documents with page and chunk counts |
| DELETE | `/api/documents/{id}` | Delete a document and remove it from the index |
| POST | `/api/ask` | Ask a question: `{"question": "...", "top_k": 5, "document_ids": [1]}` |
| GET | `/docs` | Swagger UI (OpenAPI JSON at `/openapi.json`) |
| GET | `/` | Demo page |

Example answer:

```json
{
  "question": "How long is parental leave?",
  "answer": "Parental leave is 16 weeks at full pay for every new parent, including adoptive parents. [1]",
  "answerer": "extractive",
  "found": true,
  "citations": [
    {"index": 1, "document_id": 1, "document_name": "kestrel-employee-handbook.pdf",
     "page": 2, "snippet": "Parental leave is 16 weeks at full pay ...", "score": 2.91}
  ]
}
```

Errors look like this (non-PDF upload):

```json
{"type": "/problems/unsupported-file", "title": "Unsupported Media Type", "status": 415,
 "detail": "'notes.txt' is not a PDF. Only .pdf files are accepted.", "instance": "/api/documents"}
```

## Run locally

Windows PowerShell, Python 3.12:

```powershell
cd docuask
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m app.seed
uvicorn app.main:create_app --factory --port 8101
```

Open http://localhost:8101 for the demo and http://localhost:8101/docs for the API docs.

`python -m app.seed` writes two sample PDFs for a fictional company (an employee handbook and an expense and travel policy) to `sample_docs/` and indexes them. Run `python -m app.seed --reset` to start from a clean database.

Configuration comes from environment variables (see `.env.example`). To use the LLM answerer:

```powershell
$env:ANTHROPIC_API_KEY = "<your key>"
uvicorn app.main:create_app --factory --port 8101
```

The default model is `claude-sonnet-5-5` (override with `ANTHROPIC_MODEL`). Set `DOCUASK_ANSWERER=extractive` to stay offline even when a key is set.

## Run tests

```powershell
.\.venv\Scripts\Activate.ps1
pytest
ruff check .
```

52 tests cover chunking, BM25 ranking, citation correctness, both answerers (the Anthropic client is always a mock), every endpoint through `TestClient`, and validation errors (non-PDF upload, fake PDF, PDF without text, oversize file, empty question, unknown document).

## Run with Docker

```powershell
docker compose up --build
```

This starts PostgreSQL and the app on port 8101, seeds the sample PDFs, and uses `DATABASE_URL=postgresql+psycopg://...`. To enable the LLM answerer, put `ANTHROPIC_API_KEY=...` in a `.env` file next to `docker-compose.yml`.

## Project structure

```
docuask/
├── app/
│   ├── main.py            # app factory, demo page route
│   ├── api.py             # routes and dependency injection
│   ├── container.py       # composition root (engine, index, answerer)
│   ├── config.py          # settings from environment variables
│   ├── db.py, models.py   # SQLAlchemy engine and ORM models
│   ├── schemas.py         # Pydantic request/response models
│   ├── errors.py          # RFC 7807 problem+json handlers
│   ├── pdfgen.py          # tiny pure-Python PDF writer (samples, tests)
│   ├── sample_content.py  # text of the sample handbook
│   ├── seed.py            # python -m app.seed
│   ├── services/
│   │   ├── pdf.py         # per-page text extraction
│   │   ├── chunking.py    # overlapping word windows per page
│   │   ├── retrieval.py   # Retriever protocol, BM25Retriever, IndexManager
│   │   ├── answering.py   # Answerer protocol, extractive and LLM answerers
│   │   ├── documents.py   # ingest, list, delete
│   │   ├── qa.py          # retrieve then answer
│   │   └── text.py        # tokenizer, sentence splitter
│   └── static/index.html  # demo page, no build step
├── tests/                 # pytest suite
├── Dockerfile, docker-compose.yml
├── .github/workflows/ci.yml
├── requirements.txt, requirements-dev.txt, pyproject.toml
└── .env.example, LICENSE
```

## What I'd add next

- An `EmbeddingRetriever` (and a hybrid BM25 + embeddings ranker) behind the same `Retriever` protocol, with a small evaluation set to compare them.
- OCR for scanned PDFs, which currently return a clear 422 error.
- Background ingestion with a job status endpoint for large files.
- Streaming LLM answers to the demo page.
- Persisting the search index instead of rebuilding it in memory on startup.
