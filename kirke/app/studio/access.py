"""Keep Cloudflare Access's email list in step with Studio's members (gate B).

Access in front of studio.kirkeai.org lets in only the emails in one Zero Trust list (the policy rule "Emails
in list"). When the owner approves a guest, their email is appended to that list; when a guest is revoked, it
is removed. Studio still checks ``studio_members`` on every request (app/studio/auth.py), so the list is the
outer door and the table is the inner one: a revoked guest is out at once even if a sync fails.

    PATCH /accounts/{account_id}/gateway/lists/{list_id}   {"append": [{"value": email}], "remove": [email]}

Needs CF_API_TOKEN (Zero Trust edit on the account), CF_ACCOUNT_ID and CF_ACCESS_LIST_ID. Without them a sync
is skipped and reported, never fatal: the worker retries rows whose access_synced_at is empty.
"""
from __future__ import annotations

from typing import Any

import httpx

from app.config.settings import settings
from app.shared.logger import get_logger

logger = get_logger("studio")
API = "https://api.cloudflare.com/client/v4"


def configured() -> bool:
    return bool(settings.cf_api_token and settings.cf_account_id and settings.cf_access_list_id)


async def sync(email: str, *, allow: bool) -> bool:
    """Put ``email`` on the Access list (allow) or take it off. True when Cloudflare accepted the change."""
    if not configured():
        logger.warning("access list not synced for %s: CF_API_TOKEN, CF_ACCOUNT_ID or CF_ACCESS_LIST_ID missing", email)
        return False
    body: dict[str, Any] = ({"append": [{"value": email, "description": "Kirke Studio guest"}]} if allow
                            else {"remove": [email]})
    url = f"{API}/accounts/{settings.cf_account_id}/gateway/lists/{settings.cf_access_list_id}"
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.patch(url, json=body, headers={"Authorization": f"Bearer {settings.cf_api_token}"})
        data = resp.json() if resp.content else {}
    except Exception as exc:  # noqa: BLE001
        logger.warning("access list sync failed for %s: %s", email, exc)
        return False
    if resp.status_code >= 400 or not data.get("success", False):
        errors = data.get("errors") or resp.text[:300]
        # Appending an email already on the list, or removing one not there, is the state we want.
        if any("exist" in str(e).lower() or "not found" in str(e).lower() for e in (errors if isinstance(errors, list) else [errors])):
            return True
        logger.warning("access list sync refused for %s: %s %s", email, resp.status_code, errors)
        return False
    return True
