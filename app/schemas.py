"""Pydantic request/response models (the public API contract)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    page_count: int
    size_bytes: int
    chunk_count: int = 0
    created_at: datetime


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000, examples=["How many vacation days do I get?"])
    top_k: int = Field(5, ge=1, le=20, description="How many chunks to retrieve.")
    document_ids: list[int] | None = Field(
        None, description="Restrict the search to these documents. Omit to search all."
    )

    @field_validator("question")
    @classmethod
    def question_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Question must not be empty.")
        return value


class Citation(BaseModel):
    index: int = Field(..., description="Marker number used in the answer text, e.g. [1].")
    document_id: int
    document_name: str
    page: int
    snippet: str
    score: float


class AskResponse(BaseModel):
    question: str
    answer: str
    answerer: str = Field(..., description="Which answerer produced this: 'extractive' or 'llm'.")
    found: bool = Field(..., description="False when the documents do not contain an answer.")
    citations: list[Citation]


class HealthOut(BaseModel):
    status: str
    version: str
    documents: int
    answerer: str
