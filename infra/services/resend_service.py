"""Resend transactional email — one HTTPS call, no SDK.

Used by the daily runner to mail the day's crowd result. Sending is the only
thing this does: composing lives in ``infra/services/daily_mail.py`` so it can
be unit-tested without a network.
"""
from __future__ import annotations

from typing import Any

import httpx

from core.config.settings import settings
from core.exceptions.errors import ExternalAPIError

RESEND_ENDPOINT = "https://api.resend.com/emails"


class ResendService:
    def __init__(self, api_key: str | None = None, timeout_s: float = 20.0) -> None:
        self.api_key = api_key if api_key is not None else settings.resend_api_key
        self.timeout_s = timeout_s

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    async def send(
        self,
        *,
        to: list[str],
        subject: str,
        html: str,
        text: str,
        from_: str,
        tags: dict[str, str] | None = None,
    ) -> str:
        """Send one email; returns Resend's message id. Raises ExternalAPIError on failure."""
        if not self.configured:
            raise ExternalAPIError("RESEND_API_KEY is not set")
        payload: dict[str, Any] = {"from": from_, "to": to, "subject": subject, "html": html, "text": text}
        if tags:
            payload["tags"] = [{"name": k, "value": v} for k, v in tags.items()]
        try:
            async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                response = await client.post(
                    RESEND_ENDPOINT,
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise ExternalAPIError(f"Resend request failed: {exc}") from exc
        if response.status_code >= 300:
            raise ExternalAPIError(f"Resend rejected the email: HTTP {response.status_code} {response.text[:300]}")
        data = response.json() if response.content else {}
        return str(data.get("id", ""))
