import json
from datetime import datetime, timezone

from audit_service.models import AuditEvent
from securebank_common.seeddata import stable_id


def seed(app) -> None:
    db = app.state.session_factory()
    try:
        if db.query(AuditEvent).count():
            return
        db.add(
            AuditEvent(
                id=stable_id("audit:seed"),
                occurred_at=datetime.now(timezone.utc),
                actor_id="system",
                actor_role="system",
                action="seed.completed",
                resource_type="platform",
                resource_id="synthetic-dataset",
                result="success",
                correlation_id="seed",
                source_ip="local",
                metadata_json=json.dumps({"note": "Synthetic portfolio seed. No customer data."}),
            )
        )
        db.commit()
    finally:
        db.close()
