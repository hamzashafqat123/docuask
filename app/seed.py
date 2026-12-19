"""Seed command: writes the sample PDFs to sample_docs/ and indexes them.

    python -m app.seed            # add samples that are not indexed yet
    python -m app.seed --reset    # delete all documents first
"""

from __future__ import annotations

import argparse

from sqlalchemy import select

from app.config import BASE_DIR, Settings
from app.container import Container
from app.models import Document
from app.pdfgen import build_pdf
from app.sample_content import SAMPLES
from app.services.documents import DocumentService

SAMPLE_DIR = BASE_DIR / "sample_docs"


def write_sample_pdfs() -> dict[str, bytes]:
    SAMPLE_DIR.mkdir(exist_ok=True)
    files: dict[str, bytes] = {}
    for name, pages in SAMPLES.items():
        data = build_pdf(pages, title=name.removesuffix(".pdf").replace("-", " ").title())
        (SAMPLE_DIR / name).write_bytes(data)
        files[name] = data
    return files


def seed(settings: Settings, reset: bool = False) -> list[str]:
    container = Container(settings)
    files = write_sample_pdfs()
    added: list[str] = []
    with container.session_factory() as session:
        service = DocumentService(session, container.index, settings.chunk_size, settings.chunk_overlap)
        if reset:
            for doc, _ in service.list():
                service.delete(doc.id)
        existing = set(session.scalars(select(Document.name)))
        for name, data in files.items():
            if name not in existing:
                service.ingest(name, data, "application/pdf")
                added.append(name)
    return added


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed DocuAsk with sample PDFs.")
    parser.add_argument("--reset", action="store_true", help="delete all documents first")
    args = parser.parse_args()
    added = seed(Settings(), reset=args.reset)
    print(f"Sample PDFs written to {SAMPLE_DIR}")
    print(f"Indexed: {', '.join(added) if added else 'nothing new (samples already present)'}")


if __name__ == "__main__":
    main()
