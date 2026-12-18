from datetime import datetime, timezone

from auth_service.models import User
from securebank_common.security import hash_secret
from securebank_common.seeddata import ALL_USERS, user_id


def seed(app) -> None:
    db = app.state.session_factory()
    try:
        if db.query(User).count():
            return
        settings = app.state.settings
        now = datetime.now(timezone.utc)
        for person in ALL_USERS:
            db.add(
                User(
                    id=user_id(person["key"]),
                    email=person["email"],
                    password_hash=hash_secret(person["password"], settings.bcrypt_rounds),
                    mfa_code_hash=hash_secret(person["mfa_code"], settings.bcrypt_rounds),
                    full_name=person["full_name"],
                    phone=person["phone"],
                    role=person["role"],
                    status="active",
                    failed_attempts=0,
                    created_at=now,
                )
            )
        db.commit()
    finally:
        db.close()
