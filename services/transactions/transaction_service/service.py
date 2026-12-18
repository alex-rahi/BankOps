"""Transaction history, search, and simulated mobile check deposits."""

from __future__ import annotations

import base64
import hashlib
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from securebank_common.config import Settings
from securebank_common.errors import APIError
from securebank_common.http import request_json
from securebank_common.security import Principal, assert_role
from transaction_service.models import Deposit, Transaction
from transaction_service.schemas import DepositRequest, TransactionBatch

CATEGORIES = {
    "income",
    "groceries",
    "utilities",
    "transit",
    "dining",
    "cash",
    "transfer",
    "healthcare",
    "shopping",
    "housing",
    "entertainment",
    "interest",
    "deposit",
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def txn_view(txn: Transaction) -> dict:
    return {
        "id": txn.id,
        "account_id": txn.account_id,
        "direction": txn.direction,
        "amount_cents": txn.amount_cents,
        "description": txn.description,
        "merchant": txn.merchant,
        "category": txn.category,
        "status": txn.status,
        "transfer_id": txn.transfer_id,
        "deposit_id": txn.deposit_id,
        "posted_at": txn.posted_at.isoformat(),
    }


def deposit_view(deposit: Deposit) -> dict:
    return {
        "id": deposit.id,
        "account_id": deposit.account_id,
        "amount_cents": deposit.amount_cents,
        "status": deposit.status,
        "created_at": deposit.created_at.isoformat(),
        "simulation": True,
    }


def _visible_user(principal: Principal, requested: str | None) -> str:
    if requested and requested != principal.id:
        assert_role(principal, {"support", "auditor", "admin"})
        return requested
    return principal.id


def search_transactions(
    db: Session,
    principal: Principal,
    account_id: str | None,
    query: str | None,
    direction: str | None,
    category: str | None,
    status: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
    min_cents: int | None,
    max_cents: int | None,
    user_id: str | None,
    limit: int,
    offset: int,
) -> dict:
    if category and category not in CATEGORIES:
        raise APIError(422, "VALIDATION_ERROR", "Unknown transaction category")
    if direction and direction not in {"debit", "credit"}:
        raise APIError(422, "VALIDATION_ERROR", "Direction must be debit or credit")
    target = _visible_user(principal, user_id)
    statement = db.query(Transaction).filter(Transaction.user_id == target)
    if account_id:
        statement = statement.filter(Transaction.account_id == account_id)
    if direction:
        statement = statement.filter(Transaction.direction == direction)
    if category:
        statement = statement.filter(Transaction.category == category)
    if status:
        statement = statement.filter(Transaction.status == status)
    if date_from:
        statement = statement.filter(Transaction.posted_at >= date_from)
    if date_to:
        statement = statement.filter(Transaction.posted_at <= date_to)
    if min_cents is not None:
        statement = statement.filter(Transaction.amount_cents >= min_cents)
    if max_cents is not None:
        statement = statement.filter(Transaction.amount_cents <= max_cents)
    if query:
        safe = query.strip().replace("%", "").replace("_", "")
        if safe:
            pattern = f"%{safe}%"
            statement = statement.filter(
                or_(Transaction.description.ilike(pattern), Transaction.merchant.ilike(pattern))
            )
    total = statement.count()
    rows = statement.order_by(Transaction.posted_at.desc()).offset(offset).limit(limit).all()
    return {"items": [txn_view(row) for row in rows], "total": total, "limit": limit, "offset": offset}


def get_transaction(db: Session, principal: Principal, transaction_id: str) -> dict:
    txn = db.get(Transaction, transaction_id)
    if txn is None or (principal.role == "customer" and txn.user_id != principal.id):
        raise APIError(404, "TRANSACTION_NOT_FOUND", "Transaction not found")
    return txn_view(txn)


def _image_hash(token: str, expected_simulated: str, demo_mode: bool) -> str:
    if demo_mode and token == expected_simulated:
        return hashlib.sha256(token.encode()).hexdigest()
    if len(token) > 2_800_000:
        raise APIError(413, "IMAGE_TOO_LARGE", "Check image is too large")
    try:
        raw = base64.b64decode(token, validate=True)
    except Exception as exc:
        raise APIError(422, "IMAGE_INVALID", "Provide a simulated image token or a base64 image") from exc
    if len(raw) < 32 or len(raw) > 2_000_000:
        raise APIError(422, "IMAGE_INVALID", "Check image is an unexpected size")
    return hashlib.sha256(raw).hexdigest()


async def create_deposit(
    db: Session,
    settings: Settings,
    principal: Principal,
    body: DepositRequest,
    idempotency_key: str,
) -> tuple[dict, int]:
    assert_role(principal, {"customer"})
    existing = db.query(Deposit).filter(Deposit.idempotency_key == idempotency_key).one_or_none()
    if existing:
        if existing.user_id != principal.id:
            raise APIError(409, "IDEMPOTENCY_CONFLICT", "Idempotency key was used by another request")
        return deposit_view(existing), 200
    account = await request_json(
        "GET",
        settings.accounts_url,
        f"/internal/v1/accounts/{body.account_id}",
        settings.internal_service_token,
        dependency="accounts",
    )
    if account["user_id"] != principal.id:
        raise APIError(404, "ACCOUNT_NOT_FOUND", "Account not found")
    if account["status"] != "open":
        raise APIError(409, "ACCOUNT_NOT_OPEN", "Account is not open")
    front = _image_hash(body.front_image_token, "simulated-front", settings.demo_mode)
    back = _image_hash(body.back_image_token, "simulated-back", settings.demo_mode)
    status = "pending_review" if body.amount_cents > settings.deposit_review_threshold_cents else "posted"
    if status == "posted":
        await request_json(
            "POST",
            settings.accounts_url,
            "/internal/v1/ledger",
            settings.internal_service_token,
            {
                "account_id": body.account_id,
                "direction": "credit",
                "amount_cents": body.amount_cents,
                "idempotency_key": f"deposit:{idempotency_key}:credit",
                "owner_user_id": principal.id,
                "memo": "Mobile check deposit",
            },
            dependency="accounts",
        )
    deposit = Deposit(
        id=str(uuid4()),
        idempotency_key=idempotency_key,
        user_id=principal.id,
        account_id=body.account_id,
        amount_cents=body.amount_cents,
        status=status,
        front_sha256=front,
        back_sha256=back,
        created_at=utcnow(),
    )
    db.add(deposit)
    if status == "posted":
        db.add(
            Transaction(
                id=str(uuid4()),
                idempotency_key=f"deposit:{idempotency_key}:txn",
                account_id=body.account_id,
                user_id=principal.id,
                direction="credit",
                amount_cents=body.amount_cents,
                description="Mobile check deposit",
                merchant="SecureBank",
                category="deposit",
                status="posted",
                deposit_id=deposit.id,
                posted_at=deposit.created_at,
            )
        )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.query(Deposit).filter(Deposit.idempotency_key == idempotency_key).one()
        return deposit_view(existing), 200
    await request_json(
        "POST",
        settings.notifications_url,
        "/internal/v1/notifications",
        settings.internal_service_token,
        {
            "user_id": principal.id,
            "title": "Check deposit received",
            "body": "A simulated mobile deposit was accepted for review."
            if status == "pending_review"
            else "A simulated mobile deposit was posted.",
            "category": "deposit",
            "idempotency_key": f"deposit-notice-{idempotency_key}",
        },
        dependency="notifications",
    )
    return deposit_view(deposit), 201


def record_batch(db: Session, body: TransactionBatch) -> dict:
    created = []
    for item in body.items:
        existing = db.query(Transaction).filter(Transaction.idempotency_key == item.idempotency_key).one_or_none()
        if existing:
            created.append(txn_view(existing))
            continue
        txn = Transaction(
            id=str(uuid4()),
            idempotency_key=item.idempotency_key,
            account_id=item.account_id,
            user_id=item.user_id,
            direction=item.direction,
            amount_cents=item.amount_cents,
            description=item.description,
            merchant=item.merchant,
            category=item.category,
            status=item.status,
            transfer_id=item.transfer_id,
            deposit_id=item.deposit_id,
            posted_at=item.posted_at or utcnow(),
        )
        db.add(txn)
        db.flush()
        created.append(txn_view(txn))
    db.commit()
    return {"items": created}
