import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

SYNTHETIC_EMAIL = re.compile(r"[a-z0-9._+-]+@[a-z0-9.-]+\.test")


class LoginRequest(BaseModel):
    email: str = Field(min_length=6, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def synthetic_email(cls, value: str) -> str:
        email = value.strip().lower()
        if not SYNTHETIC_EMAIL.fullmatch(email):
            raise ValueError("Use a synthetic name@domain.test address")
        return email
    device_name: str = Field(min_length=1, max_length=80)
    platform: Literal["ios", "android", "web"]
    fingerprint: str = Field(min_length=6, max_length=200)


class MfaRequest(BaseModel):
    mfa_token: str = Field(min_length=20, max_length=4000)
    code: str = Field(pattern=r"^\d{6}$")


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=500)


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)
