from pydantic import BaseModel, Field


class TransferRequest(BaseModel):
    from_account_id: str = Field(min_length=36, max_length=36)
    to_account_id: str = Field(min_length=36, max_length=36)
    amount_cents: int = Field(gt=0, le=100_000_000)
    memo: str = Field(default="", max_length=140)
