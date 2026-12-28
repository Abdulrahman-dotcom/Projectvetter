import re
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

USERNAME_RE = re.compile(r"^[a-z0-9_]{3,20}$")


def validate_username_value(raw: str) -> str:
    clean = raw.strip().lower()
    if "@" in clean:
        raise ValueError("Username cannot look like an email address.")
    if not USERNAME_RE.match(clean):
        raise ValueError(
            "Username must be 3–20 characters using only lowercase letters, numbers, "
            "and underscores."
        )
    return clean


class ProfileResponse(BaseModel):
    user_id: str
    email: str | None = None
    username: str | None = None
    full_name: str = ""
    school: str = ""
    department: str = ""
    phone: str | None = None
    phone_verified_at: datetime | None = None
    is_founding_student: bool = False
    referral_code: str | None = None
    created_at: datetime | None = None


class ProfileUpdate(BaseModel):
    username: str | None = Field(default=None, max_length=40)
    full_name: str | None = Field(default=None, max_length=120)
    school: str | None = Field(default=None, max_length=160)
    department: str | None = Field(default=None, max_length=160)
    phone: str | None = Field(default=None, max_length=30)

    @field_validator("username")
    @classmethod
    def _check_username(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_username_value(value)


class DeleteAccountResponse(BaseModel):
    deleted: bool = True
    message: str
