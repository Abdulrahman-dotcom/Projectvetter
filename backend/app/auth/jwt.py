"""Verify Supabase JWTs (JWKS or HS256) and extract the authenticated user.

Every protected endpoint depends on `get_current_user`. Downstream Supabase
queries pass `user.access_token` so Postgres Row Level Security enforces
ownership as a second layer of defence.
"""

from dataclasses import dataclass
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from app.config import Settings, get_settings

_bearer = HTTPBearer(auto_error=False)
_jwks_clients: dict[str, PyJWKClient] = {}


@dataclass(frozen=True)
class CurrentUser:
    user_id: str
    email: str | None
    access_token: str


def _get_jwks_client(supabase_url: str) -> PyJWKClient:
    jwks_url = f"{supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
    client = _jwks_clients.get(jwks_url)
    if client is None:
        client = PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)
        _jwks_clients[jwks_url] = client
    return client


def _decode_token(token: str, settings: Settings) -> dict[str, Any]:
    try:
        header = jwt.get_unverified_header(token)
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session token is invalid. Please sign in again.",
        ) from exc

    alg = str(header.get("alg", ""))

    # Local/test dev tokens (never accepted in staging or production).
    if settings.environment in ("local", "test") and settings.dev_auth_secret and alg == "HS256":
        try:
            payload: dict[str, Any] = jwt.decode(
                token,
                settings.dev_auth_secret,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
            return payload
        except jwt.InvalidTokenError:
            pass  # Fall through to Supabase verification.

    # Supabase HS256 legacy JWT secret if configured.
    if alg == "HS256" and settings.supabase_jwt_secret:
        try:
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience="authenticated",
            )
            return payload
        except jwt.InvalidTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Your session has expired or is invalid. Please sign in again.",
            ) from exc

    # Supabase JWKS (RS256 / ES256).
    if alg in ("RS256", "ES256") and settings.supabase_url:
        try:
            signing_key = _get_jwks_client(settings.supabase_url).get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=[alg],
                audience="authenticated",
            )
            return payload
        except jwt.InvalidTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Your session has expired or is invalid. Please sign in again.",
            ) from exc

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not verify your session. Please sign in again.",
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please sign in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    # Local preview mode only (when running locally without Supabase keys configured).
    # Never accepted in test, staging, or production, or once Supabase is configured.
    if (
        settings.environment == "local"
        and not settings.supabase_configured
        and (token == "local-preview-token" or token.startswith("local-preview-token:"))  # noqa: S105
    ):
        raw_email = token.split(":", 1)[1].strip().lower() if ":" in token else ""
        preview_email = raw_email or "student@local.preview"
        return CurrentUser(
            user_id=f"local-{preview_email}",
            email=preview_email,
            access_token=token,
        )

    payload = _decode_token(token, settings)
    sub = payload.get("sub")
    if not isinstance(sub, str) or not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session is missing a user ID. Please sign in again.",
        )

    email = payload.get("email")
    return CurrentUser(
        user_id=sub,
        email=email if isinstance(email, str) else None,
        access_token=credentials.credentials,
    )
