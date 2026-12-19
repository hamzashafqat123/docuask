"""RFC 7807 problem+json error responses for every error the API returns."""

from __future__ import annotations

from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

PROBLEM_JSON = "application/problem+json"


class AppError(Exception):
    """A domain error that maps directly to a problem+json response."""

    def __init__(self, status: int, title: str, detail: str, type_: str = "about:blank") -> None:
        super().__init__(detail)
        self.status = status
        self.title = title
        self.detail = detail
        self.type = type_


class NotFoundError(AppError):
    def __init__(self, detail: str) -> None:
        super().__init__(404, "Not Found", detail, "/problems/not-found")


class UnsupportedFileError(AppError):
    def __init__(self, detail: str) -> None:
        super().__init__(415, "Unsupported Media Type", detail, "/problems/unsupported-file")


class InvalidDocumentError(AppError):
    def __init__(self, detail: str) -> None:
        super().__init__(422, "Invalid Document", detail, "/problems/invalid-document")


class FileTooLargeError(AppError):
    def __init__(self, detail: str) -> None:
        super().__init__(413, "Payload Too Large", detail, "/problems/file-too-large")


class AnswererError(AppError):
    def __init__(self, detail: str) -> None:
        super().__init__(502, "Answer Service Error", detail, "/problems/answerer-error")


def problem(
    request: Request, status: int, title: str, detail: str, type_: str = "about:blank", **extra: Any
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": type_,
        "title": title,
        "status": status,
        "detail": detail,
        "instance": request.url.path,
        **extra,
    }
    return JSONResponse(body, status_code=status, media_type=PROBLEM_JSON)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        return problem(request, exc.status, exc.title, exc.detail, exc.type)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {
                "field": ".".join(str(p) for p in err.get("loc", ()) if p != "body"),
                "message": str(err.get("msg", "")).removeprefix("Value error, "),
            }
            for err in exc.errors()
        ]
        return problem(
            request,
            422,
            "Validation Error",
            "The request is invalid. See 'errors' for details.",
            "/problems/validation-error",
            errors=errors,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        title = HTTPStatus(exc.status_code).phrase
        return problem(request, exc.status_code, title, str(exc.detail))
