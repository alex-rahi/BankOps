import json
from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from audit_service.models import AuditEvent
from securebank_common.context import current_correlation_id
from securebank_common.security import Principal, assert_role


class AuditCreate(BaseModel):
    actor_id: str | None = None
    actor_role: str = "system"
    action: str = Field(min_length=1, max_length=80)
    resource_type: str = Field(min_length=1, max_length=64)
    resource_id: str = Field(min_length=1, max_length=320)
    result: str = Field(pattern=r"^(success|failure)$")
    source_ip: str = ""
    metadata: dict = Field(default_factory=dict)


def view(event: AuditEvent) -> dict:
    return {
        "id": event.id,
        "occurred_at": event.occurred_at.isoformat(),
        "actor_id": event.actor_id,
        "actor_role": event.actor_role,
        "action": event.action,
        "resource_type": event.resource_type,
        "resource_id": event.resource_id,
        "result": event.result,
        "correlation_id": event.correlation_id,
        "source_ip": event.source_ip,
        "metadata": json.loads(event.metadata_json or "{}"),
    }


def record(db: Session, body: AuditCreate) -> dict:
    event = AuditEvent(
        id=str(uuid4()),
        occurred_at=datetime.now(timezone.utc),
        actor_id=body.actor_id,
        actor_role=body.actor_role,
        action=body.action,
        resource_type=body.resource_type,
        resource_id=body.resource_id,
        result=body.result,
        correlation_id=current_correlation_id(),
        source_ip=body.source_ip[:64],
        metadata_json=json.dumps(body.metadata)[:4000],
    )
    db.add(event)
    db.commit()
    return view(event)


def recent(db: Session, limit: int) -> dict:
    rows = db.query(AuditEvent).order_by(AuditEvent.occurred_at.desc()).limit(limit).all()
    return {"items": [view(row) for row in rows]}


def search(db: Session, principal: Principal, action: str | None, limit: int, offset: int) -> dict:
    assert_role(principal, {"auditor", "admin"})
    query = db.query(AuditEvent)
    if action:
        query = query.filter(AuditEvent.action == action)
    total = query.count()
    rows = query.order_by(AuditEvent.occurred_at.desc()).offset(offset).limit(limit).all()
    return {"items": [view(row) for row in rows], "total": total, "limit": limit, "offset": offset}
