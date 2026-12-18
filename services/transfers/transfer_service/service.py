"""Own-account transfers with idempotency, balance locks, and compensation."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from securebank_common.config import Settings
from securebank_common.errors import APIError
from securebank_common.http import request_json
from securebank_common.security import Principal, assert_role
from transfer_service.models import Outbox, Transfer
from transfer_service.schemas import TransferRequest


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def dollars(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def view(transfer: Transfer) -> dict:
    return {
        "id": transfer.id,
        "from_account_id": transfer.from_account_id,
        "to_account_id": transfer.to_account_id,
        "amount_cents": transfer.amount_cents,
        "memo": transfer.memo,
        "status": transfer.status,
        "failure_code": transfer.failure_code,
        "created_at": transfer.created_at.isoformat(),
        "completed_at": transfer.completed_at.isoformat() if transfer.completed_at else None,
    }


def clean_memo(memo: str) -> str:
    cleaned = " ".join(memo.split())
    if any(ord(ch) < 32 for ch in cleaned):
        raise APIError(422, "VALIDATION_ERROR", "Memo contains unsupported characters")
    return cleaned[:140]


async def _audit(db: Session, settings: Settings, payload: dict) -> None:
    try:
        await request_json(
            "POST",
            settings.audit_url,
            "/internal/v1/events",
            settings.internal_service_token,
            payload,
            dependency="audit",
        )
    except Exception:
        db.add(
            Outbox(
                id=str(uuid4()),
                event_type="audit",
                payload_json=json.dumps(payload),
                status="pending",
                created_at=utcnow(),
            )
        )
        db.commit()


async def _ledger(settings: Settings, payload: dict) -> dict:
    return await request_json(
        "POST",
        settings.accounts_url,
        "/internal/v1/ledger",
        settings.internal_service_token,
        payload,
        dependency="accounts",
    )


async def _fail(db: Session, settings: Settings, transfer: Transfer, code: str, actor: Principal) -> None:
    transfer.status = "failed"
    transfer.failure_code = code
    transfer.completed_at = utcnow()
    db.commit()
    await _audit(
        db,
        settings,
        {
            "actor_id": actor.id,
            "actor_role": actor.role,
            "action": "transfer.failed",
            "resource_type": "transfer",
            "resource_id": transfer.id,
            "result": "failure",
            "source_ip": "",
            "metadata": {"code": code},
        },
    )


async def _execute(db: Session, settings: Settings, transfer: Transfer, actor: Principal) -> None:
    debit_key = f"{transfer.id}:debit"
    credit_key = f"{transfer.id}:credit"
    try:
        await _ledger(
            settings,
            {
                "account_id": transfer.from_account_id,
                "direction": "debit",
                "amount_cents": transfer.amount_cents,
                "idempotency_key": debit_key,
                "owner_user_id": actor.id,
                "memo": transfer.memo or "Internal transfer",
            },
        )
    except APIError as exc:
        await _fail(db, settings, transfer, exc.code, actor)
        raise
    try:
        await _ledger(
            settings,
            {
                "account_id": transfer.to_account_id,
                "direction": "credit",
                "amount_cents": transfer.amount_cents,
                "idempotency_key": credit_key,
                "owner_user_id": actor.id,
                "memo": transfer.memo or "Internal transfer",
            },
        )
    except Exception as exc:
        compensated = False
        try:
            await _ledger(
                settings,
                {
                    "account_id": transfer.from_account_id,
                    "direction": "credit",
                    "amount_cents": transfer.amount_cents,
                    "idempotency_key": f"{transfer.id}:compensate",
                    "owner_user_id": actor.id,
                    "memo": "Transfer reversal",
                },
            )
            compensated = True
        except Exception:
            compensated = False
        transfer.status = "reversed" if compensated else "failed"
        transfer.failure_code = "CREDIT_FAILED" if compensated else "COMPENSATION_FAILED"
        transfer.completed_at = utcnow()
        db.commit()
        message = (
            "Transfer could not be completed and the debit was reversed"
            if compensated
            else "Transfer failed and requires reconciliation"
        )
        raise APIError(502, "TRANSFER_FAILED", message) from exc

    source = await request_json(
        "GET",
        settings.accounts_url,
        f"/internal/v1/accounts/{transfer.from_account_id}",
        settings.internal_service_token,
        dependency="accounts",
    )
    destination = await request_json(
        "GET",
        settings.accounts_url,
        f"/internal/v1/accounts/{transfer.to_account_id}",
        settings.internal_service_token,
        dependency="accounts",
    )
    await request_json(
        "POST",
        settings.transactions_url,
        "/internal/v1/transactions/batch",
        settings.internal_service_token,
        {
            "items": [
                {
                    "idempotency_key": f"{transfer.id}:txn:debit",
                    "account_id": transfer.from_account_id,
                    "user_id": actor.id,
                    "direction": "debit",
                    "amount_cents": transfer.amount_cents,
                    "description": f"Transfer to {destination['nickname']}",
                    "merchant": "SecureBank",
                    "category": "transfer",
                    "transfer_id": transfer.id,
                },
                {
                    "idempotency_key": f"{transfer.id}:txn:credit",
                    "account_id": transfer.to_account_id,
                    "user_id": actor.id,
                    "direction": "credit",
                    "amount_cents": transfer.amount_cents,
                    "description": f"Transfer from {source['nickname']}",
                    "merchant": "SecureBank",
                    "category": "transfer",
                    "transfer_id": transfer.id,
                },
            ]
        },
        dependency="transactions",
    )
    await request_json(
        "POST",
        settings.notifications_url,
        "/internal/v1/notifications",
        settings.internal_service_token,
        {
            "user_id": actor.id,
            "title": "Transfer posted",
            "body": f"Moved {dollars(transfer.amount_cents)} to {destination['nickname']}.",
            "category": "transfer",
            "idempotency_key": f"transfer-notice-{transfer.id}",
        },
        dependency="notifications",
    )
    transfer.status = "completed"
    transfer.completed_at = utcnow()
    db.commit()
    await _audit(
        db,
        settings,
        {
            "actor_id": actor.id,
            "actor_role": actor.role,
            "action": "transfer.completed",
            "resource_type": "transfer",
            "resource_id": transfer.id,
            "result": "success",
            "source_ip": "",
            "metadata": {"amount_cents": transfer.amount_cents},
        },
    )


async def create_transfer(
    db: Session,
    settings: Settings,
    store,
    principal: Principal,
    body: TransferRequest,
    idempotency_key: str,
) -> tuple[dict, int]:
    assert_role(principal, {"customer"})
    existing = db.query(Transfer).filter(Transfer.idempotency_key == idempotency_key).one_or_none()
    if existing and existing.user_id != principal.id:
        raise APIError(409, "IDEMPOTENCY_CONFLICT", "Idempotency key was used by another customer")
    if existing and existing.status in {"completed", "failed", "reversed"}:
        return view(existing), 200

    lock_key = f"lock:transfer:{principal.id}"
    if not store.set(lock_key, idempotency_key, ex=20, nx=True):
        raise APIError(409, "TRANSFER_IN_PROGRESS", "Another transfer is still processing")
    created = False
    try:
        existing = db.query(Transfer).filter(Transfer.idempotency_key == idempotency_key).one_or_none()
        if existing and existing.status in {"completed", "failed", "reversed"}:
            return view(existing), 200
        if body.from_account_id == body.to_account_id:
            raise APIError(422, "SAME_ACCOUNT", "Choose two different accounts")
        if body.amount_cents > settings.transfer_max_cents:
            raise APIError(422, "AMOUNT_LIMIT", "Amount exceeds the per-transfer limit")
        memo = clean_memo(body.memo)
        source = await request_json(
            "GET",
            settings.accounts_url,
            f"/internal/v1/accounts/{body.from_account_id}",
            settings.internal_service_token,
            dependency="accounts",
        )
        destination = await request_json(
            "GET",
            settings.accounts_url,
            f"/internal/v1/accounts/{body.to_account_id}",
            settings.internal_service_token,
            dependency="accounts",
        )
        if source["user_id"] != principal.id or destination["user_id"] != principal.id:
            raise APIError(404, "ACCOUNT_NOT_FOUND", "Account not found")
        if source["status"] != "open" or destination["status"] != "open":
            raise APIError(409, "ACCOUNT_NOT_OPEN", "Account is not open")
        start = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        spent = (
            db.query(func.coalesce(func.sum(Transfer.amount_cents), 0))
            .filter(
                Transfer.user_id == principal.id,
                Transfer.created_at >= start,
                Transfer.status.in_(["pending", "completed"]),
            )
            .scalar()
        )
        if int(spent or 0) + body.amount_cents > settings.transfer_daily_limit_cents:
            raise APIError(422, "DAILY_LIMIT_EXCEEDED", "Amount exceeds the remaining daily transfer limit")
        if existing is None:
            transfer = Transfer(
                id=str(uuid4()),
                idempotency_key=idempotency_key,
                user_id=principal.id,
                from_account_id=body.from_account_id,
                to_account_id=body.to_account_id,
                amount_cents=body.amount_cents,
                memo=memo,
                status="pending",
                created_at=utcnow(),
            )
            db.add(transfer)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                existing = db.query(Transfer).filter(Transfer.idempotency_key == idempotency_key).one()
                return view(existing), 200
            db.refresh(transfer)
            created = True
        else:
            transfer = existing
        await _execute(db, settings, transfer, principal)
        return view(transfer), 201 if created else 200
    finally:
        store.delete(lock_key)


def list_transfers(db: Session, principal: Principal) -> dict:
    rows = (
        db.query(Transfer)
        .filter(Transfer.user_id == principal.id)
        .order_by(Transfer.created_at.desc())
        .limit(50)
        .all()
    )
    return {"items": [view(row) for row in rows]}


def get_transfer(db: Session, principal: Principal, transfer_id: str) -> dict:
    transfer = db.get(Transfer, transfer_id)
    if transfer is None or transfer.user_id != principal.id:
        raise APIError(404, "TRANSFER_NOT_FOUND", "Transfer not found")
    return view(transfer)
