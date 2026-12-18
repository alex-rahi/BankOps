from datetime import datetime, timedelta, timezone

from notification_service.models import Notification
from securebank_common.seeddata import stable_id, user_id


def seed(app) -> None:
    db = app.state.session_factory()
    try:
        if db.query(Notification).count():
            return
        now = datetime.now(timezone.utc)
        samples = [
            ("jordan", "Welcome to SecureBank", "This profile uses synthetic balances for a local DevSecOps demonstration.", "account", 2),
            ("jordan", "Statement ready", "Your simulated November statement is available in transaction history.", "account", 1),
            ("priya", "Welcome to SecureBank", "This profile uses synthetic balances for a local DevSecOps demonstration.", "account", 3),
        ]
        for key, title, body, category, days in samples:
            db.add(
                Notification(
                    id=stable_id(f"notice:{key}:{title}"),
                    idempotency_key=f"seed:{key}:{title}",
                    user_id=user_id(key),
                    title=title,
                    body=body,
                    category=category,
                    read=False,
                    created_at=now - timedelta(days=days),
                )
            )
        db.commit()
    finally:
        db.close()
