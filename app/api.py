"""HTTP layer: thin route handlers that delegate to services via dependency injection."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app import __version__
from app.container import Container
from app.errors import UnsupportedFileError
from app.schemas import AskRequest, AskResponse, Citation, DocumentOut, HealthOut
from app.services.documents import DocumentService
from app.services.qa import QAService

router = APIRouter(prefix="/api")

PROBLEM = {"content": {"application/problem+json": {}}}


def get_container(request: Request) -> Container:
    return request.app.state.container


def get_session(container: Annotated[Container, Depends(get_container)]) -> Iterator[Session]:
    with container.session_factory() as session:
        yield session


def get_document_service(
    container: Annotated[Container, Depends(get_container)],
    session: Annotated[Session, Depends(get_session)],
) -> DocumentService:
    s = container.settings
    return DocumentService(session, container.index, s.chunk_size, s.chunk_overlap, s.max_upload_bytes)


def get_qa_service(container: Annotated[Container, Depends(get_container)]) -> QAService:
    return QAService(container.index, container.answerer)


DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]


@router.get("/health", response_model=HealthOut, tags=["system"])
def health(container: Annotated[Container, Depends(get_container)], docs: DocumentServiceDep) -> HealthOut:
    return HealthOut(
        status="ok", version=__version__, documents=docs.count(), answerer=container.answerer.name
    )


@router.post(
    "/documents",
    response_model=list[DocumentOut],
    status_code=status.HTTP_201_CREATED,
    tags=["documents"],
    summary="Upload one or more PDFs",
    responses={413: PROBLEM, 415: PROBLEM, 422: PROBLEM},
)
def upload_documents(
    docs: DocumentServiceDep,
    files: Annotated[list[UploadFile], File(description="One or more PDF files.")],
) -> list[DocumentOut]:
    # Sync handler on purpose: PDF parsing is CPU work, so it runs in the worker thread pool.
    if not files:
        raise UnsupportedFileError("No file was uploaded.")
    payloads = [(f.filename or "", f.file.read(), f.content_type) for f in files]
    created = []
    for filename, data, content_type in payloads:
        document, chunk_count = docs.ingest(filename, data, content_type)
        created.append(DocumentOut.model_validate(document).model_copy(update={"chunk_count": chunk_count}))
    return created


@router.get("/documents", response_model=list[DocumentOut], tags=["documents"], summary="List documents")
def list_documents(docs: DocumentServiceDep) -> list[DocumentOut]:
    return [
        DocumentOut.model_validate(doc).model_copy(update={"chunk_count": n}) for doc, n in docs.list()
    ]


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["documents"],
    summary="Delete a document and its index entries",
    responses={404: PROBLEM},
)
def delete_document(document_id: int, docs: DocumentServiceDep) -> Response:
    docs.delete(document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/ask",
    response_model=AskResponse,
    tags=["questions"],
    summary="Ask a question; the answer cites document and page",
    responses={422: PROBLEM, 502: PROBLEM},
)
def ask(body: AskRequest, qa: Annotated[QAService, Depends(get_qa_service)]) -> AskResponse:
    answer = qa.ask(body.question, body.top_k, body.document_ids)
    return AskResponse(
        question=body.question,
        answer=answer.text,
        answerer=answer.answerer,
        found=answer.found,
        citations=[Citation(**vars(c)) for c in answer.citations],
    )
