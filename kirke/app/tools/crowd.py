"""The crowd desk's tools: KZAI's simulated crowd, read through its API and counted in code.

Reading tools file what KZAI's API answered, shaped by the views in ``app/kzai/views.py``
(temperaments only, never one person). Arithmetic tools count over the run's stored days
(``state.days``, loaded once per run) and file what they computed, so every figure the desk
reports carries an evidence id. A window defaults to the run's window.
"""
from __future__ import annotations

import asyncio
from datetime import date
from typing import Any, Callable

from pydantic_ai.toolsets import FunctionToolset

from app.crowd import compute
from app.evidence.log import Datum
from app.kzai.public import kzai_public_url
from app.kzai.coins import ALTCOINS, COINS, coin_days, coin_id, side_by_side
from app.kzai.days import calendar, days_of
from app.kzai.sources import kzai_anchor_proof, kzai_day_route, kzai_route
from app.kzai.views import voices_view
from app.tools.base import Ctx, failure, file_computed, filed

RECORD = "KZAI record, computed by Kirke"
NEWS_CHARS = 1500           # each newspaper section as the desk reads it, unless it asks for one section in full


def _window(ctx: Ctx, start: str | None, end: str | None) -> tuple[date, date]:
    lo = date.fromisoformat(start) if start else ctx.deps.window_start
    hi = date.fromisoformat(end) if end else ctx.deps.window_end
    if lo > hi:
        raise ValueError("start must be on or before end")
    return lo, hi


def _day(value: str) -> str:
    return date.fromisoformat(value).isoformat()


def _alt(coin: str | None) -> tuple[str, ...]:
    """No extra argument for Bitcoin (the cache keys stay as they were); the symbol for an altcoin."""
    cid = coin_id(coin)
    return () if cid == "bitcoin" else (COINS[cid][0],)


async def _computed(ctx: Ctx, what: str, kind: str, work: Callable[[list[dict[str, Any]]], Any]) -> dict[str, Any]:
    """Count over the run's KZAI days and file the result as evidence."""
    source = f"{RECORD}: {what}"
    try:
        days = await days_of(ctx.deps)
        if not days:
            return failure(source, "no KZAI day is stored and the API could not be reached")
        data = work(days)
    except Exception as exc:  # noqa: BLE001 - a tool never raises
        return failure(source, f"{type(exc).__name__}: {exc}")
    return await file_computed(ctx, Datum(source, kzai_public_url("record"), data, kind=f"crowd.{kind}"))


# --- reading the record and a day ---


async def crowd_latest(ctx: Ctx, coin: str | None = None) -> dict[str, Any]:
    """The newest stored KZAI day: the verdict, what the crowd said (how many read the day bearish,
    bullish, unclear) and did (buyers, sellers, holders, asleep; dollars bought, sold and net), flows by
    temperament and the standing orders that fired.
    Dollars are USD. Use it first when the question is "what did the crowd do?".

    Args:
        coin: bitcoin (default), ethereum or starknet.
    """
    try:
        extra = _alt(coin)
    except ValueError as exc:
        return failure("KZAI latest", str(exc))
    return await filed(ctx, "KZAI latest", lambda: kzai_route("latest", *extra))


async def crowd_record(ctx: Ctx) -> dict[str, Any]:
    """The whole record of the live crowd: profit and loss by temperament and subtype, the crowd
    against buy-and-hold (percent), the verdict hit rate by KZAI's band method, replay and live day
    counts, and the equity series (crowd, buy-and-hold, market maker, closes). Use it for how the crowd
    has done over time. For calls judged right or wrong, use crowd_scorecard instead."""
    return await filed(ctx, "KZAI record", lambda: kzai_route("record"))


async def crowd_calendar(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict[str, Any]:
    """One line per stored day: close (USD), 24-hour and 7-day move (%), RSI, verdict, how many read the day
    bearish or bullish, buyers, sellers, holders, asleep, dollars bought, sold and net, crowd equity and
    its cash share (0 to 1). Use it to find the days worth reading in full.

    Args:
        start: first day, YYYY-MM-DD (default: the run's window start).
        end: last day, YYYY-MM-DD (default: the run's window end).
    """
    try:
        lo, hi = _window(ctx, start, end)
    except ValueError as exc:
        return failure(RECORD, str(exc))
    return await _computed(ctx, "one line per stored day", "calendar",
                           lambda days: {"start": str(lo), "end": str(hi),
                                         "days": [r for r in calendar(days) if str(lo) <= r["date"] <= str(hi)],
                                         "first_stored_day": days[0]["run"]["simulation_date"],
                                         "last_stored_day": days[-1]["run"]["simulation_date"]})


async def crowd_day(ctx: Ctx, day: str, coin: str | None = None) -> dict[str, Any]:
    """One stored day in full: everything crowd_latest has, plus the sentiment scores the crowd saw
    (-1 to 1), the cash share of its money, and one anonymous row per person under their temperament:
    action, order in USD, trigger (judgement = their own decision; stop_loss, rebalance_buy, dca = a
    standing order), how they read the day, conviction, mood and unrealized result (%).

    Args:
        day: the close to read, YYYY-MM-DD.
        coin: bitcoin (default), ethereum or starknet.
    """
    try:
        day = _day(day)
        extra = _alt(coin)
    except ValueError as exc:
        return failure("KZAI day", str(exc))
    return await filed(ctx, f"KZAI day {day}", lambda: kzai_day_route("day", day, *extra))


async def crowd_story(ctx: Ctx, day: str) -> dict[str, Any]:
    """The day's story from the ledger: the day's move (%), and which temperaments chased the green
    candle, sold the red one, copied a leader (follower and leader temperaments), were stopped out or
    made a round trip, with dollars and prices. Use it to explain why the crowd was wrong on a day.

    Args:
        day: the close to read, YYYY-MM-DD.
    """
    try:
        day = _day(day)
    except ValueError as exc:
        return failure("KZAI story", str(exc))
    return await filed(ctx, f"KZAI story {day}", lambda: kzai_day_route("story", day))


async def _newspaper(day: str, section: str | None, extra: tuple[str, ...] = ()) -> Datum:
    datum = await kzai_day_route("newspaper", day, *extra)
    data = dict(datum.data)
    digest = data.get("digest") or {}
    if section:
        if section not in digest:
            raise ValueError(f"no section {section!r}; the sections are {', '.join(digest)}")
        data["digest"] = {section: digest[section]}
        data["headlines"] = {section: (data.get("headlines") or {}).get(section)}
    else:
        data["digest"] = {k: (v[:NEWS_CHARS] + " [...]" if isinstance(v, str) and len(v) > NEWS_CHARS else v)
                          for k, v in digest.items()}
        data["note"] = f"each section is cut to {NEWS_CHARS} characters; ask for one section to read it in full"
    return Datum(datum.source, datum.url, data, kind=datum.kind)


async def crowd_newspaper(ctx: Ctx, day: str, section: str | None = None, coin: str | None = None) -> dict[str, Any]:
    """The newspaper the crowd read before that close: headlines and the digest by section (front_page,
    macro_economic, regulatory_political, geopolitical_global, markets, coin_news, market_analysis,
    technical_trading, social_pulse). Without a section each one is cut short; name a section to read it
    in full. It is the crowd's input, not Kirke's news research.

    Args:
        day: the close, YYYY-MM-DD.
        section: one section to read in full (optional).
        coin: bitcoin (default), ethereum or starknet. The general sections are one global edition
            every coin shares; only the coin's own desk differs.
    """
    try:
        day = _day(day)
        extra = _alt(coin)
    except ValueError as exc:
        return failure("KZAI newspaper", str(exc))
    return await filed(ctx, f"KZAI newspaper {day}", lambda: _newspaper(day, section, extra))


async def _messages(ctx: Ctx, day: str, kind: str | None, limit: int) -> Datum:
    stored = next((d for d in await days_of(ctx.deps) if d["run"]["simulation_date"] == day), None)
    if stored is not None:
        rows = compute.messages_with_actions(stored, kind)
        url = kzai_public_url("messages", day)
    else:
        datum = await kzai_day_route("messages", day)
        rows = [m for m in datum.data.get("messages") or [] if not kind or m.get("kind") == kind]
        url = datum.url
    return Datum(f"KZAI messages, {day}", url, {"date": day, "kind": kind or "all", "n_messages": len(rows),
                                                "shown": min(len(rows), limit), "messages": rows[:limit]},
                 kind="kzai.messages")


async def crowd_messages(ctx: Ctx, day: str, kind: str | None = None, limit: int = 40) -> dict[str, Any]:
    """What the crowd said to each other on a day: posts, direct messages and group talk, each with the
    speaker's temperament, what the speaker did that day (bought, sold, held) and how they read it (a
    group message names its channel, such as fomo-chat). The words are the simulated people's own, codes
    removed; quote them exactly and only by temperament and day.

    Args:
        day: the close, YYYY-MM-DD.
        kind: post, dm or group (optional; default all).
        limit: at most this many messages (default 40).
    """
    try:
        day = _day(day)
    except ValueError as exc:
        return failure("KZAI messages", str(exc))
    return await filed(ctx, f"KZAI messages {day}", lambda: _messages(ctx, day, kind, max(1, min(int(limit), 120))))


async def crowd_voices(ctx: Ctx, day: str, limit: int = 12, coin: str | None = None) -> dict[str, Any]:
    """The crowd's own words on a day: up to twelve journal lines, each with the writer's temperament, what
    they did (bought, sold, held), whether their own decision or a standing order placed it, how they read
    the day and their mood. Everyone who traded by choice comes first, then, temperament by temperament,
    those who waited with a reason, then at most two whose stop-loss traded for them. Quote a line exactly,
    by temperament and day ("a cautious investor, 9 November"); [brackets] mark a person's own dollar sums
    and coin holdings, which were removed.

    Args:
        day: the close, YYYY-MM-DD.
        limit: at most this many lines (default 12).
        coin: bitcoin (default), ethereum or starknet.
    """
    source = "KZAI journals, chosen and anonymised by Kirke"
    try:
        day = _day(day)
        extra = _alt(coin)
        if extra:
            source = f"{source} ({extra[0]})"
            days = await coin_days(extra[0])
        else:
            days = await days_of(ctx.deps)
        stored = next((d for d in days if d["run"]["simulation_date"] == day), None)
        if stored is None:
            return failure(source, f"no stored KZAI day {day}; the record runs {days[0]['run']['simulation_date']} to "
                                   f"{days[-1]['run']['simulation_date']}" if days else "no KZAI day is stored")
        data = voices_view(stored, [d["run"].get("close") for d in days], max(1, min(int(limit), 20)))
    except Exception as exc:  # noqa: BLE001
        return failure(source, f"{type(exc).__name__}: {exc}")
    return await file_computed(ctx, Datum(f"{source}, {day}", kzai_public_url("day", day, *extra), data, kind="crowd.voices"))


async def crowd_people(ctx: Ctx, coin: str | None = None) -> dict[str, Any]:
    """The crowd today by temperament: how many people, equity and cash (USD), cash share (%), coins held,
    how many hold coins, average result (%), moods, subtypes, days in position, and where their stop-loss
    orders sit (median distance below cost, %). Never one person.

    Args:
        coin: bitcoin (default), ethereum or starknet; each coin has its own wallets.
    """
    try:
        extra = _alt(coin)
    except ValueError as exc:
        return failure("KZAI people", str(exc))
    return await filed(ctx, "KZAI people", lambda: kzai_route("people", *extra))


async def crowd_beliefs(ctx: Ctx) -> dict[str, Any]:
    """How many weekly belief notes each temperament wrote, by Sunday. The notes themselves are private.
    Rarely needed."""
    return await filed(ctx, "KZAI beliefs", lambda: kzai_route("beliefs"))


async def crowd_scorecard(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict[str, Any]:
    """KZAI's scorecard: every call of the live crowd (a bullish or bearish verdict) and whether the next
    close moved the same way, with the moves 3 and 7 stored days later (%), the hit rate, the wrong days,
    and the whole record's counts and money (crowd against holding). Small samples: print n.

    Args:
        start: first day, YYYY-MM-DD (default: the whole record).
        end: last day, YYYY-MM-DD (default: the whole record).
    """
    source = "KZAI scorecard, with forward moves computed by Kirke"
    try:
        lo = _day(start) if start else None
        hi = _day(end) if end else None
        view = await kzai_route("scorecard")
        days = await days_of(ctx.deps)
        data = compute.scorecard_calls(view.data, days, lo, hi)
    except Exception as exc:  # noqa: BLE001
        return failure(source, f"{type(exc).__name__}: {exc}")
    return await file_computed(ctx, Datum(source, view.url, data, kind="crowd.scorecard"))


async def _anchors(day: str | None) -> Datum:
    datum = await kzai_route("anchors")
    data = dict(datum.data)
    if day:
        data["proof"] = (await kzai_anchor_proof(day)).data
    return Datum(datum.source, datum.url, data, kind=datum.kind)


async def crowd_anchors(ctx: Ctx, day: str | None = None) -> dict[str, Any]:
    """KZAI's hash chain over its stored days: which days are fingerprinted, under which root hash, and
    whether the Bitcoin timestamp is confirmed (ots_status, bitcoin_height). With a day, also the size and
    SHA-256 of that day's OpenTimestamps proof. Use it for a provenance line.

    Args:
        day: an anchored day whose proof to describe, YYYY-MM-DD (optional).
    """
    try:
        day = _day(day) if day else None
    except ValueError as exc:
        return failure("KZAI anchors", str(exc))
    return await filed(ctx, "KZAI anchors", lambda: _anchors(day))


# --- the altcoin crowds ---


async def altcoin_crowds(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict[str, Any]:
    """The altcoin crowds beside Bitcoin's over a window: the same 38 simulated people also trade
    Ethereum and Starknet (since 2026-12-19), each coin from a separate $10M wallet. Per coin: days stored,
    the close the crowd saw and its change (%), verdict counts, dollars bought, sold and net, the share of
    selling done by stop-losses, net dollars by temperament. Per day: each coin's verdict, net flow as a share
    of that crowd's equity (%) and the day's move. Then the splits: days the crowds' verdicts differed on
    the same news, sharpest first, with the temperaments that bought one coin and sold another that day.
    Use it for the weekly "Altcoin crowds" section and any question comparing the coins; then quote the
    sharpest split with crowd_voices(day, coin=...). The other arithmetic tools read Bitcoin only.

    Args:
        start: first day, YYYY-MM-DD (default: the run's window start).
        end: last day, YYYY-MM-DD (default: the run's window end).
    """
    source = f"{RECORD}: the three crowds side by side"
    try:
        lo, hi = _window(ctx, start, end)
        btc = await days_of(ctx.deps)
        alts = await asyncio.gather(*[coin_days(COINS[c][0], lo, hi) for c in ALTCOINS])
        data = side_by_side({"bitcoin": btc, **dict(zip(ALTCOINS, alts))}, lo, hi)
    except Exception as exc:  # noqa: BLE001
        return failure(source, f"{type(exc).__name__}: {exc}")
    return await file_computed(ctx, Datum(source, kzai_public_url("record"), data, kind="crowd.altcoins"))


# --- the arithmetic ---


async def said_vs_did(ctx: Ctx, start: str | None = None, end: str | None = None,
                      by_temperament: bool = False) -> dict[str, Any]:
    """What the crowd said against what it did. Per day: how many read the day bearish or bullish, and how
    many sold, bought, held or slept. With by_temperament, the window's person-days by temperament
    instead: reads, actions and the gaps (bought while reading bearish, held while reading bearish...).

    Args:
        start: first day, YYYY-MM-DD (default: the run's window start).
        end: last day, YYYY-MM-DD (default: the run's window end).
        by_temperament: split by temperament over the whole window (default false).
    """
    try:
        lo, hi = _window(ctx, start, end)
    except ValueError as exc:
        return failure(RECORD, str(exc))
    if by_temperament:
        return await _computed(ctx, "what each temperament said and did", "said_vs_did_by_temperament",
                               lambda days: compute.said_vs_did_by_temperament(days, lo, hi))
    return await _computed(ctx, "what the crowd said and did, by day", "said_vs_did",
                           lambda days: {"start": str(lo), "end": str(hi), "days": compute.said_vs_did(days, lo, hi)})


async def net_flow(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict[str, Any]:
    """Per day: dollars the crowd bought, sold and the difference (net flow, USD; negative = net selling),
    the verdict, and over the window the total and how many days were net in or out.

    Args:
        start: first day, YYYY-MM-DD (default: the run's window start).
        end: last day, YYYY-MM-DD (default: the run's window end).
    """
    try:
        lo, hi = _window(ctx, start, end)
    except ValueError as exc:
        return failure(RECORD, str(exc))
    return await _computed(ctx, "net flow by day", "net_flow", lambda days: compute.net_flow_by_day(days, lo, hi))


async def flow_by_temperament(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict[str, Any]:
    """Over the window, by temperament: buy, sell and hold decisions (person-days) and dollars bought, sold
    and net (USD). Use it when the question is who bought and who sold.

    Args:
        start: first day, YYYY-MM-DD (default: the run's window start).
        end: last day, YYYY-MM-DD (default: the run's window end).
    """
    try:
        lo, hi = _window(ctx, start, end)
    except ValueError as exc:
        return failure(RECORD, str(exc))
    return await _computed(ctx, "flows by temperament", "flow_by_temperament",
                           lambda days: compute.flow_by_temperament(days, lo, hi))


async def sell_source(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict[str, Any]:
    """Where the selling came from: standing orders that fired by themselves (stop-loss, take-profit,
    rebalancing) against sales people chose that day. Dollars (USD) and orders by source, by day and by
    temperament; the share of selling done by stop-losses (%); and the buying split the same way (own
    decisions, scheduled DCA, rebalancing). Use it whenever selling is the story.

    Args:
        start: first day, YYYY-MM-DD (default: the run's window start).
        end: last day, YYYY-MM-DD (default: the run's window end).
    """
    try:
        lo, hi = _window(ctx, start, end)
    except ValueError as exc:
        return failure(RECORD, str(exc))
    return await _computed(ctx, "selling by source", "sell_source", lambda days: compute.sell_source(days, lo, hi))


async def week_totals(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict[str, Any]:
    """The window in totals: dollars bought, sold and net (USD), days net in and out, the crowd's equity
    and the BTC close it saw from the close before the window to its last close (change in %, also
    without deposits), the verdicts, the stop-loss share of selling (%), and the cash share of the crowd's
    money each day (0 to 1). The opening numbers of a weekly issue.

    Args:
        start: first day, YYYY-MM-DD (default: the run's window start).
        end: last day, YYYY-MM-DD (default: the run's window end).
    """
    try:
        lo, hi = _window(ctx, start, end)
    except ValueError as exc:
        return failure(RECORD, str(exc))
    return await _computed(ctx, "the window in totals", "week_totals", lambda days: compute.week_totals(days, lo, hi))


async def similar_days(ctx: Ctx, focus: str | None = None, max_change_7d_pct: float | None = None,
                       min_change_7d_pct: float | None = None, max_rsi: float | None = None,
                       min_rsi: float | None = None, min_read_bearish: int | None = None,
                       verdict: str | None = None) -> dict[str, Any]:
    """Days in the record like the focus day, and what followed each: the price the next day, 3 and 7 days
    later (%), the crowd's net flow over the next 7 days (USD) and how often it net sold. With no condition,
    the 6 days nearest the focus day by 7-day move, RSI, share reading bearish and net flow. Always report n:
    the record is short.

    Args:
        focus: the day to match, YYYY-MM-DD (default: the run's window end).
        max_change_7d_pct: only days whose 7-day move was at or below this (%), e.g. -8.
        min_change_7d_pct: only days whose 7-day move was at or above this (%).
        max_rsi: only days with RSI at or below this.
        min_rsi: only days with RSI at or above this.
        min_read_bearish: only days when at least this many people read the day bearish.
        verdict: only days with this verdict: bullish, bearish or neutral.
    """
    try:
        target = _day(focus) if focus else str(ctx.deps.window_end)
    except ValueError as exc:
        return failure(RECORD, str(exc))

    def work(days: list[dict[str, Any]]) -> dict[str, Any]:
        last = days[-1]["run"]["simulation_date"]
        return compute.similar_days(days, focus=min(target, last), max_change_7d_pct=max_change_7d_pct,
                                    min_change_7d_pct=min_change_7d_pct, max_rsi=max_rsi, min_rsi=min_rsi,
                                    min_read_bearish=min_read_bearish, verdict=verdict)

    return await _computed(ctx, "days like the focus day and what followed", "similar_days", work)


async def crowd_traces(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict[str, Any]:
    """The ledger's patterns summed over the window: how many chased a green candle, sold a red one, copied
    a leader, were stopped out or made a round trip, and which temperaments did each. For a single day,
    also who copied whom (by temperament).

    Args:
        start: first day, YYYY-MM-DD (default: the run's window start).
        end: last day, YYYY-MM-DD (default: the run's window end).
    """
    try:
        lo, hi = _window(ctx, start, end)
    except ValueError as exc:
        return failure(RECORD, str(exc))
    if lo == hi:
        source = f"KZAI story {lo}, counted by Kirke"
        try:
            story = await kzai_day_route("story", str(lo))
        except Exception as exc:  # noqa: BLE001
            return failure(source, f"{type(exc).__name__}: {exc}")
        return await file_computed(ctx, Datum(source, story.url, compute.traces_of_day(story.data), kind="crowd.traces"))
    return await _computed(ctx, "ledger patterns over the window", "traces", lambda days: compute.patterns_over(days, lo, hi))


async def crowd_themes(ctx: Ctx, words: str, start: str | None = None, end: str | None = None) -> dict[str, Any]:
    """How many people named a theme in their journal, their read of the day or the evidence they quoted,
    per day, and what they did that day (bought, sold, held), by temperament. Use it to test whether a news
    theme moved the crowd: the people who named it against the crowd's total. Counts only; the words stay
    private.

    Args:
        words: the theme as comma-separated words or phrases, any of which counts, e.g. "etf, outflow".
        start: first day, YYYY-MM-DD (default: the run's window start).
        end: last day, YYYY-MM-DD (default: the run's window end).
    """
    terms = [w.strip() for w in str(words).split(",") if w.strip()]
    if not terms:
        return failure(RECORD, "give at least one word")
    try:
        lo, hi = _window(ctx, start, end)
    except ValueError as exc:
        return failure(RECORD, str(exc))
    return await _computed(ctx, "people who named a theme, and what they did", "themes",
                           lambda days: compute.themes_named(days, lo, hi, terms))


async def crowd_mood(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict[str, Any]:
    """Per day: how many people felt confident, neutral, anxious, regretful or burned, how many held coins,
    and the average unrealized result of those holding coins (%).

    Args:
        start: first day, YYYY-MM-DD (default: the run's window start).
        end: last day, YYYY-MM-DD (default: the run's window end).
    """
    try:
        lo, hi = _window(ctx, start, end)
    except ValueError as exc:
        return failure(RECORD, str(exc))
    return await _computed(ctx, "moods by day", "mood",
                           lambda days: {"start": str(lo), "end": str(hi), "days": compute.mood_by_day(days, lo, hi)})


toolset = FunctionToolset([
    crowd_latest, crowd_record, crowd_calendar, crowd_day, crowd_story, crowd_newspaper, crowd_messages, crowd_voices,
    crowd_people, crowd_beliefs, crowd_scorecard, crowd_anchors,
    said_vs_did, net_flow, flow_by_temperament, sell_source, week_totals, similar_days, crowd_traces, crowd_themes,
    crowd_mood, altcoin_crowds,
])
