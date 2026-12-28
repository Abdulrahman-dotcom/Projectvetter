"""Authentication helper endpoints: username availability and secure username sign-in."""

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.db.repository import DataStore, get_data_store
from app.schemas.profile import USERNAME_RE
from app.services.rate_limit import SlidingWindowRateLimiter

router = APIRouter(prefix="/auth", tags=["auth"])

_auth_rate_limiter = SlidingWindowRateLimiter(max_requests=30, window_seconds=60)
_GENERIC_SIGNIN_ERROR = "Invalid username or password."


class UsernameAvailabilityResponse(BaseModel):
    available: bool
    valid: bool


class SignInRequest(BaseModel):
    identifier: str = Field(..., min_length=1, max_length=254)
    password: str = Field(..., min_length=1, max_length=256)


class SignInResponse(BaseModel):
    access_token: str
    refresh_token: str
    user_id: str
    email: str
    username: str | None = None


@router.get("/username-available", response_model=UsernameAvailabilityResponse)
async def check_username_available(
    username: str = Query(..., min_length=1, max_length=64),
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> UsernameAvailabilityResponse:
    clean = username.strip().lower()
    if "@" in clean or not USERNAME_RE.match(clean):
        return UsernameAvailabilityResponse(available=False, valid=False)
    available = await store.is_username_available(clean)
    return UsernameAvailabilityResponse(available=available, valid=True)


@router.post("/signin", response_model=SignInResponse)
async def sign_in_with_identifier(
    body: SignInRequest,
    store: DataStore = Depends(get_data_store),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> SignInResponse:
    clean = body.identifier.strip().lower()
    _auth_rate_limiter.check(f"signin:{clean[:64]}")

    if "@" in clean:
        email = clean
    else:
        if not USERNAME_RE.match(clean):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=_GENERIC_SIGNIN_ERROR,
            )
        resolved = await store.resolve_login_email(clean)
        if not resolved:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=_GENERIC_SIGNIN_ERROR,
            )
        email = resolved

    if not settings.supabase_configured:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Supabase Auth is not configured on this server.",
        )

    async with httpx.AsyncClient(timeout=15.0) as client:
        res = await client.post(
            f"{settings.supabase_url.rstrip('/')}/auth/v1/token",
            params={"grant_type": "password"},
            headers={
                "apikey": settings.supabase_anon_key,
                "Content-Type": "application/json",
            },
            json={"email": email, "password": body.password},
        )

    if res.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=_GENERIC_SIGNIN_ERROR,
        )

    payload = res.json()
    user_obj = payload.get("user") or {}
    meta = user_obj.get("user_metadata") or {}
    raw_username = meta.get("username")
    return SignInResponse(
        access_token=str(payload.get("access_token", "")),
        refresh_token=str(payload.get("refresh_token", "")),
        user_id=str(user_obj.get("id", "")),
        email=str(user_obj.get("email", email)),
        username=raw_username if isinstance(raw_username, str) and raw_username.strip() else None,
    )
