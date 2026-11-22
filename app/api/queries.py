"""Query and shaping layer behind the read-only API.

``app/api/main.py`` calls the ``load_*`` coroutines with a long-lived ``DataStore``.
Nothing here calls a model; every function is either pure shaping over stored
rows or one read through the store.

Two kinds of function live here:

* **Shaping** (pure): rows in, dicts / small view models out.
* **Use-cases** (``load_*``): one ``DataStore`` in, the shape an endpoint
  renders out. They are the API's service layer.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from app.anchors.models import Anchor
from app.config.settings import settings
from app.crowd.config import DEFAULT_POPULATION_ID
from app.crowd.models import CrowdRunAudit, CrowdRunRecord
from app.evaluation.crowd_record import (
    CrowdTrackRecord,
    evaluate_crowd,
    latest_run_per_day,
)
from app.evaluation.models import MIN_CREDIBLE_SAMPLE
from app.market.models import DailyNewspaper, DailyPrice
from app.people.models import Persona, PersonaBelief, PersonaDayRecord, PersonaToolCall
from app.society.messages import social_from_traits
from app.society.models import PersonaMessage
from app.society.network import current_follows
from app.society.patterns import close_move_pct, day_story

DEFAULT_POPULATION = DEFAULT_POPULATION_ID
DEFAULT_SYMBOL = settings.default_symbol
RECENT_MESSAGE_DAYS = 7                      # People's "recently said" window

# The analyst note's four reads, in the order `main.py crowd-day` prints them.
NARRATIVE_SECTIONS: tuple[tuple[str, str], ...] = (
    ("Market maker", "market_maker_read"),
    ("Game theory", "game_theory_read"),
    ("The crowd", "crowd_read"),
    ("What changed", "what_changed"),
)


# ── Shaping: pure functions over stored rows ─────────────────────────────────

def crowd_days(runs: list[CrowdRunRecord]) -> list[date]:
    """Distinct stored days, newest first — the date picker's options."""
    return sorted({r.simulation_date for r in runs}, reverse=True)


def newest_run(runs: list[CrowdRunRecord]) -> CrowdRunRecord | None:
    """The latest run of the newest day, or None when nothing is stored."""
    scored = latest_run_per_day(runs)
    return scored[-1] if scored else None


def pick_day_run(runs: list[CrowdRunRecord], day: date) -> tuple[CrowdRunRecord | None, int]:
    """The newest run stored for ``day`` and how many runs that day has (append-only)."""
    mine = [r for r in runs if r.simulation_date == day]
    if not mine:
        return None, 0
    return max(mine, key=lambda r: r.generated_at), len(mine)


@dataclass
class CrowdDay:
    """One stored day as ``/crowd/days/{date}`` shows it."""

    run: CrowdRunRecord
    persona_days: list[PersonaDayRecord]
    n_runs_stored: int                       # >1 means the day was run more than once
    market: dict = field(default_factory=dict)
    sentiment: dict = field(default_factory=dict)
    narrative: dict = field(default_factory=dict)
    sections_present: list[str] = field(default_factory=list)
    audit: CrowdRunAudit | None = None       # None when not computed
    messages: list[PersonaMessage] = field(default_factory=list)   # The day's words

    @property
    def has_note(self) -> bool:
        return bool(self.narrative) and not self.narrative.get("is_fallback")


def make_crowd_day(
    run: CrowdRunRecord,
    persona_days: list[PersonaDayRecord],
    n_runs_stored: int,
    audit: CrowdRunAudit | None = None,
    messages: list[PersonaMessage] | None = None,
) -> CrowdDay:
    payload = run.payload or {}
    return CrowdDay(
        run=run,
        persona_days=persona_days,
        n_runs_stored=n_runs_stored,
        market=payload.get("market") or {},
        sentiment=payload.get("sentiment") or {},
        narrative=payload.get("narrative") or {},
        sections_present=list(payload.get("newspaper_sections_present") or []),
        audit=audit,
        messages=[m for m in (messages or []) if m.run_id == run.run_id] or list(messages or []),
    )


def pick_run_audit(audits: list[CrowdRunAudit], run: CrowdRunRecord) -> CrowdRunAudit | None:
    """The newest audit computed for exactly this run (the same day can have several)."""
    mine = [a for a in audits if a.run_id == run.run_id]
    return max(mine, key=lambda a: a.computed_at) if mine else None


def rule_check_view(audit: CrowdRunAudit | None) -> dict | None:
    """The audit without its per-person items, for the API."""
    if audit is None:
        return None
    return {**audit.model_dump(mode="json", exclude={"items"}), "summary": audit.summary()}


def verdict_line(run: CrowdRunRecord) -> str:
    """One sentence for the API's ``/crowd/latest`` summary."""
    return (
        f"{run.symbol} {run.simulation_date}: crowd verdict {run.verdict.upper()} "
        f"(net flow {run.flow_ratio * 100:+.2f}% of equity, margin {run.verdict_margin * 100:.0f}%), "
        f"heads {run.heads_buy}/{run.heads_sell}/{run.heads_hold} buy/sell/hold"
        + (f" ({run.heads_asleep} asleep)" if run.heads_asleep else "")
        + f", trap side {run.trap_side.replace('_', ' ')}."
    )


def belief_line(run: CrowdRunRecord) -> str | None:
    """What the awake people thought, beside what their money did.
    None for a run before judgement (no belief block), never a guessed zero."""
    belief = (run.payload or {}).get("belief")
    if not belief:
        return None
    bal = run.belief_balance
    return (
        f"belief balance {bal:+.2f}" if bal is not None else "belief balance n/a"
    ) + (
        f" · bullish/bearish/unclear/no read {belief.get('heads_bullish', 0)}/{belief.get('heads_bearish', 0)}/"
        f"{belief.get('heads_unclear', 0)}/{belief.get('heads_no_read', 0)}"
    ) + (
        f" · pent-up buy ${run.pent_up_buy_usd:,.0f} sell ${run.pent_up_sell_usd:,.0f}"
        if run.pent_up_buy_usd is not None and run.pent_up_sell_usd is not None else ""
    )


def messages_view(messages: list[PersonaMessage]) -> list[dict]:
    """The day's words as flat dicts, in the order they were written."""
    return [
        {
            "date": m.simulation_date, "round": m.round, "from": m.sender, "kind": m.kind,
            "to": m.recipient, "text": m.text, "grounded": m.grounded,
        }
        for m in messages
    ]


def tool_calls_view(calls: list[PersonaToolCall]) -> list[dict]:
    """Who looked what up, in call order. The stored ``result`` text
    (search snippets, page extracts) is left out: it is third-party text, and the
    surfaces need the query and the count, not the copy."""
    return [
        {
            "code": c.persona_code, "tool": c.tool, "arguments": c.arguments, "ok": c.ok,
            "n_results": c.n_results, "n_dropped_after_close": c.n_dropped_after_close,
            "called_at": c.called_at, "cost_usd": c.cost_usd, "provider": c.provider,
        }
        for c in sorted(calls, key=lambda c: c.called_at)
    ]


def beliefs_view(beliefs: list[PersonaBelief]) -> list[dict]:
    return [
        {"code": b.persona_code, "date": b.simulation_date, "text": b.text, "from_fact": b.from_fact, "note": b.note}
        for b in beliefs
    ]


def anchors_view(anchors: list[Anchor]) -> list[dict]:
    """The chain, oldest first, without the proof bytes (the proof endpoint serves those)."""
    return [
        {
            "day": a.day, "public_hash": a.public_hash, "full_hash": a.full_hash, "prev_root": a.prev_root,
            "root": a.root, "manifest": a.manifest, "ots_status": a.ots_status,
            "bitcoin_height": a.bitcoin_height, "created_at": a.created_at, "note": a.note,
        }
        for a in anchors
    ]


def persona_rows(days: list[PersonaDayRecord], audit: CrowdRunAudit | None = None) -> list[dict]:
    """The people table, sorted archetype then code, as flat dicts.

    With an audit each row also says what the fixed rule table
    answered for that person and whether the model said the same; without one both
    keys are None, never guessed.

    The judgement keys (read, conviction, evidence, grounding,
    tool-call count, standing orders) are None or empty for a checklist, reflex or
    asleep row: nobody judged, so there is nothing to show.
    """
    checked = {i.persona_code: i for i in (audit.items if audit else [])}
    rows = []
    for d in sorted(days, key=lambda x: (x.archetype, x.persona_code)):
        after = d.state_after
        check = checked.get(d.persona_code)
        rows.append(
            {
                "code": d.persona_code,
                "archetype": d.archetype,
                "model": d.model,
                "action": d.order.side.value,
                "trigger": d.decision.trigger,
                "order_source": d.decision.order_source,
                "deposit_usd": round(d.deposit_usd, 2),
                "round": d.round,                             # "A" | "B" | None
                "asleep": d.decision.asleep,
                "order_usd": round(d.order.usd, 2),
                "requested_pct": d.decision.size_pct,
                "executed_pct": d.order.executed_pct,
                "capped": d.order.capped,
                "confidence": d.decision.confidence,
                "equity_usd": round(after.equity_usd, 2),
                "pnl_pct": None if after.unrealized_pnl_pct is None else round(after.unrealized_pnl_pct, 2),
                "realized_pnl_usd": round(after.realized_pnl_usd, 2),
                "drawdown_pct": round(after.drawdown_pct, 2),
                "mood": after.mood,
                "fallback": d.decision.is_fallback,
                "fallback_reason": d.decision.fallback_reason,
                "journal": d.decision.journal,
                "cost_usd": d.cost_usd,
                "latency_s": d.latency_s,
                "rule_trigger": (
                    None if check is None
                    else check.rule_trigger + (f" / {check.alt_trigger}" if check.alt_trigger else "")
                ),
                "rule_match": None if check is None else check.match,
                "prompt_version": d.decision.prompt_version,  # "018" checklist · "019" judgement
                "read": d.decision.read,                      # bullish | bearish | unclear | None (from outlook_tomorrow)
                "read_note": d.decision.read_note,            # why they expect it
                "outlook_tomorrow": d.decision.outlook_tomorrow,   # up | down | flat | unsure | None
                "outlook_week": d.decision.outlook_week,
                "outlook_change": d.decision.outlook_change or None,
                "plan": d.decision.plan or None,
                "conviction": d.decision.conviction,          # light | normal | heavy | None
                "evidence": [e.model_dump(mode="json") for e in d.decision.evidence],
                "grounding_ok": d.decision.grounding_ok,
                "n_tool_calls": d.n_tool_calls,
                "standing_orders": [s.model_dump(mode="json") for s in d.decision.standing_orders],
            }
        )
    return rows


def payoff_rows(run: CrowdRunRecord) -> list[dict]:
    """The computed payoff matrix, one row per price shock."""
    return [
        {
            "shock_pct": f.shock_pct,
            "forced_sell_usd": round(f.forced_sell_usd, 2),
            "n_forced_sellers": f.n_forced_sellers,
            "forced_buy_usd": round(f.forced_buy_usd, 2),
            "n_forced_buyers": f.n_forced_buyers,
        }
        for f in sorted(run.forced_flows, key=lambda f: f.shock_pct)
    ]


def is_credible(report: CrowdTrackRecord) -> bool:
    """Same floor as the legacy track record: below it the sample is plumbing, not proof."""
    return report.n_days_scored >= MIN_CREDIBLE_SAMPLE


@dataclass
class EquitySeries:
    """Aligned per-day series for the Record charts (latest run per day)."""

    dates: list[date]
    crowd_equity: list[float]
    buy_and_hold_equity: list[float]     # crowd start equity riding the close
    mm_equity: list[float]
    mm_fee_income: list[float]
    closes: list[float | None]

    def as_dict(self) -> dict[str, list[Any]]:
        return {
            "dates": [d.isoformat() for d in self.dates],
            "crowd_equity": self.crowd_equity,
            "buy_and_hold_equity": self.buy_and_hold_equity,
            "mm_equity": self.mm_equity,
            "mm_fee_income": self.mm_fee_income,
            "closes": self.closes,
        }


def equity_series(
    runs: list[CrowdRunRecord],
    persona_days: list[PersonaDayRecord],
    prices: list[DailyPrice],
) -> EquitySeries:
    """Crowd equity, a buy-and-hold twin, and the market-maker book, day by day.

    Buy-and-hold starts from the crowd's *starting* equity (the sum of every
    persona's ``state_before`` on the first scored day) and follows the stored
    close, so the two lines share one axis and one starting point. Days without
    a stored close fall back to the run's own close.
    """
    scored = latest_run_per_day(runs)
    if not scored:
        return EquitySeries([], [], [], [], [], [])
    first = scored[0]
    kept = first.run_id
    start_equity = sum(d.state_before.equity_usd for d in persona_days if d.run_id == kept)
    close_by_date = {p.date: p.close for p in prices}
    first_close = close_by_date.get(first.simulation_date, first.close)

    dates, crowd, bah, mm, fees, closes = [], [], [], [], [], []
    for r in scored:
        close = close_by_date.get(r.simulation_date, r.close)
        dates.append(r.simulation_date)
        crowd.append(r.crowd_equity_usd)
        bah.append(start_equity * close / first_close if first_close else start_equity)
        mm.append(r.market_maker.equity_usd)
        fees.append(r.market_maker.fee_income_usd)
        closes.append(close)
    return EquitySeries(dates, crowd, bah, mm, fees, closes)


def people_rows(
    personas: list[Persona],
    latest: dict[str, PersonaDayRecord],
    beliefs: dict[str, list[PersonaBelief]] | None = None,
    messages: list[PersonaMessage] | None = None,
    follows: dict[str, list[str]] | None = None,
) -> list[dict]:
    """The roster joined to each person's newest wallet, mood and journal line, and
    their current beliefs, their recent words and who they know."""
    said: dict[str, list[dict]] = {}
    for m in messages or []:
        said.setdefault(m.sender, []).append(
            {"date": m.simulation_date, "round": m.round, "kind": m.kind, "to": m.recipient, "text": m.text}
        )
    rows = []
    for p in sorted(personas, key=lambda x: (x.archetype, x.persona_code)):
        state = latest.get(p.persona_code)
        after = state.state_after if state else None
        social = p.traits.get("social") or {}
        mine = (beliefs or {}).get(p.persona_code) or []
        rows.append(
            {
                "code": p.persona_code,
                "archetype": p.archetype,
                "subtype": p.subtype,
                "round": p.traits.get("round"),            # "A" early mover | "B" | None
                "follows": list((follows or {}).get(p.persona_code, social.get("follows") or [])),
                "friends": dict(social.get("friends") or {}),
                "groups": list(social.get("groups") or []),
                "tools": p.traits.get("tools"),
                "reflexes": p.traits.get("reflexes"),
                "beliefs": [{"text": b.text, "from_fact": b.from_fact, "date": b.simulation_date} for b in mine],
                "beliefs_as_of": mine[0].simulation_date if mine else None,
                "recent_messages": said.get(p.persona_code, [])[-6:],
                "model": p.model,
                "reasoning_effort": p.reasoning_effort,
                "backstory": p.traits.get("backstory", ""),
                "loss_tolerance_pct": p.traits.get("loss_tolerance_pct"),
                "patience_days": p.traits.get("patience_days"),
                "leverage": p.traits.get("leverage"),
                "reads": dict(p.reads),
                "sees_whale_alert": p.sees_whale_alert,
                "sees_retail_chatter": p.sees_retail_chatter,
                "initial_cash_usd": p.initial_cash_usd,
                "initial_asset_fraction": p.initial_asset_fraction,
                "as_of": state.simulation_date if state else None,
                "cash_usd": None if after is None else round(after.cash_usd, 2),
                "units": None if after is None else round(after.units, 6),
                "equity_usd": None if after is None else round(after.equity_usd, 2),
                "pnl_pct": None if after is None or after.unrealized_pnl_pct is None
                else round(after.unrealized_pnl_pct, 2),
                "realized_pnl_usd": None if after is None else round(after.realized_pnl_usd, 2),
                "mood": None if after is None else after.mood,
                "last_actions": [] if after is None else list(after.last_actions),
                "last_journal": (after.journal[-1] if after and after.journal else ""),
                "days_in_position": None if after is None else after.days_in_position,
                "deposits_total_usd": None if after is None else round(after.deposits_total_usd, 2),
            }
        )
    return rows


def reads_summary(reads: dict[str, str]) -> str:
    """'macro (full), social (headlines)' — the reading map as one line."""
    if not reads:
        return "nothing"
    return ", ".join(f"{section} ({depth})" for section, depth in sorted(reads.items()))


def newspaper_view(paper: DailyNewspaper) -> dict[str, Any]:
    """The paper without its raw payload: digest sections, counts, warnings."""
    return {
        "date": paper.date,
        "generated_at": paper.generated_at,
        "digest": dict(paper.digest),
        "sections_present": sorted(k for k, v in paper.digest.items() if v),
        "sources_ok": paper.sources_ok,
        "sources_total": paper.sources_total,
        "warnings": list(paper.warnings),
    }


# ── Use-cases: one DataStore in, one endpoint's shape out ────────────────────

async def resolve_population(store, symbol: str, preferred: str | None = None) -> str:
    """The population an endpoint shows when none was asked for.

    The default population is the one the daily pipeline writes (``crowd-v3``); until
    its first stored day the newest population that *has* runs is shown instead, so
    the switch from ``crowd-v1`` never leaves the surfaces empty. A store without
    ``list_populations`` (older fakes) resolves to the preferred id.
    """
    preferred = preferred or DEFAULT_POPULATION
    if await store.fetch_all_crowd_runs(preferred, symbol):
        return preferred
    lister = getattr(store, "list_populations", None)
    if lister is None:
        return preferred
    try:
        candidates = await lister(symbol)
    except Exception:  # noqa: BLE001 - a listing failure must not hide the preferred population
        return preferred
    for population_id in sorted(candidates, reverse=True):
        if population_id != preferred and await store.fetch_all_crowd_runs(population_id, symbol):
            return population_id
    return preferred


async def load_latest(store, population_id: str, symbol: str) -> tuple[CrowdRunRecord | None, int]:
    """Newest run (latest of the newest day) and the number of distinct stored days."""
    runs = await store.fetch_all_crowd_runs(population_id, symbol)
    return newest_run(runs), len(crowd_days(runs))


async def _optional(coro_factory, default):
    """A read a database may not support yet (an older schema, an older fake): the
    default, never an error, so an endpoint still shows the day."""
    try:
        return await coro_factory()
    except (AttributeError, TypeError):
        return default
    except Exception:  # noqa: BLE001 - the table may not exist on this database
        return default


async def load_crowd_day(store, population_id: str, symbol: str, day: date) -> CrowdDay | None:
    """Mirror of ``main.py crowd-day``: the newest run stored for ``day`` and its rows."""
    runs = await store.fetch_crowd_runs(population_id, symbol, day, day)
    run, n_runs = pick_day_run(runs, day)
    if run is None:
        return None
    try:
        audit = pick_run_audit(await store.fetch_crowd_run_audits(population_id, symbol, day, day), run)
    except Exception:  # noqa: BLE001 - a database without the audit table still shows the day
        audit = None
    messages = await _optional(lambda: store.fetch_persona_messages(population_id, symbol, day, day), [])
    return make_crowd_day(run, await store.fetch_persona_days(run.run_id), n_runs, audit, messages)


async def load_day_story(store, population_id: str, symbol: str, day: date) -> dict | None:
    """The day's patterns, recomputed from the stored rows of the day and the day before.
    None when no run is stored for the day."""
    runs = await store.fetch_crowd_runs(population_id, symbol, day - timedelta(days=1), day)
    run, _ = pick_day_run(runs, day)
    if run is None:
        return None
    before, _ = pick_day_run(runs, day - timedelta(days=1))
    today = await store.fetch_persona_days(run.run_id)
    yesterday = await store.fetch_persona_days(before.run_id) if before else []
    personas = await _optional(lambda: store.fetch_personas(population_id), [])
    seed = {p.persona_code: list(getattr(social_from_traits(p.traits), "follows", None) or []) for p in personas}
    relations = await _optional(lambda: store.fetch_persona_relations(population_id, symbol, day - timedelta(days=1)), [])
    follows = current_follows(seed, relations, before=day)
    move = close_move_pct(run.close, before.close) if before else (run.payload.get("market") or {}).get("price_change_24h_pct")
    return day_story(today, move, yesterday, follows).model_dump(mode="json")


async def load_messages(store, population_id: str, symbol: str, day: date) -> list[dict]:
    """The words of one day (posts, DMs, group messages), oldest first."""
    return messages_view(await _optional(lambda: store.fetch_persona_messages(population_id, symbol, day, day), []))


async def load_tool_calls(store, population_id: str, symbol: str, day: date) -> list[dict] | None:
    """The tool calls behind the day's newest run (the one
    ``/crowd/days`` shows), oldest first. None when no run is stored for the day."""
    run, _ = pick_day_run(await store.fetch_crowd_runs(population_id, symbol, day, day), day)
    if run is None:
        return None
    calls = await _optional(lambda: store.fetch_persona_tool_calls(population_id, symbol, day), [])
    return tool_calls_view([c for c in calls if c.run_id == run.run_id])


async def load_beliefs(store, population_id: str, symbol: str, start: date | None = None, end: date | None = None) -> list[dict]:
    """Beliefs in a date range, or every person's current set when no range."""
    if start is None or end is None:
        latest = await _optional(lambda: store.fetch_latest_persona_beliefs(population_id, symbol), {})
        rows = [b for code in sorted(latest) for b in latest[code]]
    else:
        rows = await _optional(lambda: store.fetch_persona_beliefs(population_id, symbol, start, end), [])
    return beliefs_view(rows)


async def load_record(store, population_id: str, symbol: str) -> tuple[CrowdTrackRecord, EquitySeries] | None:
    """The scored record plus the equity series behind ``/crowd/record``'s charts."""
    runs = await store.fetch_all_crowd_runs(population_id, symbol)
    if not runs:
        return None
    days = await store.fetch_population_days(population_id, symbol)
    prices = await store.fetch_all_prices(symbol)
    personas = await _optional(lambda: store.fetch_personas(population_id), [])
    return evaluate_crowd(runs, days, prices, personas=personas), equity_series(runs, days, prices)


async def load_scorecard(store, population_id: str, symbol: str, record=None):
    """One population's scorecard (``/crowd/scorecard``): directional calls by sign,
    the neutral days, and the money from the scored record when it is given."""
    from app.evaluation.scorecard import score_crowd

    runs = await store.fetch_all_crowd_runs(population_id, symbol)
    if not runs:
        return None
    prices = await store.fetch_all_prices(symbol)
    return score_crowd(runs, prices, record)


async def load_people(store, population_id: str, symbol: str) -> list[dict]:
    personas = await store.fetch_personas(population_id)
    if not personas:
        return []
    latest = await store.fetch_latest_persona_states(population_id, symbol, date.max)
    beliefs = await _optional(lambda: store.fetch_latest_persona_beliefs(population_id, symbol), {})
    as_of = max((d.simulation_date for d in latest.values()), default=None)
    messages = [] if as_of is None else await _optional(
        lambda: store.fetch_persona_messages(population_id, symbol, as_of - timedelta(days=RECENT_MESSAGE_DAYS), as_of), []
    )
    relations = await _optional(lambda: store.fetch_persona_relations(population_id, symbol, date.max), [])
    seed = {p.persona_code: list(getattr(social_from_traits(p.traits), "follows", None) or []) for p in personas}
    return people_rows(personas, latest, beliefs, messages, current_follows(seed, relations))


async def load_anchors(store, population_id: str, symbol: str) -> list[dict]:
    """The anchor chain of one crowd, oldest first."""
    return anchors_view(await store.fetch_anchors(population_id, symbol))


async def load_anchor_proof(store, population_id: str, symbol: str, day: date) -> bytes | None:
    """The ``.ots`` file of the row anchored on ``day``. None when there is no row or no proof yet."""
    return next((a.ots_proof for a in await store.fetch_anchors(population_id, symbol) if a.day == day), None)


async def load_newspaper(store, symbol: str, day: date) -> dict[str, Any] | None:
    from app.market.newspaper.sections import headlines_view

    papers = await store.fetch_newspapers(symbol, day, day)
    if not papers:
        return None
    view = newspaper_view(papers[-1])
    # Headlines are presentation only: a failed read shows the paper without them.
    try:
        rows = await store.fetch_newspaper_headlines(symbol, day)
    except Exception:  # noqa: BLE001 - an older store, schema or a database error
        rows = []
    view["headlines"] = headlines_view(rows, symbol)
    return view
