"""Steps 5 to 7 of the pipeline, in plain code: collect, compute, chart.

``collect`` takes the agent's typed plan and fetches everything it names at the same time:
KZAI (latest, record, days, stories, newspapers, messages), prices, macro, Fear and Greed,
headlines, searches and pages. Then it does the arithmetic over the local KZAI days and
draws the charts. Every datum, every computed table and every chart becomes an evidence row.
A source that fails is recorded as a gap; the rest of the report goes on.
"""
from __future__ import annotations

import asyncio
from datetime import date
from typing import Any, Awaitable

from desk.charts import catalogue
from desk.crowd import compute
from desk.evidence.log import Datum, Filed
from desk.infra.tracing import trace, traceable
from desk.kzai.client import kzai_get, kzai_url
from desk.kzai.views import view_of
from desk.market import macro, onchain, prices, sentiment
from desk.pipeline.state import ReportRun
from desk.report.draft import ReportPlan
from desk.research import web
from desk.shared.logger import get_logger

logger = get_logger("collect")


async def kzai_datum(endpoint: str, day: date | None = None) -> Datum:
    """One KZAI endpoint as an agent may read it (temperaments only)."""
    url, raw = await kzai_get(endpoint, day)  # type: ignore[arg-type]
    label = f"KZAI {endpoint} {day}" if day else f"KZAI {endpoint}"
    return Datum(label, url, view_of(endpoint, raw))


def check_plan(run: ReportRun, plan: ReportPlan) -> list[str]:
    """What is wrong with a plan, in words the agent can act on. Empty when it is fine."""
    stored = set(run.stored_days)
    first, last = min(stored), max(stored)
    problems = []
    if plan.focus_day not in stored:
        problems.append(f"focus_day {plan.focus_day} is not a stored KZAI day (the record runs {first} to {last})")
    if plan.window_start > plan.window_end:
        problems.append("window_start is after window_end")
    if not any(plan.window_start <= d <= plan.window_end for d in stored):
        problems.append(f"the window {plan.window_start}..{plan.window_end} holds no stored KZAI day")
    for name in ("detail_days", "story_days", "newspaper_days", "message_days"):
        missing = [str(d) for d in getattr(plan, name) if d not in stored]
        if missing:
            problems.append(f"{name} has days that are not stored: {', '.join(missing)}")
    bounds = plan.similar_days.model_dump(exclude={"horizon_days"}, exclude_none=True)
    if not bounds:
        problems.append("similar_days needs at least one bound that describes the focus day")
    if "price_verdicts" in plan.charts:
        problems.append("price_verdicts is always drawn for page 1; list only page-2 charts")
    if len(set(plan.charts)) < 2:
        problems.append("charts must name two different page-2 charts: said_vs_did, net_flow or flow_by_temperament")
    return problems


def _cached_day(run: ReportRun, day: date) -> Datum:
    return Datum(f"KZAI day {day}", kzai_url("day", day), view_of("day", run.day(day)))


async def _search(run: ReportRun, query: str, news: bool) -> Datum:
    datum, cost = await web.web_search(query, news=news)
    run.cost.add_data("treg", cost)
    return datum


async def _page(run: ReportRun, url: str) -> Datum:
    datum, cost = await web.scrape_page(url)
    run.cost.add_data("treg", cost)
    return datum


async def _traced(name: str, fetch: Awaitable[Datum]) -> Datum:
    """One source as its own observation: what it was, where it came from, or why it failed."""
    async with trace(name, run_type="tool") as span:
        datum = await fetch
        span.set(outputs={"source": datum.source, "url": datum.url})
        return datum


def draw(run: ReportRun, kind: str, start: date, end: date, side: str | None = None):
    return catalogue.render(kind, run.days, start=start, end=end, lang=run.lang, side=side)


async def file_chart(run: ReportRun, kind: str, start: date, end: date, side: str | None = None) -> Filed:
    """Draw one catalogue chart and file the rows it drew as its evidence."""
    image, data = await asyncio.to_thread(draw, run, kind, start, end, side)
    filed = await run.file(f"chart:{kind}", Datum(f"KZAI record, charted by Kirke: {kind}", kzai_url("record"), data))
    run.charts[kind] = (image, filed)
    return filed


def _compute(run: ReportRun, plan: ReportPlan) -> dict[str, Any]:
    start, end = plan.window_start, plan.window_end
    return {
        "said_vs_did": {"start": str(start), "end": str(end), "days": compute.said_vs_did(run.days, start, end)},
        "net_flow": compute.net_flow_by_day(run.days, start, end),
        "flow_by_temperament": compute.flow_by_temperament(run.days, start, end),
        "similar_days": compute.similar_days(run.days, focus=plan.focus_day, **plan.similar_days.model_dump()),
    }


@traceable(run_type="chain", name="collect", process_inputs=lambda i: {"plan": i["plan"].model_dump(mode="json")},
           process_outputs=lambda out: {name: f.key for name, f in out.items()})
async def collect(run: ReportRun, plan: ReportPlan) -> dict[str, Filed]:
    """Run the plan. Returns what was filed in this call, by name; failures land in ``run.gaps``."""
    run.plan = plan
    focus = plan.focus_day
    granted = await run.take_searches(len(plan.searches))
    for skipped in plan.searches[granted:]:
        run.gaps[f"search:{skipped.query}"] = "the search budget of this run is used up"

    # 5 collect: everything independent leaves at once.
    sources: dict[str, Awaitable[Datum]] = {
        "kzai_latest": kzai_datum("latest"),
        "kzai_record": kzai_datum("record"),
        "price": prices.get_price("BTC"),
        "indicators": prices.calc_indicators("BTC", "1d"),
        "fear_greed": sentiment.get_fear_greed(30),
        "macro": macro.get_yahoo_quote([*macro.MACRO_SYMBOLS, *[s for s in plan.yahoo_symbols if s not in macro.MACRO_SYMBOLS]]),
        "stablecoins": onchain.get_stablecoin_flows(),
        "headlines": sentiment.get_news("bitcoin", 10),
    }
    for day in dict.fromkeys([focus, *plan.story_days]):
        sources[f"kzai_story:{day}"] = kzai_datum("story", day)
    for day in dict.fromkeys(plan.newspaper_days):
        sources[f"kzai_newspaper:{day}"] = kzai_datum("newspaper", day)
    for day in dict.fromkeys(plan.message_days):
        sources[f"kzai_messages:{day}"] = kzai_datum("messages", day)
    for series in dict.fromkeys(plan.fred_series):
        sources[f"fred:{series}"] = macro.get_fred_series(series)
    for i, search in enumerate(plan.searches[:granted], 1):
        sources[f"search:{i}"] = _search(run, search.query, search.news)
    for i, url in enumerate(dict.fromkeys(plan.scrape_urls), 1):
        sources[f"page:{i}"] = _page(run, url)

    results = await asyncio.gather(*[_traced(name, fetch) for name, fetch in sources.items()], return_exceptions=True)
    data: dict[str, Datum] = {}
    for name, result in zip(sources, results):
        if isinstance(result, BaseException):
            run.gaps[name] = f"{type(result).__name__}: {result}"
            logger.warning("collect: %s failed: %s", name, run.gaps[name])
        else:
            data[name] = result
    for day in dict.fromkeys([focus, *plan.detail_days]):
        data[f"kzai_day:{day}"] = _cached_day(run, day)

    # 6 compute: arithmetic over the local KZAI days.
    record_url = kzai_url("record")
    start, end = plan.window_start, plan.window_end
    async with trace("compute", inputs={"window": f"{start}..{end}", "focus_day": str(focus)}) as span:
        computed = _compute(run, plan)
        span.set(outputs={"tables": list(computed), "similar_days_n": computed["similar_days"]["n"]})
    for name, value in computed.items():
        data[name] = Datum(f"KZAI record, computed by Kirke: {name.replace('_', ' ')}", record_url, value)
    story = data.get(f"kzai_story:{focus}")
    if story is not None:
        data["traces"] = Datum(f"KZAI story {focus}, counted by Kirke", story.url, compute.traces_of_day(story.data))

    filed = dict(zip(data, await asyncio.gather(*[run.file(name, datum) for name, datum in data.items()])))

    # 7 chart: the price chart always, then the page-2 charts the plan chose.
    for kind in dict.fromkeys(["price_verdicts", *plan.charts]):
        async with trace(f"chart:{kind}", run_type="tool") as span:
            filed[f"chart:{kind}"] = await file_chart(run, kind, start, end)
            span.set(outputs={"evidence": filed[f"chart:{kind}"].key})
    return filed
