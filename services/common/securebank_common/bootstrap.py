"""Database initialization used by service startup and tests."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from sqlalchemy.orm import Session

from securebank_common.config import Settings
from securebank_common.db import make_engine, make_session_factory
from securebank_common.errors import APIError
from securebank_common.redis_client import build_redis
from securebank_common.security import Principal, authenticate

UNSAFE_SECRETS = {
    "",
    "change-me",
    "local-dev-only-change-me",
    "local-dev-internal-token",
    "local-ops-demo-token",
    "test-secret-value-not-production",
    "test-internal-token-value",
}


def attach_state(app: FastAPI, settings: Settings, redis_store=None, base=None) -> None:
    engine = make_engine(settings.database_url)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.redis = build_redis(settings.redis_url, shared=redis_store)
    app.state.base = base
    app.state.bootstrapped = False


def assert_runtime_safety(settings: Settings) -> None:
    if settings.environment not in {"staging", "production"}:
        return
    if settings.demo_mode:
        raise RuntimeError("DEMO_MODE must be disabled in staging and production")
    if settings.jwt_secret in UNSAFE_SECRETS or len(settings.jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET must come from a secret manager in staging and production")
    if settings.internal_service_token in UNSAFE_SECRETS or len(settings.internal_service_token) < 24:
        raise RuntimeError("INTERNAL_SERVICE_TOKEN must come from a secret manager in staging and production")
    if settings.database_url.startswith("sqlite"):
        raise RuntimeError("SQLite is only supported for local development and tests")


def bootstrap(app: FastAPI, seed_fn=None) -> None:
    if app.state.bootstrapped:
        return
    app.state.base.metadata.create_all(app.state.engine)
    if app.state.settings.seed_on_start and seed_fn is not None:
        seed_fn(app)
    app.state.bootstrapped = True


def build_lifespan(seed_fn: Callable | None):
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        bootstrap(app, seed_fn)
        yield

    return lifespan


def get_db(request: Request):
    db: Session = request.app.state.session_factory()
    try:
        yield db
    finally:
        db.close()


def get_principal(request: Request) -> Principal:
    return authenticate(request, request.app.state.settings, request.app.state.redis)


def require_idempotency_key(request: Request) -> str:
    import re

    key = request.headers.get("idempotency-key", "").strip()
    if not re.fullmatch(r"[A-Za-z0-9._:-]{8,200}", key):
        raise APIError(
            422,
            "IDEMPOTENCY_KEY_REQUIRED",
            "Provide an Idempotency-Key header using 8 to 200 letters, numbers, or . _ : -",
        )
    return key
