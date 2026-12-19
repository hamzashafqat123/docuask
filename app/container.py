"""Composition root: builds the engine, index and answerer once per app instance."""

from __future__ import annotations

from app.config import Settings
from app.db import Base, make_engine, make_session_factory
from app.services.answering import Answerer, ExtractiveAnswerer, LLMAnswerer
from app.services.documents import make_chunk_loader
from app.services.retrieval import BM25Retriever, IndexManager, Retriever


def build_answerer(settings: Settings) -> Answerer:
    if settings.use_llm:
        import anthropic

        return LLMAnswerer(anthropic.Anthropic(api_key=settings.anthropic_api_key), settings.anthropic_model)
    return ExtractiveAnswerer()


class Container:
    def __init__(
        self,
        settings: Settings,
        retriever: Retriever | None = None,
        answerer: Answerer | None = None,
    ) -> None:
        self.settings = settings
        self.engine = make_engine(settings.database_url)
        Base.metadata.create_all(self.engine)
        self.session_factory = make_session_factory(self.engine)
        self.index = IndexManager(retriever or BM25Retriever(), make_chunk_loader(self.session_factory))
        self.answerer = answerer or build_answerer(settings)
