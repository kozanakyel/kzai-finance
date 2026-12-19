"""Kirke Studio's tools: what Kirke can do in the owner's web chat, and what its sub-agents can do.

    ask_desks       the seven research desks (the chat's own tool), refused once the month's budget is spent
    ask_kzai        the KZAI sub-agent: one brief about the simulated crowd, its own context
    research        the research and development sub-agent: web, every Treg tool, files and plots
    remember, forget, memory_search    the owner's memory (app/studio/memory.py)
    draw_chart      a catalogue chart (app/tools/charts.py), with the address the board shows it from
    plot, stats, table                 cards on the owner's board, drawn by the browser
    write_file      a file for the owner (the research agent's), in R2 under the conversation
    draft_report    the chat's own: file a full piece as the owner's question
    studio_context  the per-turn instructions: date, budget, memory index, the summary of earlier turns

Every card tool returns ``{"ok": true, "card": <kind>, ...}``; the UI draws a card from it. A tool never
raises into the agent loop: a failure comes back as ``{"ok": false, ...}``.
"""
from __future__ import annotations

import re
from typing import Any

from pydantic_ai import RunContext
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.usage import UsageLimits

from app.agents.chat import tools as chat_tools
from app.agents.desks.types import DeskBrief
from app.agents.registry import build_agent, usage_limits
from app.charts.kinds import ChartKind
from app.config.settings import settings
from app.infra.llm.models import build_model
from app.infra.tracing import trace
from app.runtime.state import RunState
from app.studio import memory as memory_store
from app.studio.budget import model_for
from app.studio.types import ResearchAnswer, Series, Stat, SubAgentAnswer
from app.tools import charts as chart_tools
from app.tools.base import Ctx, failure

FILE_TYPES = {"csv": "text/csv; charset=utf-8", "md": "text/markdown; charset=utf-8", "json": "application/json",
              "txt": "text/plain; charset=utf-8"}
MAX_FILE_BYTES = 2_000_000
# A desk's tool calls in Studio. Five (the old chat's cap) cut the macro desk off before CPI, PCE and liquidity in
# the first live test; a Haiku desk costs about a cent, so Studio allows eight.
STUDIO_DESK_TOOL_CALLS = 8


def file_url(key: str) -> str:
    """Where the browser reads a stored file: through Studio, behind the login (app/studio/app.py)."""
    return f"/api/files/{key}"


def _mode(ctx: Ctx) -> str:
    return ctx.deps.studio.get("mode", "normal")


def _gate(ctx: Ctx, tool: str, *, refuse_in: tuple[str, ...] = ("stop",)) -> dict[str, Any] | None:
    """A failure when the month's mode or this turn's cap rules the tool out."""
    mode = _mode(ctx)
    if mode in refuse_in:
        return failure(tool, f"the month's budget mode is {mode}: {tool} is off. Answer with what you have and tell the owner.")
    try:
        ctx.deps.check_budget()
    except Exception as exc:  # noqa: BLE001 - the budget message goes back to the model
        return failure(tool, str(exc))
    return None


def _next_id(state: RunState, prefix: str) -> str:
    seq = state.studio.setdefault("_seq", {})
    seq[prefix] = seq.get(prefix, 0) + 1
    return f"{prefix}{state.studio.get('turn', 0)}.{seq[prefix]}"


# ---- desks and sub-agents ----------------------------------------------------------------------


async def ask_desks(ctx: Ctx, briefs: list[DeskBrief]) -> dict[str, Any]:
    """Ask one to three research desks at once (crowd, bitcoin_chain, ethereum, flows, derivatives, macro, news);
    each returns findings with evidence ids. A desk sees only its brief: give the objective, two to four questions
    and the window. At most two calls in a turn; a desk makes at most eight tool calls."""
    refused = _gate(ctx, "ask_desks")
    if refused:
        return refused
    return await chat_tools.ask_desks(ctx, briefs, tool_cap=STUDIO_DESK_TOOL_CALLS)


async def _sub_agent(ctx: Ctx, name: str, prompt: str, *, limits: UsageLimits, **run_kwargs: Any) -> Any:
    state = ctx.deps
    key = model_for(name, state.studio.get("mode", "normal"))  # type: ignore[arg-type]
    async with trace(f"studio:{name}", run_type="agent", inputs={"brief": prompt}) as span:
        result = await build_agent(name).run(prompt, deps=state, model=build_model(key), usage_limits=limits, **run_kwargs)
        usd = state.cost.add_run(name, key, result.usage, result.new_messages())
        span.add_metadata({"model": key, "estimated_cost_usd": usd})
    return result.output, key, usd


async def ask_kzai(ctx: Ctx, brief: str) -> dict[str, Any]:
    """Ask the KZAI sub-agent about KZAI's simulated crowd: who did what and why, said vs did, flows by temperament,
    sell sources, similar days, the scorecard. Bitcoin by default; name Ethereum or Starknet in the brief to read an
    altcoin crowd, or ask to compare the three. Write one complete brief: the question, the coin, the window (dates)
    and what you want back. It returns a short finding with evidence ids and up to two series for a chart."""
    refused = _gate(ctx, "ask_kzai")
    if refused:
        return refused
    window = f"(Today is {ctx.deps.today}. KZAI's stored days: {_days(ctx.deps)}.)"
    try:
        out, key, usd = await _sub_agent(ctx, "kzai", f"{brief}\n\n{window}", limits=usage_limits("kzai"))
    except UsageLimitExceeded as exc:
        return failure("ask_kzai", f"the KZAI agent ran past its limits: {exc}")
    except Exception as exc:  # noqa: BLE001
        return failure("ask_kzai", f"{type(exc).__name__}: {exc}")
    assert isinstance(out, SubAgentAnswer)
    plots = [_store_plot(ctx.deps, group[0].name, _kind(group), group, None) for group in same_axis(out.series)]
    return {"ok": True, "card": "kzai", "answer": out.answer, "evidence": out.evidence, "plots": plots,
            "model": key, "cost_usd": round(usd, 4)}


def _days(state: RunState) -> str:
    days = state.stored_days
    return f"{days[0]} to {days[-1]}" if days else "none"


async def research(ctx: Ctx, task: str) -> dict[str, Any]:
    """Give the research and development sub-agent one task that needs many sources or outside data: a literature
    review, papers compared, a dataset, a dossier, any API in Treg's catalogue, a CSV, Markdown note or plot for the
    owner. Say exactly what to find or make and what to return. It recalls earlier findings and saves new ones. It
    costs the most of your tools: for one fact or one page use web_search, web_answer or open_link yourself."""
    refused = _gate(ctx, "research", refuse_in=("deepseek", "stop"))
    if refused:
        return refused
    from app.studio.research import research_capabilities

    limits = UsageLimits(request_limit=14, tool_calls_limit=20, input_tokens_limit=400_000)
    before = ctx.deps.cost.total_usd
    from app.studio import sources as store
    from app.studio.web import meter

    outer = ctx.deps.studio.get("meter")
    ctx.deps.studio["meter"] = store.Meter()       # this task's own count
    try:
        out, key, usd = await _sub_agent(ctx, "research", task, limits=limits, capabilities=research_capabilities())
    except UsageLimitExceeded as exc:
        return failure("research", f"the research agent ran past its limits: {exc}")
    except Exception as exc:  # noqa: BLE001
        return failure("research", f"{type(exc).__name__}: {exc}")
    finally:
        task_meter = meter(ctx)
        ctx.deps.studio["meter"] = outer if outer is not None else store.Meter()
    assert isinstance(out, ResearchAnswer)
    # The finding goes into the research memory with the sources it read, so a later task recalls it.
    note_id = await store.note(task, out.answer, source_ids=sorted(set(task_meter.source_ids)))
    task_meter.notes_saved += 1
    files = [ctx.deps.studio.get("files", {}).get(f) for f in out.files]
    plots = [ctx.deps.studio.get("plots", {}).get(p) for p in out.plots]
    return {"ok": True, "card": "research", "answer": out.answer, "sources": [s.model_dump() for s in out.sources],
            "files": [f for f in files if f], "plots": [p for p in plots if p], "model": key, "note": note_id,
            "metrics": task_meter.as_dict(), "cost_usd": round(ctx.deps.cost.total_usd - before, 4)}


# ---- memory --------------------------------------------------------------------------------------


async def remember(ctx: Ctx, text: str, kind: memory_store.Kind = "fact", tags: list[str] | None = None,
                   evidence: str | None = None) -> dict[str, Any]:
    """Keep one short item in the owner's memory across chats.

    Args:
        text: one sentence, e.g. "Ugur wants answers under 150 words" or "Panic sellers sold before the 12 Dec drop (E31)".
        kind: profile (who the person is and how they work), preference (how they want things), decision
            (something settled), open (asked but not done yet), finding (a result you reached together, with its
            evidence), hypothesis (an open idea to test), fact.
        tags: up to five short topic words, e.g. ["kzai", "loss-aversion"].
        evidence: the evidence id or URL behind it, when there is one.
    Never keep secrets, keys, passwords or anything about a third person."""
    try:
        item = await memory_store.remember(text, kind, tags=tags, evidence=evidence, conversation_id=ctx.deps.conversation_id)
    except ValueError as exc:
        return failure("remember", str(exc))
    ctx.deps.studio.setdefault("memory_index", []).append(item)
    return {"ok": True, "card": "memory", "action": "kept", "item": item, "id": f"M{item['id']}"}


async def forget(ctx: Ctx, item_id: str) -> dict[str, Any]:
    """Forget a kept item by its id, e.g. 'M3'."""
    match = re.fullmatch(r"[Mm]?(\d+)", item_id.strip())
    if not match:
        return failure("forget", f"{item_id!r} is not an id like M3.")
    number = int(match.group(1))
    if not await memory_store.forget(number):
        return failure("forget", f"M{number} is not kept.")
    return {"ok": True, "card": "memory", "action": "forgot", "id": f"M{number}"}


async def memory_search(ctx: Ctx, query: str, kind: memory_store.Kind | None = None) -> dict[str, Any]:
    """Search everything kept in the owner's memory (full text: words, "a phrase", -word, or). Use it when the owner
    refers to something from an earlier chat that is not in the memory index."""
    found = await memory_store.search(query, kind=kind)
    return {"ok": True, "query": query, "items": [{**m, "id": f"M{m['id']}"} for m in found]}


# ---- cards ---------------------------------------------------------------------------------------


async def draw_chart(ctx: Ctx, kind: ChartKind, title: str, reading: str, start: str | None = None,
                     end: str | None = None, variant: str | None = None) -> dict[str, Any]:
    """Draw one chart from Kirke's catalogue from the data and show it on the owner's board.

    kind: a catalogue chart (the charts skill says what each shows and when to use it).
    title: the claim the chart shows, at most 80 characters.
    reading: one line telling the owner how to read it.
    start, end: YYYY-MM-DD; by default the kind's usual window ending today.
    variant: only for kinds that have one (see the charts skill)."""
    refused = _gate(ctx, "draw_chart")
    if refused:
        return refused
    out = await chart_tools.draw_chart(ctx, kind, title, reading, start, end, variant)
    if not out.get("ok"):
        return out
    ref = ctx.deps.charts[out["chart"]]
    return {**{k: v for k, v in out.items() if k != "note"}, "card": "chart", "title": title, "reading": reading,
            "svg": file_url(ref.svg_key), "png": file_url(ref.png_key)}


def same_axis(series: list[Series]) -> list[list[Series]]:
    """Series that share x values go on one chart; a series on another axis (days vs temperaments) gets its own."""
    groups: list[list[Series]] = []
    for s in series:
        xs = {str(p.x) for p in s.points}
        home = next((g for g in groups if xs & {str(p.x) for q in g for p in q.points}), None)
        if home is None:
            groups.append([s])
        else:
            home.append(s)
    return groups


def _kind(series: list[Series]) -> str:
    """A line over dates, bars over categories."""
    xs = [str(p.x) for s in series for p in s.points]
    return "line" if xs and all(len(x) >= 8 and x[:4].isdigit() for x in xs) else "bar"


def _store_plot(state: RunState, title: str, kind: str, series: list[Series], y_label: str | None,
                x_label: str | None = None) -> dict[str, Any]:
    pid = _next_id(state, "p")
    spec = {"id": pid, "card": "plot", "title": title[:100], "kind": kind, "y_label": y_label, "x_label": x_label,
            "series": [s.model_dump() for s in series[:4]]}
    state.studio.setdefault("plots", {})[pid] = spec
    return spec


async def plot(ctx: Ctx, title: str, series: list[Series], kind: str = "line", y_label: str | None = None,
               x_label: str | None = None) -> dict[str, Any]:
    """Show an interactive chart on the owner's board from numbers you already got from a tool.

    Args:
        title: the claim the chart shows, at most 80 characters.
        series: one to four series; each point is {x, y}; x is a date (YYYY-MM-DD) or a label. Give each series the
            evidence id or source of its numbers. Never plot a number no tool gave you.
        kind: "line" or "bar".
        y_label, x_label: short axis labels with the unit, e.g. "USD, millions".
    Returns the plot's id."""
    if not series or len(series) > 4:
        return failure("plot", "send one to four series")
    if kind not in ("line", "bar"):
        return failure("plot", "kind is line or bar")
    if any(not s.points for s in series):
        return failure("plot", "a series has no points")
    spec = _store_plot(ctx.deps, title, kind, series, y_label, x_label)
    return {"ok": True, **spec}


async def stats(ctx: Ctx, items: list[Stat], title: str | None = None) -> dict[str, Any]:
    """Show two to four key figures as large numbers on the owner's board, each with its evidence id."""
    if not 1 <= len(items) <= 4:
        return failure("stats", "send one to four figures")
    return {"ok": True, "card": "stats", "id": _next_id(ctx.deps, "s"), "title": title,
            "items": [i.model_dump() for i in items]}


async def table(ctx: Ctx, title: str, columns: list[str], rows: list[list[str]], source: str | None = None) -> dict[str, Any]:
    """Show a small table on the owner's board (he can sort it and download it as CSV).

    Args:
        title: what the table shows.
        columns: two to eight column names.
        rows: at most 12 rows, each a list of cells as text, in the order of the columns.
        source: the evidence ids or source of the numbers."""
    if not 2 <= len(columns) <= 8:
        return failure("table", "two to eight columns")
    if not rows or len(rows) > 12:
        return failure("table", "one to twelve rows")
    if any(len(r) != len(columns) for r in rows):
        return failure("table", "every row needs one cell per column")
    return {"ok": True, "card": "table", "id": _next_id(ctx.deps, "t"), "title": title, "columns": columns,
            "rows": rows, "source": source}


async def write_file(ctx: Ctx, name: str, content: str, note: str | None = None) -> dict[str, Any]:
    """Save a file for the owner; it appears on his board with a download link.

    Args:
        name: a short file name ending in .csv, .md, .json or .txt, e.g. "etf_flows_2026.csv".
        content: the whole file as text (CSV with a header row).
        note: one line on what is in it and where it came from."""
    match = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9_\-]{0,60})\.(csv|md|json|txt)", name.strip())
    if not match:
        return failure("write_file", "name it like 'etf_flows.csv' (letters, digits, - and _; .csv .md .json .txt)")
    data = content.encode("utf-8")
    if len(data) > MAX_FILE_BYTES:
        return failure("write_file", f"the file is {len(data)} bytes; keep it under {MAX_FILE_BYTES}")
    state = ctx.deps
    fid = _next_id(state, "f")
    key = f"{state.prefix}/studio/{state.conversation_id}/{fid}-{match.group(0)}"
    try:
        await state.store.put(key, data, FILE_TYPES[match.group(2)])
    except Exception as exc:  # noqa: BLE001
        return failure("write_file", f"{type(exc).__name__}: {exc}")
    ref = {"id": fid, "card": "file", "name": match.group(0), "url": file_url(key), "bytes": len(data), "note": note}
    state.studio.setdefault("files", {})[fid] = ref
    return {"ok": True, **ref}


def _member(ctx: Ctx) -> dict[str, Any]:
    return ctx.deps.studio.get("member") or {"role": "owner"}


def _guest(ctx: Ctx) -> bool:
    return _member(ctx).get("role") == "guest"


async def draft_report(ctx: Ctx, question: str) -> dict[str, Any]:
    """When the owner wants a full written piece (a report, an issue, a PDF), file the question as his own and
    return the command that has the agents answer it. Nothing is written or sent here. Not for guests."""
    if _guest(ctx):
        return failure("draft_report", "a guest's chat cannot file a written piece. Answer here in the chat instead.")
    return await chat_tools.draft_report(ctx, question)


# ---- per-turn instructions -------------------------------------------------------------------------


def _f(v: Any, nd: int = 0) -> str:
    try:
        return f"{float(v):,.{nd}f}"
    except (TypeError, ValueError):
        return "?"


def kzai_snapshot(days: list[dict[str, Any]] | None) -> str | None:
    """The latest stored KZAI day in four lines, read from what is already loaded (no call, no cost)."""
    if not days:
        return None
    day = days[-1]
    run = day.get("run") or {}
    inner = run.get("payload") or {}
    market = inner.get("market") or day.get("market") or {}
    belief = inner.get("belief") or {}
    senti = inner.get("sentiment") or day.get("sentiment") or {}
    date = market.get("date") or run.get("simulation_date") or "?"
    lines = [f"## KZAI's crowd, latest stored day ({date}; read it, do not quote it as today's market)",
             f"- Verdict {run.get('verdict', '?')}: bought ${_f(run.get('buy_usd'))}, sold ${_f(run.get('sell_usd'))}, "
             f"net ${_f(run.get('net_flow_usd'))} on ${_f(run.get('crowd_equity_usd'))} of equity; "
             f"heads buy/sell/hold {run.get('heads_buy', '?')}/{run.get('heads_sell', '?')}/{run.get('heads_hold', '?')}.",
             f"- Beliefs: {belief.get('heads_bearish', '?')} bearish, {belief.get('heads_bullish', '?')} bullish, "
             f"{belief.get('heads_unclear', '?')} unclear; pent-up selling ${_f(belief.get('pent_up_sell_usd'))}.",
             f"- What they read: newspaper sentiment overall {senti.get('overall', '?')} (Fed {senti.get('fed', '?')}); "
             f"BTC closed {_f(market.get('close'))}, {market.get('price_change_24h_pct', '?')}% on the day, "
             f"{market.get('price_change_7d_pct', '?')}% on the week, RSI {market.get('rsi', '?')}."]
    return "\n".join(lines)


def studio_context(ctx: RunContext[RunState]) -> str:
    """Date, budget, memory index and the summary of earlier turns. Kept coarse (the spend in whole dollars)
    so the instructions, and their cache, change rarely."""
    s = ctx.deps.studio
    budget = s.get("budget") or {}
    spent = (budget.get("spent") or {}).get("total", 0.0)
    guest = _guest(ctx)
    lines = [f"## This turn\nToday is {ctx.deps.today} (UTC). KZAI's stored days: {_days(ctx.deps)}."]
    if guest:
        who = _member(ctx).get("name") or "a guest"
        lines.append(f"## Who you are talking to\nA guest, {who}, invited by the owner to try Kirke Studio. Everything "
                     "in your instructions about the owner applies to this guest, except: do not call them Ugur, do not "
                     "mention the owner's own work, preferences or memory (you have none of it here), and do not offer "
                     "written reports or PDFs (draft_report is off). Their memory below is their own.")
        lines.append(f"Trial budget: ${spent:.2f} of ${budget.get('budget_usd', settings.studio_guest_budget_usd):.2f} used; "
                     f"mode {s.get('mode', 'normal')}; this turn may spend ${ctx.deps.cost_cap_usd:.2f}. Keep answers "
                     "focused; prefer one desk or one tool over many when that answers the question.")
    else:
        lines.append(f"Budget: about ${round(spent)} of ${budget.get('budget_usd', settings.studio_monthly_budget_usd):.0f} "
                     f"spent this month; mode {s.get('mode', 'normal')}; this turn may spend ${ctx.deps.cost_cap_usd:.2f}.")
    if s.get("mode") in ("deepseek", "stop"):
        lines.append("The research tool is off this month" + (" and so are the desks and the KZAI agent." if s.get("mode") == "stop" else "."))
    if s.get("market"):
        lines.append(s["market"])
    snapshot = kzai_snapshot(getattr(ctx.deps, "days", None))
    if snapshot:
        lines.append(snapshot)
    lines.append(memory_store.index_text(s.get("memory_index") or [], s.get("memory_total"), who="the guest" if guest else "the owner"))
    if s.get("summary"):
        lines.append(f"## Earlier in this chat (summary of turns 1 to {s.get('summary_upto')})\n{s['summary']}")
    return "\n\n".join(lines)
