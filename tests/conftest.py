from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.container import Container
from app.main import create_app
from app.pdfgen import build_pdf
from app.sample_content import SAMPLES


@pytest.fixture(autouse=True)
def _no_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never talk to Anthropic, even if the developer has a key exported."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        anthropic_api_key=None,
        answerer="extractive",
        max_upload_bytes=1_000_000,
    )


@pytest.fixture
def container(settings: Settings) -> Container:
    return Container(settings)


@pytest.fixture
def client(container: Container) -> TestClient:
    with TestClient(create_app(container=container)) as c:
        yield c


@pytest.fixture
def handbook_pdf() -> bytes:
    return build_pdf(SAMPLES["kestrel-employee-handbook.pdf"], "Handbook")


@pytest.fixture
def expenses_pdf() -> bytes:
    return build_pdf(SAMPLES["kestrel-expense-travel-policy.pdf"], "Expenses")


def upload(client: TestClient, name: str, data: bytes, content_type: str = "application/pdf"):
    return client.post("/api/documents", files=[("files", (name, data, content_type))])
