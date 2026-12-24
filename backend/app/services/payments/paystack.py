"""Paystack client: transaction initialize, server-side verify, and HMAC-SHA512 webhooks.

When `PAYSTACK_SECRET_KEY` is unset (local dev / automated tests), operates in
deterministic test-stub mode so checkout and verification flows can be tested
end-to-end without live keys.
"""

import hashlib
import hmac
from dataclasses import dataclass

import httpx

from app.config import Settings

PAYSTACK_BASE = "https://api.paystack.co"


@dataclass(frozen=True)
class PaystackInitResult:
    reference: str
    authorization_url: str


def verify_webhook_signature(raw_body: bytes, signature: str | None, secret_key: str) -> bool:
    if not signature or not secret_key:
        return False
    expected = hmac.new(secret_key.encode("utf-8"), raw_body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(expected, signature.strip().lower())


class PaystackClient:
    def __init__(self, settings: Settings) -> None:
        self._secret = settings.paystack_secret_key
        self._frontend_url = settings.frontend_url.rstrip("/")

    @property
    def is_live_configured(self) -> bool:
        return bool(self._secret)

    async def initialize_transaction(
        self,
        *,
        email: str,
        amount_kobo: int,
        reference: str,
        metadata: dict[str, str],
    ) -> PaystackInitResult:
        callback_url = f"{self._frontend_url}/plans?reference={reference}"
        if not self._secret:
            return PaystackInitResult(
                reference=reference,
                authorization_url=f"{callback_url}&test_checkout=1",
            )

        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.post(
                f"{PAYSTACK_BASE}/transaction/initialize",
                headers={"Authorization": f"Bearer {self._secret}"},
                json={
                    "email": email,
                    "amount": amount_kobo,
                    "currency": "NGN",
                    "reference": reference,
                    "callback_url": callback_url,
                    "channels": ["card", "bank", "ussd", "bank_transfer"],
                    "metadata": metadata,
                },
            )
            res.raise_for_status()
            data = res.json()["data"]
            return PaystackInitResult(
                reference=str(data["reference"]),
                authorization_url=str(data["authorization_url"]),
            )

    async def verify_transaction(self, reference: str) -> bool:
        if not self._secret:
            return True

        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.get(
                f"{PAYSTACK_BASE}/transaction/verify/{reference}",
                headers={"Authorization": f"Bearer {self._secret}"},
            )
            if res.status_code >= 400:
                return False
            data = res.json().get("data") or {}
            return str(data.get("status", "")).lower() == "success"
