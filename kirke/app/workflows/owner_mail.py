"""Mail to the owner: the drafts, the night mail, failures. Shared by every workflow.

The owner is DIGEST_TO, or every subscriber with the owner role. A missing key or a refused send
is logged, never fatal: no workflow fails because a mail could not go out.
"""
from __future__ import annotations

import re

from app.config.settings import settings
from app.infra.mail.resend import ResendService
from app.shared.logger import get_logger

logger = get_logger("runs")


def plain_text(html: str) -> str:
    text = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", html)
    text = re.sub(r"<br\s*/?>|</p>|</h\d>|</li>|</tr>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t]+", " ", text)).strip()


async def owner_addresses() -> list[str]:
    from app.workflows.deterministic.digest.flow import digest_recipients

    return await digest_recipients()


async def mail_owner(mail: dict[str, str], tag: str) -> str | None:
    """Send the owner one mail; a missing key or a refused send is logged, never fatal."""
    to = await owner_addresses()
    service = ResendService()
    if not to or not service.configured:
        logger.warning("owner mail not sent (%s): no address or no RESEND_API_KEY", tag)
        return None
    try:
        return await service.send(to=to, subject=mail["subject"], html=mail["html"],
                                  text=mail.get("text") or plain_text(mail["html"]), from_=settings.mail_from, tags={"kind": tag},
                                  **({"idempotency_key": mail["key"]} if "key" in mail else {}))
    except Exception as exc:  # noqa: BLE001
        logger.warning("owner mail failed (%s): %s", tag, exc)
        return None
