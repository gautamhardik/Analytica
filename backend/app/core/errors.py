"""One JSON error shape for every failure, with no internals leaked."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError, TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException

from app.core.logging import request_id

logger = logging.getLogger("analytica")


def error_response(status: int, message: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse(
        {"success": False, "data": None, "message": message, "request_id": request_id.get()}, status, headers
    )


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
        return error_response(exc.status_code, str(exc.detail), exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = sorted({str(e["loc"][-1]) for e in exc.errors()})
        return error_response(422, f"Invalid value for: {', '.join(fields)}")

    @app.exception_handler(SQLAlchemyError)
    @app.exception_handler(PoolTimeoutError)
    async def database_error(_: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.error("Database error", exc_info=exc)
        return error_response(503, "The data warehouse is unavailable. Please try again shortly.",
                              {"Retry-After": "10"})

    @app.exception_handler(Exception)
    async def unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled error", exc_info=exc)
        return error_response(500, "An internal server error occurred.")
