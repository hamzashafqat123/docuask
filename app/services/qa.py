"""Question answering use case: retrieve, then answer."""

from __future__ import annotations

from app.services.answering import Answer, Answerer
from app.services.retrieval import IndexManager


class QAService:
    def __init__(self, index: IndexManager, answerer: Answerer) -> None:
        self.index = index
        self.answerer = answerer

    def ask(self, question: str, top_k: int = 5, document_ids: list[int] | None = None) -> Answer:
        results = self.index.search(question, k=top_k, document_ids=document_ids)
        return self.answerer.answer(question, results)
