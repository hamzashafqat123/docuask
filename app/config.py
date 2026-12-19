"""Application settings, read from environment variables (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw not in (None, "") else default


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'data' / 'docuask.db').as_posix()}"
        )
    )
    anthropic_api_key: str | None = field(
        default_factory=lambda: os.getenv("ANTHROPIC_API_KEY") or None
    )
    anthropic_model: str = field(
        default_factory=lambda: os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")
    )
    # "auto" uses the LLM when a key is set, "extractive" forces the offline answerer.
    answerer: str = field(default_factory=lambda: os.getenv("DOCUASK_ANSWERER", "auto"))
    chunk_size: int = field(default_factory=lambda: _int_env("DOCUASK_CHUNK_SIZE", 120))
    chunk_overlap: int = field(default_factory=lambda: _int_env("DOCUASK_CHUNK_OVERLAP", 30))
    max_upload_bytes: int = field(
        default_factory=lambda: _int_env("DOCUASK_MAX_UPLOAD_BYTES", 10 * 1024 * 1024)
    )

    @property
    def use_llm(self) -> bool:
        return self.answerer != "extractive" and bool(self.anthropic_api_key)
