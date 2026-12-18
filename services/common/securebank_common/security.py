"""Passwords, JWT sessions, and internal service authentication."""

from __future__ import annotations

import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import bcrypt
import jwt
from fastapi import Request

from securebank_common.config import Settings
from securebank_common.errors import APIError

ACCESS = "access"
REFRESH = "refresh"
MFA = "mfa"


@dataclass
class Principal:
    id: str
    role: str
    email: str
    name: str
    jti: str
    device_id: str | None


def hash_secret(value: str, rounds: int) -> str:
    return bcrypt.hashpw(value.encode(), bcrypt.gensalt(rounds=rounds)).decode()


def verify_secret(value: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(value.encode(), hashed.encode())
    except (ValueError, TypeError):
        return False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def issue_token(settings: Settings, claims: dict, ttl_seconds: int, token_type: str) -> tuple[str, str, datetime]:
    jti = str(uuid4())
    expires = _now() + timedelta(seconds=ttl_seconds)
    payload = {
        **claims,
        "jti": jti,
        "type": token_type,
        "iat": int(_now().timestamp()),
        "exp": int(expires.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, jti, expires


def decode_token(settings: Settings, token: str, expected_type: str) -> dict:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise APIError(401, "TOKEN_EXPIRED", "Session expired") from exc
    except jwt.InvalidTokenError as exc:
        raise APIError(401, "TOKEN_INVALID", "Invalid session") from exc
    if payload.get("type") != expected_type:
        raise APIError(401, "TOKEN_INVALID", "Invalid session")
    return payload


def store_session(store, jti: str, data: dict, ttl_seconds: int) -> None:
    store.set(f"session:{jti}", json.dumps(data), ex=ttl_seconds)


def revoke_session(store, jti: str, ttl_seconds: int) -> None:
    store.set(f"denylist:{jti}", "1", ex=ttl_seconds)
    store.delete(f"session:{jti}")


def authenticate(request: Request, settings: Settings, store) -> Principal:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        raise APIError(401, "AUTH_REQUIRED", "Authentication is required")
    token = header.split(" ", 1)[1].strip()
    payload = decode_token(settings, token, ACCESS)
    jti = payload["jti"]
    if store.get(f"denylist:{jti}"):
        raise APIError(401, "TOKEN_REVOKED", "Session has been revoked")
    raw = store.get(f"session:{jti}")
    if not raw:
        raise APIError(401, "SESSION_EXPIRED", "Session expired")
    data = json.loads(raw)
    last_seen = datetime.fromisoformat(data["last_seen"])
    now = _now()
    if (now - last_seen).total_seconds() > settings.idle_timeout_seconds:
        if data.get("refresh_hash"):
            store.delete(f"refresh:{data['refresh_hash']}")
        store.delete(f"activity:{data.get('user_id', payload['sub'])}")
        revoke_session(store, jti, settings.access_token_seconds)
        raise APIError(401, "SESSION_IDLE_EXPIRED", "Session expired due to inactivity")
    data["last_seen"] = now.isoformat()
    remaining = store.ttl(f"session:{jti}")
    ttl = remaining if isinstance(remaining, int) and remaining > 0 else settings.access_token_seconds
    store.set(f"session:{jti}", json.dumps(data), ex=ttl)
    store.set(f"activity:{payload['sub']}", now.isoformat(), ex=settings.refresh_token_seconds)
    return Principal(
        id=payload["sub"],
        role=payload["role"],
        email=payload.get("email", ""),
        name=payload.get("name", ""),
        jti=jti,
        device_id=payload.get("device_id"),
    )


def require_service(request: Request, settings: Settings) -> None:
    provided = request.headers.get("x-service-token", "")
    if not provided or not hmac.compare_digest(provided, settings.internal_service_token):
        raise APIError(401, "SERVICE_AUTH_REQUIRED", "Service authentication is required")


def assert_role(principal: Principal, allowed: set[str]) -> None:
    if principal.role not in allowed:
        raise APIError(403, "ROLE_NOT_PERMITTED", "Role is not permitted for this action")
