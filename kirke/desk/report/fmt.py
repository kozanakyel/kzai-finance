"""Number and date formats of the old fixed template, and the few fixed words it prints. English only.

The fixed three-page template is on its way out: in the new desk every heading and caption is
written by the agent that writes the section.
"""
from __future__ import annotations

from datetime import date, datetime

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS_LONG = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
               "November", "December"]

WORDS: dict[str, str] = {
    "tagline": "crowd report", "question": "QUESTION",
    "close": "close", "h24": "24 hours", "d7": "7 days", "rsi": "RSI",
    "changes_reading": "This reading changes if:",
    "bullish_verdict": "bullish verdict", "bearish_verdict": "bearish verdict", "neutral_unmarked": "neutral days unmarked",
    "replay": "replay", "live": "live",
    "crowd_heading": "What the crowd said and what it did", "kzai_data": "KZAI DATA",
    "read_bearish": "read the day bearish", "read_bullish": "read the day bullish", "sold": "sold", "bought": "bought",
    "net_flow_caption": "Daily net flow, thousand $. Below the line: selling outweighs buying.",
    "temperament_caption": "Buying (right) and selling (left) by temperament, thousand $.",
    "buys": "buys", "sells": "sells", "thousand_usd": "$K",
    "traces_heading": "Traces of {day}",
    "dumped_red": "sold the red candle", "chased_green": "chased the green", "followed_leader": "copied someone",
    "stopped_out": "stopped out",
    "similar_heading": "Similar days in the record", "similar_condition": "Condition: {condition}.",
    "similar_n": "{n} days meet it (in a record of {total} days); {full} of them have their next {h} days on record.",
    "similar_none": "No other day among the record's {total} days meets this condition.",
    "cond_max_change_7d_pct": "a 7-day fall of {v}% or worse", "cond_min_change_7d_pct": "a 7-day change of at least {v}%",
    "cond_max_rsi": "RSI at or below {v}", "cond_min_rsi": "RSI at or above {v}",
    "cond_max_change_24h_pct": "a 24-hour fall of {v}% or worse",
    "cond_min_change_24h_pct": "a 24-hour change of at least {v}%",
    "context_heading": "Market context", "kirke_research": "KIRKE'S RESEARCH",
    "fear_greed": "Fear and Greed", "dxy": "Dollar index", "us10y": "US 10-year", "spx": "S&P 500",
    "news_heading": "Three news items behind the day", "falsifiers_heading": "What would prove this wrong",
    "sources_heading": "Sources", "retrieved": "time retrieved, UTC",
    "method_heading": "How to read this report",
    "method_note": ("KZAI is a simulation that records what {n} artificial people, each with a life story and a "
                    "wallet, do after reading the same news every day. They are not real investors; the "
                    "figures describe the simulation, not the market."),
    "disclaimer": "Simulated research. Not investment advice.",
    "source_record": "Source: KZAI record, {population}.", "source_boundary": "Replay before {day}, live after.",
    "source_window": "Source: KZAI record, {days}.",
    "mail_subject": "Your report is ready: {title}", "mail_cta": "Open the full report",
    "mail_footer": "The PDF is attached. Simulated research, not investment advice.",
    "mail_unsubscribe": "Unsubscribe", "mail_chart_alt": "Price and the crowd's daily verdicts",
    "no_data": "no data",
}


def t(key: str, **values: object) -> str:
    text = WORDS[key]
    return text.format(**values) if values else text


def number(value: float, decimals: int = 0) -> str:
    """1234567.8 -> '1,234,568'; a negative value takes the minus sign."""
    return ("−" if value < 0 else "") + f"{abs(value):,.{decimals}f}"


def usd(value: float | None, decimals: int = 0) -> str:
    if value is None:
        return "—"
    return ("−" if value < 0 else "") + f"${number(abs(value), decimals)}"


def pct(value: float | None, decimals: int = 1, signed: bool = True) -> str:
    if value is None:
        return "—"
    sign = "−" if value < 0 else ("+" if signed and value > 0 else "")
    return f"{sign}{number(abs(value), decimals)}%"


def thousands(value: float) -> str:
    """A dollar amount in thousands with its sign: -158234 -> '−158'."""
    k = round(value / 1000)
    return ("+" if k > 0 else "") + number(k)


def compact_price(value: float) -> str:
    """67881 -> '67.9k'."""
    return number(value / 1000, 1) + "k"


def day_month(value: date | str, long: bool = False) -> str:
    d = date.fromisoformat(value) if isinstance(value, str) else value
    return f"{d.day} {(MONTHS_LONG if long else MONTHS)[d.month - 1]}"


def day_range(start: date | str, end: date | str) -> str:
    """'9–13 November' inside one month, '28 Oct – 3 Nov' across two."""
    a = date.fromisoformat(start) if isinstance(start, str) else start
    b = date.fromisoformat(end) if isinstance(end, str) else end
    if a == b:
        return day_month(a, long=True)
    if (a.year, a.month) == (b.year, b.month):
        return f"{a.day}–{b.day} {MONTHS_LONG[b.month - 1]}"
    return f"{day_month(a)} – {day_month(b)}"


def full_date(value: date) -> str:
    return f"{day_month(value, long=True)} {value.year}"


def stamp(value: datetime) -> str:
    return f"{day_month(value.date())} {value:%H:%M}"
