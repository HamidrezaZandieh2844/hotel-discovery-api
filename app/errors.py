"""One error shape for the whole API: {"error": {"code", "message", "details"}}."""

import logging
from enum import StrEnum

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class ErrorCode(StrEnum):
    """Every value the "code" field of an error response can take."""

    VALIDATION_ERROR = "VALIDATION_ERROR"
    HOTEL_NOT_FOUND = "HOTEL_NOT_FOUND"
    ROUTE_NOT_FOUND = "ROUTE_NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    HTTP_ERROR = "HTTP_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"


# Errors the framework raises itself, such as an unknown path or a wrong method.
_FRAMEWORK_ERROR_CODES = {404: ErrorCode.ROUTE_NOT_FOUND, 405: ErrorCode.METHOD_NOT_ALLOWED}


class AppError(Exception):
    """An error the API reports on purpose, with its HTTP status and a stable code."""

    status_code = 500
    code = ErrorCode.INTERNAL_ERROR

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class HotelNotFound(AppError):
    status_code = 404
    code = ErrorCode.HOTEL_NOT_FOUND

    def __init__(self, hotel_id: str) -> None:
        super().__init__(f"No hotel with id '{hotel_id}'")


class ErrorDetail(BaseModel):
    field: str
    issue: str


class ErrorBody(BaseModel):
    code: ErrorCode
    message: str
    details: list[ErrorDetail]


class ErrorResponse(BaseModel):
    """The body of every error response."""

    error: ErrorBody


def error_response(
    status_code: int,
    code: ErrorCode,
    message: str,
    details: list[dict] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=details or []))
    return JSONResponse(status_code=status_code, content=body.model_dump(mode="json"), headers=headers)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, error: AppError) -> JSONResponse:
        if error.status_code >= 500:
            # A server fault raised on purpose is still a server fault: same rule as below.
            return internal_error(request, error)
        return error_response(error.status_code, error.code, error.message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
        # 400, not FastAPI's default 422: one status for every kind of bad input.
        details = [
            {
                # loc is ("query", "<parameter>"); the first part only says where it came from.
                "field": ".".join(str(part) for part in issue["loc"][1:]),
                "issue": issue["msg"],
            }
            for issue in error.errors()
        ]
        return error_response(400, ErrorCode.VALIDATION_ERROR, "Invalid request parameters", details)

    @app.exception_handler(StarletteHTTPException)
    async def handle_framework_error(request: Request, error: StarletteHTTPException) -> JSONResponse:
        code = _FRAMEWORK_ERROR_CODES.get(error.status_code, ErrorCode.HTTP_ERROR)
        # Keep the framework's headers: a 405 must say which methods are allowed.
        return error_response(error.status_code, code, str(error.detail), headers=error.headers)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, error: Exception) -> JSONResponse:
        return internal_error(request, error)


def internal_error(request: Request, error: Exception) -> JSONResponse:
    # The cause goes to the log, never to the caller.
    logger.error("Unhandled error on %s %s", request.method, request.url.path, exc_info=error)
    return error_response(500, ErrorCode.INTERNAL_ERROR, "Internal server error")
