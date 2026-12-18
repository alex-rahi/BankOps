from datetime import datetime, timezone

from account_service.models import Account, Profile
from securebank_common.seeddata import CUSTOMERS, LEDGERS, account_id, ending_balance, user_id


def seed(app) -> None:
    db = app.state.session_factory()
    try:
        if db.query(Account).count():
            return
        now = datetime.now(timezone.utc)
        for person in CUSTOMERS:
            db.add(
                Profile(
                    user_id=user_id(person["key"]),
                    full_name=person["full_name"],
                    email=person["email"],
                    phone=person["phone"],
                    address_line=person["address_line"],
                    city=person["city"],
                    region=person["region"],
                    postal_code=person["postal_code"],
                    notification_email="true",
                    notification_push="true",
                )
            )
        for key, ledger in LEDGERS.items():
            balance = ending_balance(key)
            db.add(
                Account(
                    id=account_id(key),
                    user_id=user_id(ledger["user"]),
                    account_type=ledger["type"],
                    nickname=ledger["nickname"],
                    mask=ledger["mask"],
                    balance_cents=balance,
                    available_cents=balance,
                    currency="USD",
                    status="open",
                    created_at=now,
                )
            )
        db.commit()
    finally:
        db.close()
