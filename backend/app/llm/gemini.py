"""Gemini REST API adapter implementing LLMClient with retries and JSON repair."""

import asyncio
import json
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.llm.base import ChatMessage, LLMResult, LLMTextResult

T = TypeVar("T", bound=BaseModel)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


class LLMProviderError(RuntimeError):
    """Raised when the upstream LLM provider fails after retries."""


class GeminiLLMClient:
    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        *,
        max_retries: int = 3,
        timeout_seconds: float = 45.0,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._max_retries = max_retries
        self._timeout = timeout_seconds

    async def _call_once(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: int,
    ) -> tuple[str, int, int]:
        url = f"{GEMINI_API_BASE}/{self._model}:generateContent"
        body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": max_output_tokens,
                "responseMimeType": "application/json",
            },
        }
        last_exc: Exception | None = None
        for attempt in range(self._max_retries):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    res = await client.post(
                        url,
                        params={"key": self._api_key},
                        json=body,
                    )
                if res.status_code in (429, 500, 502, 503, 504):
                    raise LLMProviderError(f"Transient Gemini error {res.status_code}")
                if res.status_code >= 400:
                    raise LLMProviderError(f"Gemini request failed ({res.status_code})")
                payload = res.json()
                candidates = payload.get("candidates") or []
                if not candidates:
                    raise LLMProviderError("Gemini returned no candidates.")
                parts = candidates[0].get("content", {}).get("parts") or []
                text = "".join(p.get("text", "") for p in parts)
                usage = payload.get("usageMetadata") or {}
                tokens_in = int(usage.get("promptTokenCount", 0))
                tokens_out = int(usage.get("candidatesTokenCount", 0))
                return text, tokens_in, tokens_out
            except (httpx.HTTPError, LLMProviderError) as exc:
                last_exc = exc
                if attempt + 1 < self._max_retries:
                    await asyncio.sleep(0.5 * (2**attempt))
        raise LLMProviderError(f"Gemini call failed after {self._max_retries} attempts: {last_exc}")

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
        max_output_tokens: int = 2048,
    ) -> LLMResult[T]:
        schema_json = json.dumps(schema.model_json_schema(), indent=2)
        prompt_with_schema = (
            f"{user_prompt}\n\nReturn ONLY valid JSON matching this schema:\n{schema_json}"
        )
        raw, tokens_in, tokens_out = await self._call_once(
            system_prompt=system_prompt,
            user_prompt=prompt_with_schema,
            max_output_tokens=max_output_tokens,
        )
        try:
            parsed = schema.model_validate_json(raw)
            return LLMResult(
                data=parsed,
                model=self._model,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
            )
        except ValidationError as first_err:
            # One repair retry with the validation error so transient formatting slips recover.
            repair_prompt = (
                "Your previous JSON output did not match the required schema.\n"
                f"Validation error: {first_err}\n\n"
                f"Previous output:\n{raw}\n\n"
                f"Fix the JSON so it strictly matches:\n{schema_json}"
            )
            repaired_raw, r_in, r_out = await self._call_once(
                system_prompt=system_prompt,
                user_prompt=repair_prompt,
                max_output_tokens=max_output_tokens,
            )
            parsed = schema.model_validate_json(repaired_raw)
            return LLMResult(
                data=parsed,
                model=self._model,
                tokens_in=tokens_in + r_in,
                tokens_out=tokens_out + r_out,
            )

    async def generate_text(
        self,
        *,
        system_prompt: str,
        messages: list[ChatMessage],
        max_output_tokens: int = 800,
    ) -> LLMTextResult:
        url = f"{GEMINI_API_BASE}/{self._model}:generateContent"
        contents = [
            {
                "role": "model" if m.role == "assistant" else "user",
                "parts": [{"text": m.content}],
            }
            for m in messages
        ]
        body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {
                "temperature": 0.4,
                "maxOutputTokens": max_output_tokens,
            },
        }
        last_exc: Exception | None = None
        for attempt in range(self._max_retries):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    res = await client.post(url, params={"key": self._api_key}, json=body)
                if res.status_code in (429, 500, 502, 503, 504):
                    raise LLMProviderError(f"Transient Gemini error {res.status_code}")
                if res.status_code >= 400:
                    raise LLMProviderError(f"Gemini request failed ({res.status_code})")
                payload = res.json()
                candidates = payload.get("candidates") or []
                if not candidates:
                    raise LLMProviderError("Gemini returned no candidates.")
                parts = candidates[0].get("content", {}).get("parts") or []
                text = "".join(p.get("text", "") for p in parts).strip()
                usage = payload.get("usageMetadata") or {}
                return LLMTextResult(
                    text=text,
                    model=self._model,
                    tokens_in=int(usage.get("promptTokenCount", 0)),
                    tokens_out=int(usage.get("candidatesTokenCount", 0)),
                )
            except (httpx.HTTPError, LLMProviderError) as exc:
                last_exc = exc
                if attempt + 1 < self._max_retries:
                    await asyncio.sleep(0.5 * (2**attempt))
        raise LLMProviderError(f"Gemini chat failed after {self._max_retries} attempts: {last_exc}")
