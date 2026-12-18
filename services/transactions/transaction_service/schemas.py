from datetime import datetime

from pydantic import BaseModel, Field


class DepositRequest(BaseModel):
    account_id: str = Field(min_length=36, max_length=36)
    amount_cents: int = Field(gt=0, le=100_000_000)
    front_image_token: str = Field(min_length=8, max_length=2_800_000)
    back_image_token: str = Field(min_length=8, max_length=2_800_000)


class TransactionItem(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=200)
    account_id: str
    user_id: str
    direction: str = Field(pattern=r"^(debit|credit)$")
    amount_cents: int = Field(gt=0)
    description: str = Field(min_length=1, max_length=160)
    merchant: str = Field(default="SecureBank", max_length=120)
    category: str = Field(min_length=1, max_length=32)
    status: str = Field(default="posted", max_length=32)
    transfer_id: str | None = None
    deposit_id: str | None = None
    posted_at: datetime | None = None


class TransactionBatch(BaseModel):
    items: list[TransactionItem] = Field(min_length=1, max_length=10)
