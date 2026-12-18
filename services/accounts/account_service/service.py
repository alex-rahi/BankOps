"""Balances, profiles, and the internal ledger used by transfers and deposits."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from account_service.models import Account, LedgerPosting, Profile
from account_service.schemas import LedgerRequest, ProfileUpdate
from securebank_common.errors import APIError
from securebank_common.security import Principal, assert_role

STAFF = {"support", "auditor", "admin"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def account_view(account: Account) -> dict:
    return {
        "id": account.id,
        "user_id": account.user_id,
        "account_type": account.account_type,
        "nickname": account.nickname,
        "mask": account.mask,
        "balance_cents": account.balance_cents,
        "available_cents": account.available_cents,
        "currency": account.currency,
        "status": account.status,
    }


def public_account(account: Account) -> dict:
    view = account_view(account)
    view.pop("user_id")
    return view


def profile_view(profile: Profile) -> dict:
    return {
        "user_id": profile.user_id,
        "full_name": profile.full_name,
        "email": profile.email,
        "phone": profile.phone,
        "address_line": profile.address_line,
        "city": profile.city,
        "region": profile.region,
        "postal_code": profile.postal_code,
        "notification_email": profile.notification_email == "true",
        "notification_push": profile.notification_push == "true",
    }


def list_accounts(db: Session, principal: Principal, user_id: str | None) -> dict:
    target = principal.id
    if user_id and user_id != principal.id:
        assert_role(principal, STAFF)
        target = user_id
    accounts = db.query(Account).filter(Account.user_id == target).order_by(Account.account_type.asc()).all()
    viewer = public_account if principal.role == "customer" else account_view
    return {"items": [viewer(account) for account in accounts]}


def get_account(db: Session, principal: Principal, account_id: str) -> dict:
    account = db.get(Account, account_id)
    if account is None or (principal.role == "customer" and account.user_id != principal.id):
        raise APIError(404, "ACCOUNT_NOT_FOUND", "Account not found")
    if principal.role == "customer":
        return public_account(account)
    assert_role(principal, STAFF | {"customer"})
    return account_view(account)


def get_profile(db: Session, principal: Principal) -> dict:
    profile = db.get(Profile, principal.id)
    if profile is None:
        raise APIError(404, "PROFILE_NOT_FOUND", "Profile not found")
    return profile_view(profile)


def update_profile(db: Session, principal: Principal, body: ProfileUpdate) -> dict:
    assert_role(principal, {"customer"})
    profile = db.get(Profile, principal.id)
    if profile is None:
        raise APIError(404, "PROFILE_NOT_FOUND", "Profile not found")
    changes = body.validated()
    if not changes:
        raise APIError(422, "VALIDATION_ERROR", "No profile fields were provided")
    for key, value in changes.items():
        if key in {"notification_email", "notification_push"}:
            setattr(profile, key, "true" if value else "false")
        elif key == "full_name":
            profile.full_name = value.strip()
        else:
            setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return profile_view(profile)


def internal_account(db: Session, account_id: str) -> dict:
    account = db.get(Account, account_id)
    if account is None:
        raise APIError(404, "ACCOUNT_NOT_FOUND", "Account not found")
    return account_view(account)


def apply_ledger(db: Session, body: LedgerRequest) -> tuple[dict, bool]:
    existing = db.query(LedgerPosting).filter(LedgerPosting.idempotency_key == body.idempotency_key).one_or_none()
    if existing:
        account = db.get(Account, existing.account_id)
        return {
            "account_id": existing.account_id,
            "direction": existing.direction,
            "amount_cents": existing.amount_cents,
            "balance_cents": account.balance_cents if account else existing.balance_after_cents,
            "idempotency_key": existing.idempotency_key,
            "replayed": True,
        }, False
    query = db.query(Account).filter(Account.id == body.account_id)
    bind = db.get_bind()
    if bind is not None and bind.dialect.name != "sqlite":
        query = query.with_for_update()
    account = query.one_or_none()
    if account is None or (body.owner_user_id and account.user_id != body.owner_user_id):
        raise APIError(404, "ACCOUNT_NOT_FOUND", "Account not found")
    if account.status != "open":
        raise APIError(409, "ACCOUNT_NOT_OPEN", "Account is not open")
    if body.direction == "debit":
        if account.balance_cents < body.amount_cents:
            raise APIError(422, "INSUFFICIENT_FUNDS", "The account does not have enough available balance")
        account.balance_cents -= body.amount_cents
    else:
        account.balance_cents += body.amount_cents
    account.available_cents = account.balance_cents
    posting = LedgerPosting(
        id=str(uuid4()),
        idempotency_key=body.idempotency_key,
        account_id=account.id,
        direction=body.direction,
        amount_cents=body.amount_cents,
        balance_after_cents=account.balance_cents,
        memo=body.memo[:140],
        created_at=utcnow(),
    )
    db.add(posting)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return apply_ledger(db, body)
    db.refresh(account)
    return {
        "account_id": account.id,
        "direction": body.direction,
        "amount_cents": body.amount_cents,
        "balance_cents": account.balance_cents,
        "idempotency_key": body.idempotency_key,
        "replayed": False,
    }, True
