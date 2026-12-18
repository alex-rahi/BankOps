"""Login, simulated MFA, session rotation, and device registration."""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from auth_service.models import Device, User
from auth_service.schemas import LoginRequest, PasswordChangeRequest
from securebank_common.config import Settings
from securebank_common.errors import APIError
from securebank_common.http import request_json
from securebank_common.security import (
    ACCESS,
    MFA,
    Principal,
    hash_secret,
    issue_token,
    revoke_session,
    verify_secret,
    decode_token,
)

logger = logging.getLogger("securebank.auth")
MAX_FAILURES = 5


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def public_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "phone": user.phone,
    }


def _dummy_hash(settings: Settings) -> str:
    cached = getattr(_dummy_hash, "value", None)
    rounds = getattr(_dummy_hash, "rounds", None)
    if cached is None or rounds != settings.bcrypt_rounds:
        cached = hash_secret("not-a-real-password", settings.bcrypt_rounds)
        _dummy_hash.value = cached
        _dummy_hash.rounds = settings.bcrypt_rounds
    return cached


def validate_password_policy(password: str) -> None:
    problems = []
    if len(password) < 12:
        problems.append("at least 12 characters")
    if not any(ch.isupper() for ch in password):
        problems.append("an uppercase letter")
    if not any(ch.islower() for ch in password):
        problems.append("a lowercase letter")
    if not any(ch.isdigit() for ch in password):
        problems.append("a digit")
    if not any(not ch.isalnum() for ch in password):
        problems.append("a symbol")
    if problems:
        raise APIError(422, "PASSWORD_POLICY", "Password must include " + ", ".join(problems))


async def _emit(settings: Settings, path: str, base_url: str, payload: dict, dependency: str) -> None:
    try:
        await request_json("POST", base_url, path, settings.internal_service_token, payload, dependency=dependency)
    except Exception:
        logger.exception("downstream notification failed", extra={"event": "downstream_failure"})


def _register_device(db: Session, user: User, body: LoginRequest, settings: Settings) -> tuple[Device, bool]:
    now = utcnow()
    existing = (
        db.query(Device)
        .filter(Device.user_id == user.id, Device.fingerprint == body.fingerprint)
        .one_or_none()
    )
    if existing:
        existing.last_seen_at = now
        existing.name = body.device_name
        existing.platform = body.platform
        db.commit()
        return existing, False
    devices = db.query(Device).filter(Device.user_id == user.id).order_by(Device.last_seen_at.asc()).all()
    if len(devices) >= settings.max_devices:
        oldest = devices[0]
        db.delete(oldest)
        db.flush()
    device = Device(
        id=str(uuid4()),
        user_id=user.id,
        name=body.device_name,
        platform=body.platform,
        fingerprint=body.fingerprint,
        last_seen_at=now,
        created_at=now,
    )
    db.add(device)
    db.commit()
    db.refresh(device)
    return device, True


async def login(db: Session, settings: Settings, store, body: LoginRequest, source_ip: str) -> dict:
    from securebank_common.runtime import enforce_rate_limit

    enforce_rate_limit(
        store,
        settings,
        "login",
        source_ip,
        settings.login_rate_limit,
        settings.login_rate_window_seconds,
    )
    email = body.email.lower()
    user = db.query(User).filter(User.email == email).one_or_none()
    password_hash = user.password_hash if user else _dummy_hash(settings)
    password_ok = verify_secret(body.password, password_hash)
    if user is None or not password_ok:
        if user is not None:
            user.failed_attempts += 1
            if user.failed_attempts >= MAX_FAILURES:
                user.status = "locked"
            db.commit()
        await _emit(
            settings,
            "/internal/v1/events",
            settings.audit_url,
            {
                "actor_id": user.id if user else None,
                "actor_role": user.role if user else "anonymous",
                "action": "auth.login_failed",
                "resource_type": "user",
                "resource_id": user.id if user else email,
                "result": "failure",
                "source_ip": source_ip,
                "metadata": {},
            },
            "audit",
        )
        raise APIError(401, "INVALID_CREDENTIALS", "Invalid email or password")
    if user.status == "locked":
        raise APIError(423, "ACCOUNT_LOCKED", "Account is locked. Contact the simulated service desk.")
    token, jti, _expires = issue_token(
        settings,
        {"sub": user.id, "role": user.role, "email": user.email, "name": user.full_name},
        settings.mfa_token_seconds,
        MFA,
    )
    store.set(
        f"mfa:{jti}",
        json.dumps(
            {
                "user_id": user.id,
                "device_name": body.device_name,
                "platform": body.platform,
                "fingerprint": body.fingerprint,
            }
        ),
        ex=settings.mfa_token_seconds,
    )
    return {
        "mfa_required": True,
        "mfa_token": token,
        "expires_in": settings.mfa_token_seconds,
        "simulation": settings.demo_mode,
    }


async def verify_mfa(db: Session, settings: Settings, store, token: str, code: str, source_ip: str) -> dict:
    payload = decode_token(settings, token, MFA)
    jti = payload["jti"]
    raw = store.get(f"mfa:{jti}")
    if not raw:
        raise APIError(401, "MFA_EXPIRED", "The sign-in challenge expired. Start again.")
    challenge = json.loads(raw)
    user = db.get(User, challenge["user_id"])
    if user is None or user.status != "active":
        raise APIError(401, "MFA_FAILED", "The verification code is incorrect")
    if not verify_secret(code, user.mfa_code_hash):
        attempts = int(store.incr(f"mfa-attempts:{jti}"))
        if attempts == 1:
            store.expire(f"mfa-attempts:{jti}", settings.mfa_token_seconds)
        if attempts >= MAX_FAILURES:
            user.status = "locked"
            db.commit()
            store.delete(f"mfa:{jti}")
            raise APIError(423, "ACCOUNT_LOCKED", "Account is locked. Contact the simulated service desk.")
        raise APIError(401, "MFA_FAILED", "The verification code is incorrect")
    store.delete(f"mfa:{jti}")
    user.failed_attempts = 0
    db.commit()
    login_body = LoginRequest(
        email=user.email,
        password="placeholder-not-used",
        device_name=challenge["device_name"],
        platform=challenge["platform"],
        fingerprint=challenge["fingerprint"],
    )
    device, created = _register_device(db, user, login_body, settings)
    return await _issue_session(db, settings, store, user, device, created, source_ip, audit=True)


async def _issue_session(db, settings, store, user: User, device: Device, new_device: bool, source_ip: str, audit: bool) -> dict:
    access, access_jti, _exp = issue_token(
        settings,
        {
            "sub": user.id,
            "role": user.role,
            "email": user.email,
            "name": user.full_name,
            "device_id": device.id,
        },
        settings.access_token_seconds,
        ACCESS,
    )
    refresh = uuid4().hex + uuid4().hex
    refresh_hash = digest(refresh)
    now = utcnow().isoformat()
    store.set(
        f"session:{access_jti}",
        json.dumps(
            {
                "user_id": user.id,
                "device_id": device.id,
                "last_seen": now,
                "refresh_hash": refresh_hash,
            }
        ),
        ex=settings.access_token_seconds,
    )
    store.set(f"activity:{user.id}", now, ex=settings.refresh_token_seconds)
    store.set(
        f"refresh:{refresh_hash}",
        json.dumps({"user_id": user.id, "device_id": device.id, "email": user.email}),
        ex=settings.refresh_token_seconds,
    )
    if new_device:
        await _emit(
            settings,
            "/internal/v1/notifications",
            settings.notifications_url,
            {
                "user_id": user.id,
                "title": "New device registered",
                "body": f"{device.name} ({device.platform}) was added to your simulated profile.",
                "category": "security",
                "idempotency_key": f"device-{device.id}",
            },
            "notifications",
        )
    if audit:
        await _emit(
            settings,
            "/internal/v1/events",
            settings.audit_url,
            {
                "actor_id": user.id,
                "actor_role": user.role,
                "action": "auth.login_succeeded",
                "resource_type": "device",
                "resource_id": device.id,
                "result": "success",
                "source_ip": source_ip,
                "metadata": {"new_device": new_device, "platform": device.platform},
            },
            "audit",
        )
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "expires_in": settings.access_token_seconds,
        "idle_timeout_seconds": settings.idle_timeout_seconds,
        "user": public_user(user),
        "device_id": device.id,
        "new_device": new_device,
    }


async def refresh_session(db: Session, settings: Settings, store, refresh_token: str) -> dict:
    refresh_hash = digest(refresh_token)
    raw = store.get(f"refresh:{refresh_hash}")
    if not raw:
        raise APIError(401, "REFRESH_INVALID", "Refresh token is invalid")
    data = json.loads(raw)
    activity = store.get(f"activity:{data['user_id']}")
    if activity is None:
        raise APIError(401, "SESSION_EXPIRED", "Session expired")
    last = datetime.fromisoformat(activity)
    if (utcnow() - last).total_seconds() > settings.idle_timeout_seconds:
        store.delete(f"refresh:{refresh_hash}")
        raise APIError(401, "SESSION_IDLE_EXPIRED", "Session expired due to inactivity")
    user = db.get(User, data["user_id"])
    device = db.get(Device, data["device_id"])
    if user is None or user.status != "active" or device is None:
        store.delete(f"refresh:{refresh_hash}")
        raise APIError(401, "REFRESH_INVALID", "Refresh token is invalid")
    store.delete(f"refresh:{refresh_hash}")
    return await _issue_session(db, settings, store, user, device, False, "refresh", audit=False)


def logout(settings: Settings, store, principal: Principal, refresh_token: str | None) -> dict:
    raw = store.get(f"session:{principal.jti}")
    if raw:
        data = json.loads(raw)
        if data.get("refresh_hash"):
            store.delete(f"refresh:{data['refresh_hash']}")
    if refresh_token:
        store.delete(f"refresh:{digest(refresh_token)}")
    revoke_session(store, principal.jti, settings.access_token_seconds)
    store.delete(f"activity:{principal.id}")
    return {"status": "signed_out"}


def list_devices(db: Session, principal: Principal) -> dict:
    devices = db.query(Device).filter(Device.user_id == principal.id).order_by(Device.last_seen_at.desc()).all()
    return {
        "items": [
            {
                "id": device.id,
                "name": device.name,
                "platform": device.platform,
                "last_seen_at": device.last_seen_at.isoformat(),
                "created_at": device.created_at.isoformat(),
                "current": device.id == principal.device_id,
            }
            for device in devices
        ]
    }


def remove_device(db: Session, store, principal: Principal, device_id: str) -> dict:
    device = db.get(Device, device_id)
    if device is None or device.user_id != principal.id:
        raise APIError(404, "DEVICE_NOT_FOUND", "Device not found")
    db.delete(device)
    db.commit()
    if device.id == principal.device_id:
        revoke_session(store, principal.jti, 3600)
    return {"status": "removed", "id": device_id}


def change_password(db: Session, settings: Settings, principal: Principal, body: PasswordChangeRequest) -> dict:
    user = db.get(User, principal.id)
    if user is None or not verify_secret(body.current_password, user.password_hash):
        raise APIError(401, "INVALID_CREDENTIALS", "Current password is incorrect")
    validate_password_policy(body.new_password)
    if verify_secret(body.new_password, user.password_hash):
        raise APIError(422, "PASSWORD_REUSE", "Choose a password that is different from the current one")
    user.password_hash = hash_secret(body.new_password, settings.bcrypt_rounds)
    db.commit()
    return {"status": "password_updated"}
