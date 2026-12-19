"""Kirke's free-form visuals on the owner's board, beyond plot's line and bar charts.

    vega_chart  any chart Vega-Lite can describe (scatter, heatmap, two axes, candlesticks, layered and faceted
                views, brushing and zoom), drawn interactively by the browser. Data goes inline in the spec; a spec
                that points at a URL is refused, so the chart shows only numbers Kirke got from its tools.
    html_card   a small HTML page Kirke writes (an explainer with sliders, a scenario calculator, a toy simulation),
                shown in a sandboxed frame: its scripts run, but it has no network, no cookies and no access to
                Studio. Its data is written into the page.
"""
from __future__ import annotations

import json
import re
from typing import Any

from app.studio.tools import _next_id
from app.tools.base import Ctx, failure

SPEC_MAX = 200_000         # characters of a Vega-Lite spec, data included
HTML_MAX = 300_000
TOP_KEYS = {"mark", "layer", "hconcat", "vconcat", "concat", "facet", "repeat", "spec"}


# A date field Vega-Lite reads as a date (any field the x or y axis treats as temporal) becomes a Date object, and a
# Date compared with text ('2026-10-04') is false for every row: the chart draws empty axes. Kirke's first chart of
# BTC, its 100-day average and the crowd's flow (19 Dec 2026) died this way.
DATE_TEXT = re.compile(r"datum(?:\.\w+|\[['\"][^'\"]+['\"]\])\s*[<>=!]=?=?\s*['\"]\d{4}-\d{2}-\d{2}"
                       r"|['\"]\d{4}-\d{2}-\d{2}[^'\"]*['\"]\s*[<>=!]=?=?\s*datum")


def _date_text_filters(value: Any) -> list[str]:
    """Filter expressions that compare a date field with a date written as text."""
    found: list[str] = []
    if isinstance(value, dict):
        for k, v in value.items():
            if k in ("filter", "calculate", "test") and isinstance(v, str) and DATE_TEXT.search(v):
                found.append(v)
            found.extend(_date_text_filters(v))
    elif isinstance(value, list):
        for v in value:
            found.extend(_date_text_filters(v))
    return found


def _urls(value: Any) -> list[str]:
    """Every ``url`` field in a spec (data, images): none is allowed."""
    found: list[str] = []
    if isinstance(value, dict):
        for k, v in value.items():
            if k == "url" and isinstance(v, str):
                found.append(v)
            found.extend(_urls(v))
    elif isinstance(value, list):
        for v in value:
            found.extend(_urls(v))
    return found


async def vega_chart(ctx: Ctx, title: str, spec: dict[str, Any], sources: list[str], reading: str = "") -> dict[str, Any]:
    """Show an interactive chart written as a Vega-Lite (v6) spec on the owner's board: use it when plot's line or
    bar is not enough (scatter, heatmap, two y axes, candlesticks, layers, small multiples, zoom and brushing).

    Args:
        title: the claim the chart shows, at most 80 characters.
        spec: the Vega-Lite spec with its data inline ("data": {"values": [...]}); no "url" anywhere. Leave out
            width and colours: the board sets the width and Kirke's palette.
        sources: the evidence ids or named sources of every number in the data. Never chart a number no tool gave you.
        reading: one line telling the owner how to read it.
    Returns the card's id."""
    if not isinstance(spec, dict) or not TOP_KEYS & spec.keys():
        return failure("vega_chart", "spec must be a Vega-Lite spec with a mark, layer, concat, facet or repeat")
    if _urls(spec):
        return failure("vega_chart", "put the data inline under data.values; urls are not allowed")
    if len(json.dumps(spec, default=str)) > SPEC_MAX:
        return failure("vega_chart", f"spec too large (over {SPEC_MAX:,} characters): aggregate or sample the data")
    if not sources:
        return failure("vega_chart", "name the evidence ids or sources of the numbers")
    bad = _date_text_filters(spec)
    if bad:
        return failure("vega_chart", f"{bad[0]!r} compares a date with text, which drops every row and leaves the chart "
                       "empty. Use time(datum.d) >= time('2026-10-04'), or {\"filter\": {\"field\": \"d\", \"timeUnit\": "
                       "\"yearmonthdate\", \"gte\": \"2026-10-04\"}}, or cut the rows before they go into data.values")
    spec = {k: v for k, v in spec.items() if k not in ("width", "$schema", "config")}
    return {"ok": True, "card": "vega", "id": _next_id(ctx.deps, "v"), "title": title[:100], "reading": reading[:300],
            "sources": sources[:12], "spec": spec}


LIBS = ("d3", "chartjs")


async def html_card(ctx: Ctx, title: str, html: str, data: Any = None, libs: list[str] | None = None,
                    sources: list[str] | None = None, height: int = 420) -> dict[str, Any]:
    """Show a small interactive page you write yourself on the owner's board: an explainer with sliders, a scenario
    calculator, a toy agent simulation, a custom diagram. Plain HTML, CSS and JavaScript (SVG or canvas). The frame has
    no network: no external scripts, fonts or fetches. Dark background (#0A0A0A), light text (#F2E9D8), accent #E2623A.

    Args:
        title: what the page shows.
        html: the page's body (markup, style and script).
        data: the numbers the page draws, as JSON. They reach the page after it loads: read them with
            kirke.onData(function (data) { ... }). Keep data out of the html, so its sources stay checkable.
        libs: libraries to load into the page: "d3" (window.d3) and/or "chartjs" (window.Chart).
        sources: evidence ids or named sources of the numbers in data.
        height: the frame's height in pixels (200 to 900)."""
    if not html.strip():
        return failure("html_card", "the page is empty")
    if len(html) > HTML_MAX or len(json.dumps(data, default=str)) > SPEC_MAX:
        return failure("html_card", f"page or data too large (page at most {HTML_MAX:,}, data {SPEC_MAX:,} characters)")
    unknown = [lib for lib in libs or [] if lib not in LIBS]
    if unknown:
        return failure("html_card", f"unknown libs {unknown}; available: {', '.join(LIBS)}")
    return {"ok": True, "card": "html", "id": _next_id(ctx.deps, "h"), "title": title[:100], "html": html, "data": data,
            "libs": list(dict.fromkeys(libs or [])), "sources": (sources or [])[:12], "height": max(200, min(int(height), 900))}
