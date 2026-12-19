"""Split page text into overlapping word windows. Chunks never cross a page boundary,
so every chunk (and therefore every citation) belongs to exactly one page."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TextChunk:
    page_number: int
    position: int
    text: str


def chunk_page(text: str, page_number: int, chunk_size: int = 120, overlap: int = 30) -> list[TextChunk]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not 0 <= overlap < chunk_size:
        raise ValueError("overlap must be >= 0 and smaller than chunk_size")

    words = text.split()
    if not words:
        return []

    step = chunk_size - overlap
    chunks: list[TextChunk] = []
    start = 0
    while True:
        window = words[start : start + chunk_size]
        chunks.append(TextChunk(page_number, len(chunks), " ".join(window)))
        if start + chunk_size >= len(words):
            break
        start += step
    return chunks


def chunk_pages(
    pages: list[tuple[int, str]], chunk_size: int = 120, overlap: int = 30
) -> list[TextChunk]:
    """Chunk a list of (page_number, text) pairs."""
    result: list[TextChunk] = []
    for page_number, text in pages:
        result.extend(chunk_page(text, page_number, chunk_size, overlap))
    return result
