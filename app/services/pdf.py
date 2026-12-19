"""PDF text extraction (per page) with pypdf."""

from __future__ import annotations

import io

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.errors import InvalidDocumentError
from app.services.text import normalize_whitespace

PDF_MAGIC = b"%PDF-"


def looks_like_pdf(data: bytes) -> bool:
    return data[:1024].lstrip().startswith(PDF_MAGIC)


_TERMINAL = tuple(".!?:;,")


def _clean_page_text(raw: str) -> str:
    """Join lines into one string. A short line with no closing punctuation is treated
    as a heading and given a full stop, so it does not merge into the next sentence."""
    lines = [normalize_whitespace(line) for line in raw.splitlines()]
    out = []
    for line in lines:
        if not line:
            continue
        if len(line) < 60 and not line.endswith(_TERMINAL):
            line += "."
        out.append(line)
    return " ".join(out)


def extract_pages(data: bytes) -> list[tuple[int, str]]:
    """Return [(page_number, text)] with 1-based page numbers. Raises InvalidDocumentError."""
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise InvalidDocumentError("Encrypted PDFs are not supported.")
        pages = [
            (i, _clean_page_text(page.extract_text() or ""))
            for i, page in enumerate(reader.pages, start=1)
        ]
    except InvalidDocumentError:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError) as exc:
        raise InvalidDocumentError(f"Could not read the PDF: {exc}") from exc

    if not pages:
        raise InvalidDocumentError("The PDF has no pages.")
    if not any(text for _, text in pages):
        raise InvalidDocumentError(
            "No text could be extracted. Scanned PDFs need OCR, which DocuAsk does not do yet."
        )
    return pages
