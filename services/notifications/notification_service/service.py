from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from notification_service.models import Notification
from securebank_common.errors import APIError
from securebank_common.security import Principal


class NotificationCreate(BaseModel):
    user_id: str
    title: str = Field(min_length=1, max_length=140)
    body: str = Field(min_length=1, max_length=500)
    category: str = Field(pattern=r"^(security|transfer|deposit|account)$")
    idempotency_key: str = Field(min_length=8, max_length=200)


def view(item: Notification) -> dict:
    return {
        "id": item.id,
        "title": item.title,
        "body": item.body,
        "category": item.category,
        "read": item.read,
        "created_at": item.created_at.isoformat(),
    }


def list_notifications(db: Session, principal: Principal, unread_only: bool) -> dict:
    query = db.query(Notification).filter(Notification.user_id == principal.id)
    if unread_only:
        query = query.filter(Notification.read.is_(False))
    rows = query.order_by(Notification.created_at.desc()).limit(100).all()
    unread = db.query(Notification).filter(Notification.user_id == principal.id, Notification.read.is_(False)).count()
    return {"items": [view(row) for row in rows], "unread": unread}


def mark_read(db: Session, principal: Principal, notification_id: str) -> dict:
    item = db.get(Notification, notification_id)
    if item is None or item.user_id != principal.id:
        raise APIError(404, "NOTIFICATION_NOT_FOUND", "Notification not found")
    item.read = True
    db.commit()
    return view(item)


def mark_all(db: Session, principal: Principal) -> dict:
    updated = (
        db.query(Notification)
        .filter(Notification.user_id == principal.id, Notification.read.is_(False))
        .update({Notification.read: True})
    )
    db.commit()
    return {"updated": updated}


def create_notification(db: Session, body: NotificationCreate) -> dict:
    existing = db.query(Notification).filter(Notification.idempotency_key == body.idempotency_key).one_or_none()
    if existing:
        return view(existing)
    item = Notification(
        id=str(uuid4()),
        idempotency_key=body.idempotency_key,
        user_id=body.user_id,
        title=body.title,
        body=body.body,
        category=body.category,
        read=False,
        created_at=datetime.now(timezone.utc),
    )
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.query(Notification).filter(Notification.idempotency_key == body.idempotency_key).one()
        return view(existing)
    return view(item)
