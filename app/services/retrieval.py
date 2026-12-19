"""Retrieval. `Retriever` is the seam: BM25 is the offline default, and an
embeddings-based retriever only has to implement the same two methods."""

from __future__ import annotations

import math
import threading
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Protocol

from app.services.text import tokenize


@dataclass(frozen=True)
class ChunkRecord:
    chunk_id: int
    document_id: int
    document_name: str
    page_number: int
    text: str


@dataclass(frozen=True)
class ScoredChunk:
    chunk: ChunkRecord
    score: float


class Retriever(Protocol):
    def index(self, chunks: Sequence[ChunkRecord]) -> None:
        """Replace the indexed corpus."""

    def search(
        self, query: str, k: int = 5, document_ids: Iterable[int] | None = None
    ) -> list[ScoredChunk]:
        """Return up to k chunks with score > 0, best first."""


class BM25Retriever:
    """Okapi BM25 over chunk tokens, implemented directly (no dependencies)."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self._chunks: list[ChunkRecord] = []
        self._term_freqs: list[Counter[str]] = []
        self._lengths: list[int] = []
        self._idf: dict[str, float] = {}
        self._avg_len = 0.0

    def index(self, chunks: Sequence[ChunkRecord]) -> None:
        self._chunks = list(chunks)
        self._term_freqs = [Counter(tokenize(c.text)) for c in self._chunks]
        self._lengths = [sum(tf.values()) for tf in self._term_freqs]
        n = len(self._chunks)
        self._avg_len = (sum(self._lengths) / n) if n else 0.0
        doc_freq: Counter[str] = Counter()
        for tf in self._term_freqs:
            doc_freq.update(tf.keys())
        # BM25+ style idf that is always positive, so common terms never subtract score.
        self._idf = {t: math.log((n - df + 0.5) / (df + 0.5) + 1.0) for t, df in doc_freq.items()}

    def idf(self, term: str) -> float:
        return self._idf.get(term, 0.0)

    def score(self, query_terms: Sequence[str], i: int) -> float:
        tf = self._term_freqs[i]
        length_norm = 1 - self.b + self.b * (self._lengths[i] / self._avg_len if self._avg_len else 0)
        total = 0.0
        for term in query_terms:
            f = tf.get(term, 0)
            if f:
                total += self.idf(term) * (f * (self.k1 + 1)) / (f + self.k1 * length_norm)
        return total

    def search(
        self, query: str, k: int = 5, document_ids: Iterable[int] | None = None
    ) -> list[ScoredChunk]:
        terms = list(dict.fromkeys(tokenize(query)))  # dedupe, keep order
        if not terms or not self._chunks:
            return []
        allowed = set(document_ids) if document_ids is not None else None
        scored = [
            ScoredChunk(chunk, round(s, 4))
            for i, chunk in enumerate(self._chunks)
            if (allowed is None or chunk.document_id in allowed)
            and (s := self.score(terms, i)) > 0
        ]
        scored.sort(key=lambda sc: (-sc.score, sc.chunk.chunk_id))
        return scored[:k]


class IndexManager:
    """Keeps a retriever in sync with the database. Writes mark the index stale;
    the next search rebuilds it once. Thread-safe for the sync FastAPI worker pool."""

    def __init__(self, retriever: Retriever, loader: Callable[[], Sequence[ChunkRecord]]) -> None:
        self.retriever = retriever
        self._loader = loader
        self._stale = True
        self._lock = threading.Lock()

    def invalidate(self) -> None:
        with self._lock:
            self._stale = True

    def search(
        self, query: str, k: int = 5, document_ids: Iterable[int] | None = None
    ) -> list[ScoredChunk]:
        with self._lock:
            if self._stale:
                self.retriever.index(self._loader())
                self._stale = False
            return self.retriever.search(query, k, document_ids)
