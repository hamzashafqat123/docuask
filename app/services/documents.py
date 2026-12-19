"""Document use cases: ingest a PDF, list, delete. Also loads chunks for the index."""

from __future__ import annotations

from pathlib import PurePath

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.errors import FileTooLargeError, NotFoundError, UnsupportedFileError
from app.models import Chunk, Document, Page
from app.services.chunking import chunk_pages
from app.services.pdf import extract_pages, looks_like_pdf
from app.services.retrieval import ChunkRecord, IndexManager

ALLOWED_CONTENT_TYPES = {"application/pdf", "application/x-pdf", "application/octet-stream", ""}


class DocumentService:
    def __init__(
        self,
        session: Session,
        index: IndexManager,
        chunk_size: int = 120,
        chunk_overlap: int = 30,
        max_upload_bytes: int = 10 * 1024 * 1024,
    ) -> None:
        self.session = session
        self.index = index
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.max_upload_bytes = max_upload_bytes

    def ingest(self, filename: str, data: bytes, content_type: str | None = None) -> tuple[Document, int]:
        name = PurePath(filename or "document.pdf").name[:255]
        if not name.lower().endswith(".pdf") or (content_type or "") not in ALLOWED_CONTENT_TYPES:
            raise UnsupportedFileError(f"'{name}' is not a PDF. Only .pdf files are accepted.")
        if len(data) > self.max_upload_bytes:
            raise FileTooLargeError(
                f"'{name}' is {len(data)} bytes; the limit is {self.max_upload_bytes} bytes."
            )
        if not looks_like_pdf(data):
            raise UnsupportedFileError(f"'{name}' does not contain PDF data.")

        pages = extract_pages(data)
        chunks = chunk_pages(pages, self.chunk_size, self.chunk_overlap)

        document = Document(name=name, page_count=len(pages), size_bytes=len(data))
        document.pages = [Page(number=n, text=t) for n, t in pages]
        document.chunks = [
            Chunk(page_number=c.page_number, position=c.position, text=c.text) for c in chunks
        ]
        self.session.add(document)
        self.session.commit()
        self.index.invalidate()
        return document, len(chunks)

    def list(self) -> list[tuple[Document, int]]:
        counts = (
            select(Chunk.document_id, func.count(Chunk.id).label("n"))
            .group_by(Chunk.document_id)
            .subquery()
        )
        rows = self.session.execute(
            select(Document, func.coalesce(counts.c.n, 0))
            .outerjoin(counts, counts.c.document_id == Document.id)
            .order_by(Document.created_at.desc(), Document.id.desc())
        ).all()
        return [(doc, int(n)) for doc, n in rows]

    def count(self) -> int:
        return int(self.session.scalar(select(func.count(Document.id))) or 0)

    def delete(self, document_id: int) -> None:
        document = self.session.get(Document, document_id)
        if document is None:
            raise NotFoundError(f"Document {document_id} does not exist.")
        self.session.delete(document)
        self.session.commit()
        self.index.invalidate()


def make_chunk_loader(session_factory: sessionmaker):  # type: ignore[no-untyped-def]
    """Return a callable that reads every chunk with its document name (used by IndexManager)."""

    def load() -> list[ChunkRecord]:
        with session_factory() as session:
            rows = session.execute(
                select(Chunk.id, Chunk.document_id, Document.name, Chunk.page_number, Chunk.text)
                .join(Document, Document.id == Chunk.document_id)
                .order_by(Chunk.id)
            ).all()
        return [ChunkRecord(*row) for row in rows]

    return load
