"""FastAPI application factory. Run with: uvicorn app.main:create_app --factory --port 8101"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app import __version__
from app.api import router
from app.config import Settings
from app.container import Container
from app.errors import register_error_handlers

STATIC_DIR = Path(__file__).parent / "static"


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    app = FastAPI(
        title="DocuAsk",
        version=__version__,
        description=(
            "Ask questions about your PDFs and get answers that cite the exact page. "
            "Errors use RFC 7807 `application/problem+json`."
        ),
    )
    app.state.container = container or Container(settings or Settings())
    register_error_handlers(app)
    app.include_router(router)

    @app.get("/", include_in_schema=False)
    def demo_page() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html")

    return app
