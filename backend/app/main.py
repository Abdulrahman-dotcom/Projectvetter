import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.api import (
    auth,
    billing,
    chapters,
    coach,
    compile,
    config,
    exports,
    feedback,
    health,
    panel_questions,
    profile,
    projects,
    reports,
    submit,
)
from app.config import get_settings, validate_production_settings
from app.logging import REQUEST_ID_HEADER, RequestIdMiddleware, configure_logging
from app.monitoring import capture_exception

API_PREFIX = "/api/v1"
logger = logging.getLogger("projectvetter.main")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        return response


def create_app() -> FastAPI:
    settings = get_settings()
    validate_production_settings(settings)
    configure_logging(settings.log_level)

    app = FastAPI(
        title="ProjectVetter AI API",
        version="0.1.0",
        docs_url=f"{API_PREFIX}/docs" if settings.environment != "production" else None,
        openapi_url=f"{API_PREFIX}/openapi.json",
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", REQUEST_ID_HEADER],
        expose_headers=[REQUEST_ID_HEADER, "Content-Disposition"],
    )
    app.include_router(health.router)
    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(config.router, prefix=API_PREFIX)
    app.include_router(profile.router, prefix=API_PREFIX)
    app.include_router(projects.router, prefix=API_PREFIX)
    app.include_router(chapters.router, prefix=API_PREFIX)
    app.include_router(reports.router, prefix=API_PREFIX)
    app.include_router(coach.router, prefix=API_PREFIX)
    app.include_router(billing.router, prefix=API_PREFIX)
    app.include_router(submit.router, prefix=API_PREFIX)
    app.include_router(exports.router, prefix=API_PREFIX)
    app.include_router(panel_questions.router, prefix=API_PREFIX)
    app.include_router(compile.router, prefix=API_PREFIX)
    app.include_router(feedback.router, prefix=API_PREFIX)

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        await capture_exception(
            exc,
            settings,
            method=request.method,
            path=request.url.path,
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "Something went wrong on our side. Please try again shortly."},
        )

    return app


app = create_app()
