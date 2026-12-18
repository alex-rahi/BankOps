import re

from pydantic import BaseModel, Field

from securebank_common.errors import APIError

PHONE = re.compile(r"^\+1-555-\d{4}$")
NAME = re.compile(r"^[A-Za-z][A-Za-z .'-]{1,79}$")


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=80)
    phone: str | None = None
    address_line: str | None = Field(default=None, max_length=160)
    city: str | None = Field(default=None, max_length=80)
    region: str | None = Field(default=None, max_length=16)
    postal_code: str | None = Field(default=None, max_length=16)
    notification_email: bool | None = None
    notification_push: bool | None = None

    def validated(self) -> dict:
        data = self.model_dump(exclude_none=True)
        if "full_name" in data and not NAME.match(data["full_name"].strip()):
            raise APIError(422, "VALIDATION_ERROR", "Name contains unsupported characters")
        if "phone" in data and not PHONE.match(data["phone"]):
            raise APIError(422, "VALIDATION_ERROR", "Use a fictional +1-555-XXXX phone number in this demo")
        if "region" in data and not re.fullmatch(r"[A-Z]{2}", data["region"]):
            raise APIError(422, "VALIDATION_ERROR", "Region must be two letters")
        if "postal_code" in data and not re.fullmatch(r"\d{5}", data["postal_code"]):
            raise APIError(422, "VALIDATION_ERROR", "Postal code must be five digits")
        return data


class LedgerRequest(BaseModel):
    account_id: str = Field(min_length=36, max_length=36)
    direction: str = Field(pattern=r"^(debit|credit)$")
    amount_cents: int = Field(gt=0, le=100_000_000)
    idempotency_key: str = Field(min_length=8, max_length=200)
    owner_user_id: str | None = None
    memo: str = Field(default="", max_length=140)
