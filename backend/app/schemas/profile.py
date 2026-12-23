from datetime import datetime

from pydantic import BaseModel, Field


class ProfileResponse(BaseModel):
    user_id: str
    email: str | None = None
    full_name: str = ""
    school: str = ""
    department: str = ""
    phone: str | None = None
    phone_verified_at: datetime | None = None
    is_founding_student: bool = False
    referral_code: str | None = None
    created_at: datetime | None = None


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    school: str | None = Field(default=None, max_length=160)
    department: str | None = Field(default=None, max_length=160)
    phone: str | None = Field(default=None, max_length=30)


class DeleteAccountResponse(BaseModel):
    deleted: bool = True
    message: str
