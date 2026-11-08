"""Who reads whom, and how that changes. Pure.

A person's follows on a day are their seed list (``persona.yaml``) with every earlier
``persona_relations`` row applied in order. The person proposes a change in their decide
answer; the code decides whether it stands:

* they can follow only someone they could see today (their feed, what is going around,
  their friends), never themselves, and at most ``MAX_FOLLOWS`` people;
* they can unfollow only someone they follow;
* at most one follow and one unfollow a day, a reason in their own words for each;
* no turning back on the same person within ``COOLDOWN_DAYS``.

What is going around (``seen_around``) is how people find someone new: a few of the
day's posts by people they do not follow, picked first from those their friends and
group mates read, then from broadcasters, then from whoever is most read. Someone who
lives offline sees none of it and changes nobody.

Each followed person comes with a track: how all their buys and sells so far stand at
today's close. Facts from the ledger, no verdict.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date, timedelta

from app.people.models import FollowChange, PersonaDayRecord
from app.society.models import PersonaMessage, PersonaRelation

MAX_FOLLOWS = 5
COOLDOWN_DAYS = 7
SEEN_AROUND = 2
OFFLINE = "offline"
BROADCASTER = "broadcaster"


def current_follows(
    seed: Mapping[str, Iterable[str]], events: Iterable[PersonaRelation], before: date | None = None
) -> dict[str, list[str]]:
    """Seed lists with the ledger applied in date order (rows dated ``before`` or later ignored)."""
    out = {code: list(dict.fromkeys(codes)) for code, codes in seed.items()}
    for e in sorted(events, key=lambda r: (r.simulation_date, r.created_at)):
        if before is not None and e.simulation_date >= before:
            continue
        mine = out.setdefault(e.persona_code, [])
        if e.kind == "follow" and e.other_code not in mine:
            mine.append(e.other_code)
        elif e.kind == "unfollow" and e.other_code in mine:
            mine.remove(e.other_code)
    return out


def follower_counts(follows: Mapping[str, Iterable[str]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for codes in follows.values():
        for c in codes:
            counts[c] = counts.get(c, 0) + 1
    return counts


def track(days: Iterable[PersonaDayRecord], close: float, day: date, window: int | None = None) -> str:
    """One line on a person's orders (all of them, or the last ``window`` days) at today's close."""
    since = date.min if window is None else day - timedelta(days=window)
    buys = [d.order for d in days if since <= d.simulation_date < day and d.order.side.value == "BUY" and d.order.price]
    sells = [d.order for d in days if since <= d.simulation_date < day and d.order.side.value == "SELL" and d.order.price]
    if not buys and not sells:
        return "no buys or sells yet" if window is None else f"no buys or sells in the last {window} days"
    parts = []
    if buys:
        up = sum(1 for o in buys if close > o.price)
        parts.append(f"{len(buys)} buy(s), {up} now above the price paid")
    if sells:
        lower = sum(1 for o in sells if close < o.price)
        parts.append(f"{len(sells)} sell(s), {lower} now below the price sold")
    return ("so far: " if window is None else f"last {window} days: ") + "; ".join(parts)


def follows_view(
    code: str, follows: Mapping[str, list[str]], days_by_code: Mapping[str, list[PersonaDayRecord]],
    close: float, day: date,
) -> list[dict]:
    """The people I read, each with their track, for ``me.follows``."""
    return [{"code": c, "track": track(days_by_code.get(c, []), close, day)} for c in follows.get(code, [])]


def seen_around(
    code: str,
    follows: Mapping[str, list[str]],
    friends: Mapping[str, Iterable[str]],
    group_mates: Mapping[str, Iterable[str]],
    roles: Mapping[str, str],
    posts: Iterable[PersonaMessage],
    n: int = SEEN_AROUND,
) -> list[dict] | None:
    """Up to ``n`` posts by people I do not follow, one per author; None when there are none."""
    if roles.get(code) == OFFLINE:
        return None
    mine = set(follows.get(code, []))
    near = set(friends.get(code, [])) | set(group_mates.get(code, []))
    read_by_near = {c for person in near for c in follows.get(person, [])}
    counts = follower_counts(follows)
    latest: dict[str, PersonaMessage] = {}
    for m in posts:
        if m.kind == "post" and m.sender != code and m.sender not in mine:
            latest[m.sender] = m
    if not latest:
        return None

    def rank(author: str) -> tuple:
        return (author in read_by_near, roles.get(author) == BROADCASTER, counts.get(author, 0), author)

    picked = sorted(latest, key=rank, reverse=True)[:n]
    return [{"from": a, "text": latest[a].text, "followers": counts.get(a, 0),
             "why_you_see_it": ("people you know read them" if a in read_by_near
                                else "they post to everyone" if roles.get(a) == BROADCASTER else "widely read")}
            for a in picked]


def visible_codes(payload: dict) -> set[str]:
    """Whom a person could have seen today: authors in their feed and in what is going around, and friends."""
    seen = {str(i.get("from")) for i in (payload.get("feed") or []) if i.get("from")}
    seen |= {str(i.get("from")) for i in (payload.get("seen_around") or []) if i.get("from")}
    seen |= set(((payload.get("me") or {}).get("friends") or {}).keys())
    return seen


def accept_changes(
    code: str,
    follow: FollowChange | None,
    unfollow: FollowChange | None,
    follows_now: list[str],
    visible: set[str],
    population: set[str],
    history: Iterable[PersonaRelation],
    day: date,
    role: str = "",
) -> tuple[list[PersonaRelation], list[str]]:
    """The rows that stand, and a note for each change refused."""
    if role == OFFLINE:
        return [], ["offline: no follow changes"] if (follow or unfollow) else []
    rows: list[PersonaRelation] = []
    notes: list[str] = []
    recent = {e.other_code for e in history
              if e.persona_code == code and day - timedelta(days=COOLDOWN_DAYS) < e.simulation_date < day}
    after = list(follows_now)

    def reason(change: FollowChange) -> str:
        return " ".join(str(change.why or "").split())

    if unfollow is not None:
        other = unfollow.code.strip()
        if other not in after:
            notes.append(f"unfollow {other}: not followed")
        elif other in recent:
            notes.append(f"unfollow {other}: changed within {COOLDOWN_DAYS} days")
        elif not reason(unfollow):
            notes.append(f"unfollow {other}: no reason")
        else:
            after.remove(other)
            rows.append(PersonaRelation(simulation_date=day, persona_code=code, other_code=other, kind="unfollow",
                                        reason=reason(unfollow)))
    if follow is not None:
        other = follow.code.strip()
        if other == code or other not in population:
            notes.append(f"follow {other}: not a person here")
        elif other in after:
            notes.append(f"follow {other}: already followed")
        elif other not in visible:
            notes.append(f"follow {other}: not seen today")
        elif other in recent:
            notes.append(f"follow {other}: changed within {COOLDOWN_DAYS} days")
        elif len(after) >= MAX_FOLLOWS:
            notes.append(f"follow {other}: already following {MAX_FOLLOWS}")
        elif not reason(follow):
            notes.append(f"follow {other}: no reason")
        else:
            rows.append(PersonaRelation(simulation_date=day, persona_code=code, other_code=other, kind="follow",
                                        reason=reason(follow)))
    return rows, notes


__all__ = [
    "COOLDOWN_DAYS",
    "MAX_FOLLOWS",
    "SEEN_AROUND",
    "accept_changes",
    "current_follows",
    "follower_counts",
    "follows_view",
    "seen_around",
    "track",
    "visible_codes",
]
