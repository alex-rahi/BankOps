"""FastAPI middleware, exception handlers, health, and metrics."""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.exceptions import HTTPException as StarletteHTTPException

from securebank_common.config import Settings
from securebank_common.context import correlation_id
from securebank_common.db import check_database
from securebank_common.errors import APIError, error_body
from securebank_common.logging import configure_logging
from securebank_common.redis_client import rate_limit

REQUESTS = Counter(
    "securebank_http_requests_total",
    "HTTP requests",
    ["service", "method", "status"],
)
LATENCY = Histogram(
    "securebank_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["service", "method"],
)


def install_common(
    app: FastAPI,
    settings: Settings,
    ready_checks: Callable[[], dict] | None = None,
    include_root: bool = True,
) -> None:
    logger = configure_logging(settings.service_name, settings.log_level)
    app.state.logger = logger
    origins = [item.strip() for item in settings.cors_origins.split(",") if item.strip()]
    cors_kwargs = {
        "allow_credentials": False,
        "allow_methods": ["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        "allow_headers": ["Authorization", "Content-Type", "Idempotency-Key", "X-Correlation-ID", "X-Service-Token", "X-Ops-Token"],
    }
    if settings.environment in {"local", "test"}:
        cors_kwargs["allow_origin_regex"] = r"https?://(localhost|127\.0\.0\.1)(:\d+)?"
    else:
        cors_kwargs["allow_origins"] = origins
    app.add_middleware(CORSMiddleware, **cors_kwargs)

    @app.middleware("http")
    async def bind_context(request: Request, call_next):
        cid = request.headers.get("x-correlation-id") or str(uuid.uuid4())
        token = correlation_id.set(cid)
        started = time.perf_counter()
        try:
            try:
                response = await call_next(request)
            except Exception:
                logger.exception("unhandled request failure")
                response = JSONResponse(
                    status_code=500,
                    content=error_body("INTERNAL_ERROR", "Unexpected error", cid),
                )
            duration = time.perf_counter() - started
            response.headers["X-Correlation-ID"] = cid
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Cache-Control"] = "no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
            REQUESTS.labels(settings.service_name, request.method, str(response.status_code)).inc()
            LATENCY.labels(settings.service_name, request.method).observe(duration)
            logger.info(
                "request completed",
                extra={
                    "event": "request",
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": round(duration * 1000, 2),
                },
            )
            return response
        finally:
            correlation_id.reset(token)

    @app.exception_handler(APIError)
    async def handle_api_error(request: Request, exc: APIError):
        cid = request.headers.get("x-correlation-id") or correlation_id.get() or ""
        return JSONResponse(
            status_code=exc.status,
            content=error_body(exc.code, exc.message, cid, exc.details),
            headers={"X-Correlation-ID": cid},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError):
        cid = request.headers.get("x-correlation-id") or correlation_id.get() or ""
        details = []
        for item in exc.errors():
            details.append({"loc": [str(part) for part in item.get("loc", [])], "msg": item.get("msg", "")})
        return JSONResponse(
            status_code=422,
            content=error_body("VALIDATION_ERROR", "Request validation failed", cid, {"errors": details}),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(request: Request, exc: StarletteHTTPException):
        cid = request.headers.get("x-correlation-id") or correlation_id.get() or ""
        code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
        return JSONResponse(status_code=exc.status_code, content=error_body(code, str(exc.detail), cid))

    @app.get("/health", tags=["operations"])
    def health():
        return {"status": "ok", "service": settings.service_name, "environment": settings.environment}

    @app.get("/ready", tags=["operations"])
    def ready():
        checks = {"database": "ok", "redis": "ok"}
        try:
            check_database(app.state.engine)
        except Exception:
            checks["database"] = "failed"
        try:
            if app.state.redis.ping() is False:
                checks["redis"] = "failed"
        except Exception:
            checks["redis"] = "failed"
        if ready_checks:
            checks.update(ready_checks())
        ok = all(value == "ok" for value in checks.values())
        return JSONResponse(
            status_code=200 if ok else 503,
            content={"status": "ready" if ok else "not_ready", "service": settings.service_name, "checks": checks},
        )

    @app.get("/metrics", tags=["operations"])
    def metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    if include_root:

        @app.get("/", tags=["operations"])
        def root(request: Request):
            payload = {
                "service": settings.service_name,
                "docs": "/docs",
                "openapi": "/openapi.json",
                "simulated": True,
                "note": "Synthetic portfolio data. This is not a licensed bank.",
            }
            if "text/html" not in request.headers.get("accept", ""):
                return payload
            links = [
                ("/docs", "API documentation"),
                ("/openapi.json", "OpenAPI specification"),
            ]
            if settings.environment in {"local", "test"}:
                links.extend(
                    [
                        ("http://127.0.0.1:8081", "Mobile app"),
                        ("http://127.0.0.1:8090", "Operations dashboard"),
                    ]
                )
            items = "".join(f'<li><a href="{href}">{label}</a></li>' for href, label in links)
            page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>SecureBank API</title>
  <style>
    body {{ margin: 0; background: #12151c; color: #f4efe6; font-family: Georgia, serif; }}
    main {{ max-width: 36rem; margin: 4rem auto; padding: 0 1.25rem; }}
    a {{ color: #d08a4c; }}
    .note {{ color: #b7b1a6; }}
  </style>
</head>
<body>
  <main>
    <p class="note">Synthetic portfolio data. This is not a licensed bank.</p>
    <h1>SecureBank {settings.service_name}</h1>
    <p>This address is the API.</p>
    <ul>{items}</ul>
  </main>
</body>
</html>"""
            return HTMLResponse(page)


def enforce_rate_limit(store, settings: Settings, bucket: str, identity: str, limit: int, window: int) -> None:
    count = rate_limit(store, f"rl:{bucket}:{identity}", limit, window)
    if count > limit:
        raise APIError(
            429,
            "RATE_LIMITED",
            "Too many requests. Try again later.",
            {"limit": limit, "window_seconds": window},
        )
