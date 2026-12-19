import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.config import get_settings
from app.db import check_database
from app.errors import register_error_handlers
from app.logging_config import configure_logging, request_id_var

log = logging.getLogger("app.request")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title="YCCE ED-04 Student Development ERP", version=__version__)
    register_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    from app.routers import (
        audit,
        auth,
        development,
        judge,
        mentoring,
        mentors,
        planner,
        reports,
        risk,
        schedule,
        students,
        workflows,
    )

    for router in (
        auth.router,
        students.router,
        mentors.router,
        risk.router,
        schedule.router,
        mentoring.router,
        workflows.router,
        development.router,
        planner.router,
        reports.router,
        audit.router,
        judge.router,
        
    ):
        app.include_router(router, prefix="/api/v1")

    from app.routers import assistant, documents
    from app.routers import assistant, documents, notifications, timetables
    for extra in (assistant.router, documents.router, notifications.router, timetables.router):
        app.include_router(extra, prefix="/api/v1")
    for extra in (assistant.router, documents.router):
        app.include_router(extra, prefix="/api/v1")
    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        token = request_id_var.set(rid)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            ms = (time.perf_counter() - start) * 1000
            log.info("%s %s %.1fms", request.method, request.url.path, ms)
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = rid
        return response

    @app.get("/health", tags=["system"])
    def health():
        db_ok = check_database()
        body = {
            "status": "ok" if db_ok else "unhealthy",
            "database": "up" if db_ok else "down",
            "version": __version__,
            "environment": settings.app_env,
        }
        return JSONResponse(body, status_code=200 if db_ok else 503)

    return app



app = create_app()
