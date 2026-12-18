"""Consistent JSON error bodies: {"detail": "<message>", "request_id": "<id>"}.

Validation errors (422) additionally carry an "errors" list. Unexpected errors return a
generic 500 message and never leak internals; the real error is only written to the log.
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.logging_config import request_id_var

log = logging.getLogger(__name__)


def _body(detail: str, **extra) -> dict:
    return {"detail": detail, "request_id": request_id_var.get(), **extra}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_exc(_: Request, exc: StarletteHTTPException):
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return JSONResponse(_body(detail), status_code=exc.status_code, headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def validation_exc(_: Request, exc: RequestValidationError):
        errors = [
            {"loc": [str(p) for p in e.get("loc", [])], "msg": e.get("msg", "invalid")}
            for e in exc.errors()
        ]
        return JSONResponse(_body("Validation failed", errors=errors), status_code=422)

    @app.exception_handler(Exception)
    async def unhandled_exc(_: Request, exc: Exception):
        log.exception("unhandled error: %s", type(exc).__name__)
        return JSONResponse(_body("Internal server error"), status_code=500)
