"""The parts of the three pages that code fills: figures, tiles, the similar-days box, sources.

The agent writes the analysis (``ReportDraft``); everything here is read straight from
evidence and formatted in code, so no model ever types these numbers.
``StoredReport`` is what a report row keeps: with the evidence rows it is enough to render
the page, the PDF and the mail again at any time.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from desk.evidence.log import Filed
from desk.pipeline.state import ReportRun
from desk.report import fmt
from desk.report.draft import Classification, ReportDraft

SPARK_W, SPARK_H = 60.0, 14.0


class Tile(BaseModel):
    value: str
    label: str
    note: Optional[str] = None
    evidence: Optional[int] = None
    spark: Optional[str] = None            # SVG polyline points of a small trend line
    missing: bool = False


class SimilarBox(BaseModel):
    condition: str
    summary: str
    evidence: Optional[int] = None


class ChartRef(BaseModel):
    ref: str                               # c1..cN: the file name of its PNG
    kind: str
    svg: str
    evidence: int
    caption: str


class Sheet(BaseModel):
    number: int
    rid: str
    code: str
    symbol: str
    question: str
    created_at: datetime
    focus_day: date
    n_people: int
    market: list[Tile]
    traces: list[Tile]
    traces_day: date
    similar: SimilarBox
    macro: list[Tile]
    charts: dict[str, ChartRef]
    gaps: dict[str, str] = Field(default_factory=dict)


class StoredReport(BaseModel):
    """``reports.draft``: the agent's draft, the code-filled sheet, and what the run cost."""

    written: ReportDraft
    sheet: Sheet
    classification: Classification
    cost: dict[str, Any] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


def _spark(values: list[float]) -> str | None:
    if len(values) < 2:
        return None
    low, high = min(values), max(values)
    span = (high - low) or 1.0
    step = SPARK_W / (len(values) - 1)
    return " ".join(f"{i * step:.1f},{SPARK_H - (v - low) / span * SPARK_H:.1f}" for i, v in enumerate(values))


def _market(run: ReportRun, day: Filed | None) -> list[Tile]:
    market = (day.data.get("market") or {}) if day else {}
    eid = day.id if day else None
    return [
        Tile(value=fmt.usd(market.get("close")), label=fmt.t("close"), evidence=eid, missing=not market),
        Tile(value=fmt.pct(market.get("price_change_24h_pct")), label=fmt.t("h24"), evidence=eid),
        Tile(value=fmt.pct(market.get("price_change_7d_pct")), label=fmt.t("d7"), evidence=eid),
        Tile(value="—" if market.get("rsi") is None else fmt.number(market["rsi"]), label=fmt.t("rsi"), evidence=eid),
    ]


def _traces(traces: Filed | None) -> list[Tile]:
    counts = (traces.data.get("counts") or {}) if traces else {}
    return [Tile(value="—" if traces is None else str(counts.get(key, 0)), label=fmt.t(key),
                 evidence=traces.id if traces else None, missing=traces is None)
            for key in ("dumped_red", "chased_green", "followed_leader", "stopped_out")]


def _similar(similar: Filed | None) -> SimilarBox:
    if similar is None:
        return SimilarBox(condition="", summary=fmt.t("no_data"))
    data = similar.data
    parts = [fmt.t(f"cond_{key}", v=fmt.number(abs(value), 0 if float(value).is_integer() else 1))
             for key, value in data["condition"].items()]
    joiner = " and "
    condition = fmt.t("similar_condition", condition=joiner.join(parts))
    if data["n"] == 0:
        summary = fmt.t("similar_none", total=data["n_days_in_record"])
    else:
        summary = fmt.t("similar_n", n=data["n"], total=data["n_days_in_record"],
                         full=data["n_with_full_horizon"], h=data["horizon_days"])
    return SimilarBox(condition=condition, summary=summary, evidence=similar.id)


def _macro(run: ReportRun) -> list[Tile]:
    tiles = []
    fear = run.pack.get("fear_greed")
    if fear and fear.data.get("days"):
        days = fear.data["days"]
        tiles.append(Tile(value=str(days[0]["value"]), label=fmt.t("fear_greed"), note=fmt.day_month(days[0]["date"]),
                          evidence=fear.id, spark=_spark([d["value"] for d in reversed(days)])))
    else:
        tiles.append(Tile(value="—", label=fmt.t("fear_greed"), missing=True))
    quotes = {q["symbol"]: q for q in (run.pack["macro"].data.get("quotes") if run.pack.get("macro") else [])}
    for symbol, key, decimals in (("DX-Y.NYB", "dxy", 1), ("^TNX", "us10y", 2), ("^GSPC", "spx", 0)):
        quote = quotes.get(symbol)
        if not quote or "error" in quote:
            tiles.append(Tile(value="—", label=fmt.t(key), missing=True))
            continue
        value = fmt.number(quote["price"], decimals)
        tiles.append(Tile(value=value + "%" if key == "us10y" else value,
                          label=fmt.t(key), note=fmt.day_month(quote["market_day"]),
                          evidence=run.pack["macro"].id, spark=_spark([c["close"] for c in quote["closes"]])))
    return tiles


def _caption(run: ReportRun, kind: str, data: dict[str, Any]) -> str:
    population = run.days[-1]["run"].get("population_id", "KZAI") if run.days else "KZAI"
    if kind == "price_verdicts":
        text = fmt.t("source_record", population=population)
        if data.get("first_live_day") and data["first_live_day"] != data["days"][0]["date"]:
            text += " " + fmt.t("source_boundary", day=fmt.day_month(data["first_live_day"], long=True))
        return text
    start = data.get("start") or data["days"][0]["date"]
    end = data.get("end") or data["days"][-1]["date"]
    window = fmt.t("source_window", days=fmt.day_range(start, end))
    lead = {"net_flow": fmt.t("net_flow_caption"), "flow_by_temperament": fmt.t("temperament_caption")}.get(kind)
    return f"{lead} {window}" if lead else window


def build_sheet(run: ReportRun, *, number: int, rid: str, code: str, created_at: datetime) -> Sheet:
    """Fill the code-owned parts of the pages from what the run collected."""
    assert run.plan is not None, "the sheet is built after the plan was collected"
    focus = run.plan.focus_day
    day = run.pack.get(f"kzai_day:{focus}")
    charts = {}
    for index, (kind, (image, filed)) in enumerate(run.charts.items(), 1):
        charts[kind] = ChartRef(ref=f"c{index}", kind=kind, svg=image.svg, evidence=filed.id,
                                caption=_caption(run, kind, filed.data))
    return Sheet(
        number=number, rid=rid, code=code, symbol="BTC", question=run.question, created_at=created_at,
        focus_day=focus, n_people=int(((day.data.get("did") or {}).get("n_personas") if day else None) or 38),
        market=_market(run, day), traces=_traces(run.pack.get("traces")), traces_day=focus,
        similar=_similar(run.pack.get("similar_days")), macro=_macro(run), charts=charts, gaps=dict(run.gaps),
    )
