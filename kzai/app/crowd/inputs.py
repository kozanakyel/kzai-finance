"""What one person reads today: their pages, wallet, feed and the numbers of the day. Pure.

Built by the day chain from the ``MarketDay`` and the person's own state; the agent
turns it into the user message.
"""
from __future__ import annotations

import re

from app.crowd.config import RETAIL_ARCHETYPES, TRIGGER_TRAIT_KEYS
from app.finance.models import OrderSide, WalletState
from app.finance.reflexes import effective_reflexes, standing_orders_block
from app.people.models import Persona, PersonaDayRecord, ReadDepth, Tools
from app.people.personality import FinancialPersonalityType

WHALE = FinancialPersonalityType.WHALE_ACCUMULATOR.value


_ABBREVIATIONS = {"mr", "mrs", "ms", "dr", "st", "vs", "etc", "approx", "inc", "corp", "ltd", "jan", "feb", "mar",
                  "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec", "no", "fig", "est"}


def headline_of(text: str | None) -> str | None:
    """The section's first sentence, whole. A headline reader sees less of the paper,
    never a sentence cut in the middle (the 160-character cap went on 2026-11-07)."""
    if not text:
        return None
    text = text.strip()
    # A sentence ends at ". " followed by a capital, unless the word before is an initial or
    # an abbreviation ("U.S.", "Fed's Mr.", "approx."): those dots end no sentence.
    for m in re.finditer(r"\.\s+(?=[A-Z])", text):
        word = text[:m.start()].rsplit(None, 1)[-1] if text[:m.start()].strip() else ""
        if re.fullmatch(r"(?:[A-Za-z]\.)*[A-Za-z]", word) or word.lower() in _ABBREVIATIONS:
            continue
        return text[:m.start() + 1].strip()
    return text


def pages_for(persona: Persona, digest: dict[str, str | None] | None) -> dict | None:
    """This person's slice of the paper at their reading depth. None = no paper."""
    if digest is None:
        return None
    out: dict[str, str] = {}
    for section, depth in persona.reads.items():
        text = digest.get(section)
        if not text:
            continue
        out[section] = text if depth == ReadDepth.FULL.value else (headline_of(text) or "")
    return out or None


def social_for(
    persona: Persona,
    yesterday: dict[str, PersonaDayRecord],
    personas_by_code: dict[str, Persona],
    unit_name: str,
) -> dict | None:
    """Whale alert (public on-chain, one-day lag) and retail chatter (counts only)."""
    if not yesterday:
        return None
    social: dict[str, str | None] = {}
    if persona.sees_whale_alert:
        whales = [
            d for d in yesterday.values()
            if personas_by_code.get(d.persona_code, None) is not None
            and personas_by_code[d.persona_code].archetype == WHALE
        ]
        lines = []
        for d in whales:
            if d.order.side == OrderSide.HOLD:
                lines.append(f"{d.persona_code} did not move yesterday.")
            else:
                verb = "bought" if d.order.side == OrderSide.BUY else "sold"
                lines.append(f"Whale alert: a large wallet {verb} about ${abs(d.order.usd):,.0f} of {unit_name} yesterday.")
        social["whale_alert"] = " ".join(lines) or None
    if persona.sees_retail_chatter:
        parts = []
        for arch in RETAIL_ARCHETYPES:
            rows = [
                d for d in yesterday.values()
                if personas_by_code.get(d.persona_code) is not None
                and personas_by_code[d.persona_code].archetype == arch
                and d.persona_code != persona.persona_code
            ]
            if not rows:
                continue
            n = len(rows)
            b = sum(1 for d in rows if d.order.side == OrderSide.BUY)
            s = sum(1 for d in rows if d.order.side == OrderSide.SELL)
            label = arch.replace("_", " ")
            if b > n / 2:
                parts.append(f"most {label}s bought yesterday ({b} of {n})")
            elif s > n / 2:
                parts.append(f"most {label}s sold yesterday ({s} of {n})")
            else:
                parts.append(f"{label}s were mixed yesterday ({b} bought, {s} sold, {n - b - s} held of {n})")
        social["retail_chatter"] = "; ".join(parts) or None
    return social or None


def wallet_block(state: WalletState) -> dict:
    return {
        "cash_usd": round(state.cash_usd, 2),
        "units": round(state.units, 6),
        "avg_entry": round(state.avg_entry, 2) if state.avg_entry else None,
        "unrealized_pnl_pct": round(state.unrealized_pnl_pct, 2) if state.unrealized_pnl_pct is not None else None,
        "realized_pnl_usd": round(state.realized_pnl_usd, 2),
        "equity_usd": round(state.equity_usd, 2),
        "drawdown_pct": round(state.drawdown_pct, 2),
        "days_in_position": state.days_in_position,
        "losing_streak": state.losing_streak,
        "regret_flag": state.regret_flag,
        "mood": state.mood,
    }


def build_persona_payload(
    persona: Persona,
    state: WalletState,
    market: dict,
    sentiment: dict,
    digest: dict[str, str | None] | None,
    social: dict | None,
) -> dict:
    traits = persona.traits
    # A person with standing orders is told what runs for them in code.
    # The key is present only for people who have them, so older populations' inputs
    # (and their stored hashes) do not move.
    standing = standing_orders_block(effective_reflexes(traits, state))
    return {
        "me": {
            "code": persona.persona_code,
            "archetype": persona.archetype,
            "backstory": traits.get("backstory", ""),
            "loss_tolerance_pct": traits.get("loss_tolerance_pct"),
            "patience_days": traits.get("patience_days"),
            "leverage": traits.get("leverage"),
            "cooling_off": state.losing_streak >= 2,
            # The person's own trigger thresholds, only when they have them.
            **{k: traits[k] for k in TRIGGER_TRAIT_KEYS if k in traits},
            **({"standing_orders": standing} if standing else {}),
        },
        "market": market,
        "sentiment": sentiment,
        "my_pages": pages_for(persona, digest),
        "social": social,
        "wallet": wallet_block(state),
        "my_journal": list(state.journal),
    }


# What a person with a written life is not told about themselves (see build_judgement_payload).
LIFE_HIDDEN_ME_KEYS = ("archetype", "subtype", "loss_tolerance_pct", "patience_days", "leverage")


def build_judgement_payload(
    persona: Persona,
    state: WalletState,
    market: dict,
    sentiment: dict,
    digest: dict[str, str | None] | None,
    feed: list[dict] | None = None,
    experience: list[str] | None = None,
    tool_results: list[dict] | None = None,
    bored: bool = False,
    asset: dict | None = None,
    life_written: bool = False,
    follows: list[dict] | None = None,
    seen_around: list[dict] | None = None,
    journal: list[str] | None = None,
    day_so_far: list[dict] | None = None,
    last_outlook: dict | None = None,
    desk: dict | None = None,
) -> dict:
    """The ten-block user message of the ``decide`` task. The person's
    own size table, friends and tools ride in ``me``; the standing orders that run for
    them in code are a block of their own; the census chatter of the checklist prompt is
    replaced by the feed and is absent here.

    A person with a written life is not told their type or their numeric thresholds
    (``archetype``, ``subtype``, ``loss_tolerance_pct``, ``patience_days``): they decide from
    their life, and the code still uses those numbers for attention and standing orders. Nor are
    they given a ``leverage``: every wallet here is spot."""
    traits = persona.traits
    social = traits.get("social") or {}
    payload = {
        "me": {
            "code": persona.persona_code,
            "archetype": persona.archetype,
            "subtype": persona.subtype,
            "backstory": traits.get("backstory", ""),
            "loss_tolerance_pct": traits.get("loss_tolerance_pct"),
            "patience_days": traits.get("patience_days"),
            "leverage": traits.get("leverage"),
            "cooling_off": state.losing_streak >= 2,
            "bored": bored,                     # More quiet days than my patience
            "sizes": traits.get("sizes"),
            "friends": social.get("friends") or {},
            "follows": follows if follows is not None else [{"code": c} for c in social.get("follows") or []],
            "tools": traits.get("tools"),
        },
        "asset": asset,
        "market": market,
        "sentiment": sentiment,
        "my_pages": pages_for(persona, digest),
        "my_desk": desk,
        "feed": feed,
        "seen_around": seen_around,
        "my_day_so_far": day_so_far,
        "my_last_outlook": last_outlook,
        "wallet": wallet_block(state),
        "my_standing_orders": standing_orders_block(effective_reflexes(traits, state), state.disarmed_reflexes),
        "my_experience": experience,
        # Every line I ever wrote, from my own days; the wallet keeps only the last few.
        "my_journal": list(journal) if journal is not None else list(state.journal),
        "tool_results": tool_results,
    }
    if desk is None:
        payload.pop("my_desk")
    if life_written:
        payload["me"] = {k: v for k, v in payload["me"].items() if k not in LIFE_HIDDEN_ME_KEYS}
    return payload


def tools_of(persona: Persona) -> Tools | None:
    """The person's tool budgets from their yaml (``traits["tools"]``), or None."""
    block = persona.traits.get("tools")
    return Tools.model_validate(block) if block else None
