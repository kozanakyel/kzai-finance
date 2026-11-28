"""draw_chart: the only way a chart is made. Drawn from this run's data, written straight to R2.

The spec's loader calls the same sources the desks called (made once per run), so a chart shows
exactly the numbers its desk read. The rows it drew become an evidence row of their own; the SVG and
PNG go to ``runs/{run_id}/charts/{id}.svg|png``; the page inlines the SVG. Nothing is drawn in
advance and nothing is kept on disk.
"""
from __future__ import annotations

import asyncio
import threading
from datetime import date, timedelta
from typing import Any

from app.charts.kinds import CHART_KINDS, ChartKind
from app.charts.registry import spec_of
from app.documents.types import ChartRef
from app.evidence.log import Datum
from app.infra.tracing import trace
from app.tools.base import Ctx, failure

_DRAWING = threading.Lock()      # matplotlib's pyplot is not thread-safe; writers may draw at once


def _draw(spec, data: Any, start: date, end: date, variant: str | None):
    with _DRAWING:
        return spec.draw(data, start, end, variant)


def _day(value: str | None, default: date) -> date:
    return date.fromisoformat(value) if value else default


async def draw_chart(ctx: Ctx, kind: ChartKind, title: str, reading: str, start: str | None = None,
                     end: str | None = None, variant: str | None = None) -> dict[str, Any]:
    """Draw one chart from the catalogue from this run's data and get its id to place in a section.

    kind: a catalogue chart (the charts skill says what each shows and when to use it).
    title: the claim the chart shows, at most 80 characters, e.g. "Stop-loss orders did most of the selling".
    reading: one line telling the reader how to read it, e.g. "Bars: dollars sold each day; terracotta = stop-loss orders".
    start, end: YYYY-MM-DD; by default the kind's usual window ending on the run's last day.
    variant: only for kinds that have one: said_vs_did bearish|bullish; crowd_vs_market price|etf;
             price_vs_cost_basis mvrv; exchange_flows balance; stablecoin_supply weekly_change|all_chains;
             etf_flows cumulative.
    Returns the chart id (c1, c2, ...), the evidence id of the rows it drew, and the data's summary."""
    state = ctx.deps
    spec = spec_of(kind)
    if spec is None:
        return failure("Kirke charts", f"{kind!r} is not in the catalogue: {', '.join(CHART_KINDS)}")
    if variant and variant not in spec.variants:
        return failure("Kirke charts", f"{kind} has no variant {variant!r}" + (f"; it has {', '.join(spec.variants)}" if spec.variants else ""))
    if len(title) > 80:
        return failure("Kirke charts", f"the title is {len(title)} characters; keep it to 80")
    try:
        end_day = _day(end, state.window_end)
        start_day = _day(start, end_day - timedelta(days=spec.default_days))
    except ValueError as exc:
        return failure("Kirke charts", f"dates must be YYYY-MM-DD: {exc}")
    if start_day >= end_day:
        return failure("Kirke charts", "start must be before end")
    async with trace(f"chart:{kind}", run_type="tool", inputs={"window": f"{start_day}..{end_day}", "variant": variant}) as span:
        try:
            datum = await spec.load(state, start_day, end_day, variant)
            image = await asyncio.to_thread(_draw, spec, datum.data, start_day, end_day, variant)
            row = await state.log.add(Datum(f"{datum.source}, charted by Kirke", datum.url, datum.data, kind=f"chart.{kind}"))
            cid = await state.next_chart_id()
            svg_key, png_key = f"{state.prefix}/charts/{cid}.svg", f"{state.prefix}/charts/{cid}.png"
            await asyncio.gather(state.store.put(svg_key, image.svg.encode("utf-8"), "image/svg+xml"),
                                 state.store.put(png_key, image.png, "image/png"))
        except Exception as exc:  # noqa: BLE001 - the writer goes on without this chart
            span.set(outputs={"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            return failure("Kirke charts", f"{kind} could not be drawn: {type(exc).__name__}: {exc}")
        state.charts[cid] = ChartRef(id=cid, kind=kind, title=title, reading=reading, evidence=row.key,
                                     svg_key=svg_key, png_key=png_key)
        state.chart_svgs[cid] = image.svg
        span.set(outputs={"chart": cid, "evidence": row.key})
    summary = datum.data.get("summary") if isinstance(datum.data, dict) else None
    return {"ok": True, "chart": cid, "kind": kind, "evidence": row.key, "window": f"{start_day}..{end_day}",
            "source": datum.source, "summary": summary,
            "note": f"Place '{cid}' in your section's charts list. The figures in your text still come from the fact pool "
                    "with their evidence ids; the chart shows them."}
