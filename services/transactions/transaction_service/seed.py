from transaction_service.models import Transaction
from securebank_common.seeddata import LEDGERS, account_id, parse_when, transaction_id, user_id


def seed(app) -> None:
    db = app.state.session_factory()
    try:
        if db.query(Transaction).count():
            return
        for key, ledger in LEDGERS.items():
            owner = user_id(ledger["user"])
            acct = account_id(key)
            for index, row in enumerate(ledger["transactions"]):
                posted, direction, amount, description, category, merchant = row
                db.add(
                    Transaction(
                        id=transaction_id(key, index),
                        idempotency_key=f"seed:{key}:{index}",
                        account_id=acct,
                        user_id=owner,
                        direction=direction,
                        amount_cents=amount,
                        description=description,
                        merchant=merchant,
                        category=category,
                        status="posted",
                        posted_at=parse_when(posted),
                    )
                )
        db.commit()
    finally:
        db.close()
