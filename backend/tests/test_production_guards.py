"""Tests proving dev/demo auth and FakeLLMClient cannot be active in production."""

import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.auth.jwt import get_current_user
from app.config import Settings, validate_production_settings
from app.db.repository import SupabaseDataStore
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


def test_supabase_service_headers_support_sb_secret_and_legacy_jwt() -> None:
    sb_secret_store = SupabaseDataStore(
        Settings(
            environment="test",
            supabase_url="https://example.supabase.co",
            supabase_anon_key="sb_publishable_test",
            supabase_service_role_key="sb_secret_test_key_value",  # noqa: S106
        )
    )
    secret_headers = sb_secret_store._service_headers()
    assert secret_headers["apikey"] == "sb_secret_test_key_value"
    assert "Authorization" not in secret_headers

    legacy_store = SupabaseDataStore(
        Settings(
            environment="test",
            supabase_url="https://example.supabase.co",
            supabase_anon_key="eyJlegacy.anon.jwt",
            supabase_service_role_key="eyJlegacy.service.jwt",  # noqa: S106
        )
    )
    legacy_headers = legacy_store._service_headers()
    assert legacy_headers["apikey"] == "eyJlegacy.service.jwt"
    assert legacy_headers["Authorization"] == "Bearer eyJlegacy.service.jwt"
