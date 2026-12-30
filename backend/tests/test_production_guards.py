"""Tests proving dev/demo auth and FakeLLMClient cannot be active in production."""

import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.auth.jwt import get_current_user
from app.config import Settings, validate_production_settings
from app.llm.factory import get_llm_client
from app.llm.gemini import GeminiLLMClient


def test_dev_auth_secret_and_local_preview_token_rejected_in_production() -> None:
    prod_settings = Settings(
        environment="production",
        supabase_url="https://example.supabase.co",
        supabase_anon_key="anon-key",
        dev_auth_secret="test-only-dev-key-32-bytes-minimum",  # noqa: S106
        llm_provider="gemini",
        llm_api_key="test-gemini-key",
    )

    dev_jwt = jwt.encode(
        {"sub": "dev-user-1", "email": "dev@example.com"},
        prod_settings.dev_auth_secret,
        algorithm="HS256",
    )
    with pytest.raises(HTTPException) as exc_jwt:
        get_current_user(
            credentials=HTTPAuthorizationCredentials(scheme="Bearer", credentials=dev_jwt),
            settings=prod_settings,
        )
    assert exc_jwt.value.status_code == 401

    with pytest.raises(HTTPException) as exc_preview:
        get_current_user(
            credentials=HTTPAuthorizationCredentials(
                scheme="Bearer", credentials="local-preview-token:ada@unilag.edu.ng"
            ),
            settings=prod_settings,
        )
    assert exc_preview.value.status_code == 401


def test_production_fails_loudly_without_supabase_keys() -> None:
    bad_prod = Settings(
        environment="production",
        supabase_url="",
        supabase_anon_key="",
        dev_auth_secret="",
        llm_provider="gemini",
        llm_api_key="test-gemini-key",
    )
    with pytest.raises(RuntimeError, match="SUPABASE_URL and SUPABASE_ANON_KEY"):
        validate_production_settings(bad_prod)


def test_fake_llm_provider_rejected_in_production() -> None:
    fake_prod = Settings(
        environment="production",
        supabase_url="https://example.supabase.co",
        supabase_anon_key="anon-key",
        llm_provider="fake",
        llm_api_key="",
    )
    with pytest.raises(RuntimeError, match="LLM_PROVIDER=fake"):
        validate_production_settings(fake_prod)
    with pytest.raises(RuntimeError, match="LLM_PROVIDER=fake"):
        get_llm_client(fake_prod)

    missing_key_prod = Settings(
        environment="production",
        supabase_url="https://example.supabase.co",
        supabase_anon_key="anon-key",
        llm_provider="gemini",
        llm_api_key="",
    )
    with pytest.raises(RuntimeError, match="LLM_API_KEY"):
        get_llm_client(missing_key_prod)

    valid_prod = Settings(
        environment="production",
        supabase_url="https://example.supabase.co",
        supabase_anon_key="anon-key",
        llm_provider="gemini",
        llm_api_key="test-gemini-key",
    )
    validate_production_settings(valid_prod)
    assert isinstance(get_llm_client(valid_prod), GeminiLLMClient)
