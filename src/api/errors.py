import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.utils import is_body_allowed_for_status_code
from starlette.exceptions import HTTPException

logger = logging.getLogger("uvicorn.error")


class ProblemError(HTTPException):
    def __init__(self, *, type: str, title: str, status: int, detail: str) -> None:
        """Initialize an HTTP problem with its type, title, status, and detail."""
        if not 400 <= status <= 599:
            raise ValueError("ProblemError status must be between 400 and 599")
        super().__init__(status_code=status, detail=detail)
        self.type = type
        self.title = title


def register_error_handlers(app: FastAPI) -> None:
    """Register problem-detail handlers for HTTP and application errors."""

    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException) -> Response:
        """Return an HTTP error as a problem detail when a body is allowed."""
        if exc.status_code >= 500:
            logger.error(
                "HTTP error: method=%s path=%s status=%s",
                request.method,
                request.url.path,
                exc.status_code,
            )
        else:
            logger.info(
                "HTTP error: method=%s path=%s status=%s",
                request.method,
                request.url.path,
                exc.status_code,
            )

        if not is_body_allowed_for_status_code(exc.status_code):
            return Response(status_code=exc.status_code, headers=exc.headers)

        try:
            title = HTTPStatus(exc.status_code).phrase
        except ValueError:
            title = "HTTP error"

        problem_type = "about:blank"
        if isinstance(exc, ProblemError):
            problem_type = exc.type
            title = exc.title
        detail = (
            exc.detail
            if exc.status_code < 500 and isinstance(exc.detail, str)
            else title
        )
        return JSONResponse(
            status_code=exc.status_code,
            headers=exc.headers,
            media_type="application/problem+json",
            content={
                "type": problem_type,
                "title": title,
                "status": exc.status_code,
                "detail": detail,
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Return request validation errors as a problem detail."""
        logger.info(
            "Request validation failed: method=%s path=%s status=422",
            request.method,
            request.url.path,
        )
        return JSONResponse(
            status_code=422,
            media_type="application/problem+json",
            content={
                "type": "urn:rideshare:problem:validation-error",
                "title": "Request validation failed",
                "status": 422,
                "errors": [
                    {
                        "location": list(error["loc"]),
                        "detail": error["msg"].removeprefix("Value error, "),
                    }
                    for error in exc.errors()
                ],
            },
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        """Log an unhandled exception and return a generic server error."""
        logger.error(
            "Unhandled request error: method=%s path=%s",
            request.method,
            request.url.path,
            exc_info=(type(exc), exc, exc.__traceback__),
        )
        return JSONResponse(
            status_code=500,
            media_type="application/problem+json",
            content={
                "type": "about:blank",
                "title": "Internal Server Error",
                "status": 500,
                "detail": "An unexpected error occurred.",
            },
        )
