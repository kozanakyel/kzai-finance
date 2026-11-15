"""The typed shapes of a report: what the classifier decides, what the agent plans, what it writes.

The agent never produces the page or the PDF. It fills ``ReportDraft``; the template renders
it. Evidence is cited as ``E<id>``: inline as ``[E12]`` in prose, as ``"E12"`` in a field.
"""
from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field

QuestionType = Literal["state", "event", "news", "mirror", "weekly"]
ChartKind = Literal["price_verdicts", "said_vs_did", "net_flow", "flow_by_temperament"]
CHART_CATALOGUE: tuple[str, ...] = ("price_verdicts", "said_vs_did", "net_flow", "flow_by_temperament")
LANGUAGES = ("tr", "en")


class Classification(BaseModel):
    """The classifier's reading of a question, before any research."""

    language: str = Field(description="ISO 639-1 code of the language the question is written in, e.g. tr or en")
    question_type: QuestionType = Field(description=(
        "state: what is the crowd doing now. event: a specific move or day. news: how a news item affected "
        "the crowd. mirror: the asker describes something they consider doing. weekly: what happened this week."))
    in_scope: bool = Field(description="True when the desk can answer: a question about Bitcoin and KZAI's simulated crowd")
    out_of_scope_reason: Optional[str] = Field(default=None, description="One sentence, only when in_scope is false")
    reframed: bool = Field(default=False, description="True when the question asked for advice and was turned into a mirror question")
    mirror_question: Optional[str] = Field(default=None, description=(
        "Only when reframed: the question rewritten, in its own language, as a question about what the record "
        "shows of people who did the same thing"))


class SearchPlan(BaseModel):
    query: str = Field(description="One web search, in English unless the topic is local")
    news: bool = Field(default=True, description="Search recent news instead of the whole web")


class SimilarDaysPlan(BaseModel):
    """The market condition that describes the focus day. At least one bound must be set."""

    max_change_7d_pct: Optional[float] = None
    min_change_7d_pct: Optional[float] = None
    max_rsi: Optional[float] = None
    min_rsi: Optional[float] = None
    max_change_24h_pct: Optional[float] = None
    min_change_24h_pct: Optional[float] = None
    horizon_days: int = Field(default=7, description="How many following days to sum up")


class ReportPlan(BaseModel):
    """What the report needs. The desk collects all of it at once, in code."""

    focus_day: date = Field(description="The stored KZAI day the report is about")
    window_start: date = Field(description="First day of the said-vs-did and flow charts")
    window_end: date = Field(description="Last day of that window; normally the focus day")
    detail_days: list[date] = Field(default_factory=list, description="Other days to read in full (the focus day always is)")
    story_days: list[date] = Field(default_factory=list, description="Days whose ledger story to read (the focus day always is)")
    newspaper_days: list[date] = Field(default_factory=list, description="Days whose newspaper to read; each is long")
    message_days: list[date] = Field(default_factory=list, description="Days whose posts and messages to read")
    fred_series: list[str] = Field(default_factory=list, description="FRED series ids, e.g. DGS10, DFF")
    yahoo_symbols: list[str] = Field(default_factory=list, description="Yahoo symbols beyond the macro strip, e.g. ^IXIC, GC=F")
    searches: list[SearchPlan] = Field(default_factory=list, description="Web searches; they count against the search budget")
    scrape_urls: list[str] = Field(default_factory=list, description="Pages to read in full")
    similar_days: SimilarDaysPlan
    charts: list[ChartKind] = Field(description="Charts for page 2, from the catalogue; price_verdicts is always drawn")


class Finding(BaseModel):
    value: str = Field(description="The figure as it appears on the tile, e.g. '36 / 38' or '2'")
    label: str = Field(description="What the figure counts")
    note: str = Field(description="One short qualifier: the day, or the other side of the figure")
    evidence: list[str] = Field(description="Evidence ids the figure comes from, e.g. ['E12']")


class ChartSlot(BaseModel):
    chart: ChartKind
    title: str = Field(description="A title that states what the chart shows as a conclusion, not a topic")


class NewsItem(BaseModel):
    headline: str = Field(description="The news item in one line, in the report's language")
    source: str = Field(description="Outlet or desk, e.g. 'KZAI newspaper, coin desk' or 'CoinDesk'")
    published: date
    evidence: str = Field(description="The evidence id the item comes from, e.g. 'E31'")


class Claim(BaseModel):
    text: str = Field(description="One dated, checkable statement about KZAI's simulated crowd or the BTC price")
    due_at: date = Field(description="The day it can be checked")


class ReportDraft(BaseModel):
    """The three pages, as fields. Limits come from the template (``desk/report/limits.py``)."""

    # Page 1: the answer
    title: str = Field(description="A thesis, not a topic")
    reframed_note: Optional[str] = Field(default=None, description=(
        "Only when the question asked for advice: one sentence saying the report answers what the record "
        "shows instead"))
    short_answer: str = Field(description="The answer in up to four lines, with [E..] after the figures")
    findings: list[Finding]
    price_chart_title: str
    reading_changes_if: str = Field(description="What would change this reading, in one sentence")
    # Page 2: the crowd
    crowd_charts: list[ChartSlot]
    traces_note: str = Field(description="Who is behind the day's traces, by temperament, with [E..]")
    similar_days_note: str = Field(description="What the similar-day query found, n included, with [E..]")
    # Page 3: the context
    news: list[NewsItem]
    falsifiers: list[str] = Field(description="Three conditions that would prove this reading wrong")
    claims: list[Claim]

    def texts(self) -> dict[str, str]:
        """Every text the reader sees, by field name (for the checks that run over all of them)."""
        out = {"title": self.title, "reframed_note": self.reframed_note or "", "short_answer": self.short_answer,
               "price_chart_title": self.price_chart_title, "reading_changes_if": self.reading_changes_if,
               "traces_note": self.traces_note, "similar_days_note": self.similar_days_note}
        for i, f in enumerate(self.findings, 1):
            out |= {f"findings[{i}].value": f.value, f"findings[{i}].label": f.label, f"findings[{i}].note": f.note}
        for i, c in enumerate(self.crowd_charts, 1):
            out[f"crowd_charts[{i}].title"] = c.title
        for i, n in enumerate(self.news, 1):
            out |= {f"news[{i}].headline": n.headline, f"news[{i}].source": n.source}
        for i, text in enumerate(self.falsifiers, 1):
            out[f"falsifiers[{i}]"] = text
        for i, c in enumerate(self.claims, 1):
            out[f"claims[{i}].text"] = c.text
        return out
