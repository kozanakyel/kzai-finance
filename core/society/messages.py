"""Who reads what (plan 019 stage 5). Pure routing over the social graph — the society layer.

Channels and timing (``docs/plans/019-persona-agents.md`` §4):

* a **post** reaches the people who follow the sender — in Round B the same day when it
  was written in Round A, otherwise the next day;
* a **dm** reaches its recipient on the same rules; a direct question is answered inside
  the recipient's next decision (its ``dms``), not by a second call;
* a **group** message is written in the evening round after the close and read next day
  by the group's members.

The census lines of the checklist prompt ("most FOMO traders bought yesterday") are not
built here: influence travels along edges people actually have.
"""
from __future__ import annotations

from datetime import date
from typing import Iterable, Optional, Protocol

from core.society.models import DirectMessage, PersonaMessage, Social

MAX_FEED_ITEMS = 12


class Words(Protocol):
    """What an answer said aloud: a public post and direct messages (an arena's
    decision carries them, e.g. ``core.btc.models.PersonaDecision``)."""

    post: Optional[str]
    dms: list[DirectMessage]


def social_from_traits(traits: dict) -> Social | None:
    block = traits.get("social")
    return Social.model_validate(block) if block else None


def messages_from_decision(
    code: str, decision: Words, round_name: str, day: date, friends: Iterable[str]
) -> list[PersonaMessage]:
    """The post and the DMs a decision carried, as stored rows. Only friends receive DMs."""
    out: list[PersonaMessage] = []
    if decision.post:
        out.append(PersonaMessage(simulation_date=day, round=round_name, sender=code, kind="post", text=decision.post[:280]))
    allowed = set(friends)
    for dm in decision.dms:
        if dm.to in allowed:
            out.append(PersonaMessage(simulation_date=day, round=round_name, sender=code, kind="dm", recipient=dm.to, text=dm.text[:280]))
    return out


def _item(m: PersonaMessage, when: str) -> dict:
    return {"from": m.sender, "kind": m.kind, "to": m.recipient, "text": m.text, "when": when}


def build_feed(
    code: str,
    social: Social | None,
    today_round_a: Iterable[PersonaMessage],
    yesterday: Iterable[PersonaMessage],
) -> list[dict] | None:
    """What this person sees before deciding: posts from people they follow and DMs to
    them from today's Round A, plus everything addressed to them from yesterday (posts
    of the people they follow, their DMs, their groups' evening messages). Newest first,
    capped; None when there is nothing (missing information, not silence)."""
    follows = set(social.follows) if social else set()
    groups = set(social.groups) if social else set()
    feed: list[dict] = []
    for m in today_round_a:
        if m.sender == code:
            continue
        if m.kind == "post" and m.sender in follows:
            feed.append(_item(m, "today, round A"))
        elif m.kind == "dm" and m.recipient == code:
            feed.append(_item(m, "today, round A"))
    for m in yesterday:
        if m.sender == code:
            continue
        if m.kind == "post" and m.sender in follows:
            feed.append(_item(m, "yesterday"))
        elif m.kind == "dm" and m.recipient == code:
            feed.append(_item(m, "yesterday"))
        elif m.kind == "group" and m.recipient in groups:
            feed.append(_item(m, f"yesterday, {m.recipient}"))
    return feed[:MAX_FEED_ITEMS] or None


def group_members(socials: dict[str, Social | None]) -> dict[str, list[str]]:
    """group name -> member codes (sorted), from everyone's social block."""
    out: dict[str, list[str]] = {}
    for code, social in socials.items():
        for g in (social.groups if social else []):
            out.setdefault(g, []).append(code)
    return {g: sorted(members) for g, members in sorted(out.items())}


def top_posts(messages: Iterable[PersonaMessage], n: int = 3) -> list[dict]:
    """The day's first posts, for the mail and the analyst (words, never numbers of flow)."""
    posts = [m for m in messages if m.kind == "post"]
    return [{"code": m.sender, "round": m.round, "text": m.text} for m in posts[:n]]


__all__ = [
    "MAX_FEED_ITEMS",
    "build_feed",
    "group_members",
    "messages_from_decision",
    "social_from_traits",
    "top_posts",
]
