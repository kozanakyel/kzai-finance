"""The night mail: one short summary of a closed KZAI day for the owner, computed in code.

``compose_daily_mail`` is pure: the day as KZAI's API returns it (``/crowd/days/{symbol}/{day}``)
and Kirke's stored days (for the verdict strip) go in; the subject, the HTML and the plain text
come out. No model writes a word of it. Without the day it writes the "no result" mail instead.

Email-client HTML in the visual language of KZAI's own daily mail, which this one replaces: tables
and inline styles, no images, web fonts or scripts; the <style> block only adds phone width and dark
mode where a client reads it. Every person is a dot under their temperament, never a name or a code.
"""
from __future__ import annotations

import html as _html
from collections import Counter
from datetime import date
from typing import Any, Iterable

from app.crowd.compute import ORDER_KINDS, order_kind
from app.kzai.temperaments import TEMPERAMENTS, label

KZAI_URL = "https://kzai.org"
HISTORY_DAYS = 14
OUTLOOKS = ("up", "down", "flat", "unsure")
_DAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
_MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
_KIND_WORDS = {"own_decision": "own decision", "rule": "rule", "schedule": "schedule"}
_MESSAGE_WORDS = {"post": "posts", "group": "in groups", "dm": "direct"}
_FOOT = ("Computed by Kirke from KZAI's API; no model wrote this mail. The people are simulated; their money "
         "is a ledger. Not financial advice.")

_SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,Roboto,Helvetica,Arial,sans-serif"
_MONO = "'SF Mono',SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
_NUM = "font-variant-numeric:tabular-nums"
# KZAI's buy/sell pair, checked for colour vision; every direction also carries an arrow, so colour is never alone.
_BUY, _SELL, _HOLD = "#0e9f8e", "#e8553a", "#94a3b8"
_INK, _INK2, _MUTED, _FAINT = "#0b1220", "#334155", "#64748b", "#94a3b8"
_LINE, _BAND, _PAGE, _CARD = "#e2e8f0", "#f4f6f9", "#e9edf2", "#ffffff"
_PANEL, _PANEL_LINE, _PANEL_MUTED = "#0b1220", "#1e293b", "#94a3b8"
_VERDICT_COLOR = {"bullish": _BUY, "bearish": _SELL}
_ARROW = {"bullish": "▲", "bearish": "▼"}
_TEXT_MARK = {"bullish": "^", "bearish": "v"}
_STYLE = (
    "<style>"
    ":root{color-scheme:light dark;supported-color-schemes:light dark}"
    "@media (max-width:620px){.kz-wrap{width:100%!important}.kz-pad{padding-left:16px!important;padding-right:16px!important}"
    ".kz-plabel{width:112px!important}.kz-head{font-size:22px!important}}"
    "@media (prefers-color-scheme:dark){.kz-page{background:#05080f!important}.kz-card{background:#0f1623!important}"
    ".kz-band{background:#131c2b!important}.kz-ink{color:#e5e7eb!important}.kz-ink2{color:#cbd5e1!important}"
    ".kz-muted{color:#94a3b8!important}.kz-line{border-color:#1f2937!important}"
    ".kz-ring{box-shadow:0 0 0 2px #0f1623,0 0 0 4px #e5e7eb!important}.kz-ringkey{border-color:#e5e7eb!important}"
    ".kz-track{background:#1f2937!important}.kz-neutral{background:#334155!important}}"
    "</style>"
)


# ── the numbers, shared by the HTML and the text part ───────────────────────

def _usd(v: float | None) -> str:
    return "n/a" if v is None else f"${v:,.0f}"


def _verdict_line(run: dict[str, Any]) -> str:
    """The net flow beside the margin it is judged against: the margin is the threshold, not the lead."""
    ratio, margin, verdict = run.get("flow_ratio"), run.get("verdict_margin"), run.get("verdict")
    if ratio is None or margin is None:
        return "net flow n/a"
    side = {"bullish": "net buyer", "bearish": "net seller"}.get(verdict, "net flow")
    head = f"{side} {ratio * 100:+.2f}% of crowd equity"
    if verdict not in _VERDICT_COLOR or not margin:
        return f"{head} · inside the ±{margin * 100:.0f}% margin"
    return f"{head} · {abs(ratio) / margin:.1f}× the ±{margin * 100:.0f}% margin"


def _heads(run: dict[str, Any]) -> str:
    asleep = run.get("heads_asleep") or 0
    return (f"buy {run.get('heads_buy')} · sell {run.get('heads_sell')} · hold {run.get('heads_hold')}"
            + (f" ({asleep} of them asleep)" if asleep else ""))


def _orders(people: list[dict[str, Any]]) -> str:
    n, usd = Counter(), Counter()
    for p in people:
        kind = order_kind(p)
        if kind:
            n[kind] += 1
            usd[kind] += abs(p.get("order_usd") or 0)
    if not n:
        return "no orders"
    return " · ".join(f"{_KIND_WORDS[k]} {n[k]}" + (f" ({_usd(usd[k])})" if n[k] else "") for k in ORDER_KINDS)


def _messages(messages: list[dict[str, Any]]) -> str:
    if not messages:
        return "none"
    kinds = Counter(str(m.get("kind") or "other") for m in messages)
    order = [k for k in _MESSAGE_WORDS if k in kinds] + sorted(k for k in kinds if k not in _MESSAGE_WORDS)
    return f"{len(messages)} (" + " · ".join(f"{kinds[k]} {_MESSAGE_WORDS.get(k, k)}" for k in order) + ")"


def _outlook(people: list[dict[str, Any]]) -> str | None:
    """Tomorrow's outlook counts, or None when nobody carries one (days before the forward-looking people)."""
    seen = Counter(p.get("outlook_tomorrow") for p in people if p.get("outlook_tomorrow"))
    if not seen:
        return None
    order = list(OUTLOOKS) + sorted(k for k in seen if k not in OUTLOOKS)
    return " · ".join(f"{k} {seen[k]}" for k in order)


def facts(raw: dict[str, Any]) -> list[tuple[str, str]]:
    """The day's one-line facts, in mail order. A line whose source is absent is left out."""
    people = raw.get("people") or []
    rows = [("Orders", _orders(people)), ("Messages", _messages(raw.get("messages") or []))]
    outlook = _outlook(people)
    if outlook:
        rows.append(("Tomorrow's outlook", outlook))
    if raw.get("belief_line"):
        rows.append(("Belief", str(raw["belief_line"])))
    summary = (raw.get("rule_check") or {}).get("summary")
    if summary:
        rows.append(("Rule check", str(summary)))
    return rows


def _groups(raw: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Every person under their temperament as {did, auto, why}. Without person rows (an old checklist
    day) the dots come from the cohort counts, and asleep and standing orders cannot be told apart."""
    groups: dict[str, list[dict[str, Any]]] = {}
    people = raw.get("people") or []
    for p in people:
        action = str(p.get("action") or "").upper()
        did = {"BUY": "bought", "SELL": "sold"}.get(action) or ("asleep" if p.get("asleep") else "held")
        auto = did in ("bought", "sold") and p.get("order_source") in ("reflex", "schedule")
        why = str(p.get("trigger") or "").replace("_", " ") if auto else did
        groups.setdefault(p.get("archetype") or "unknown", []).append({"did": did, "auto": auto, "why": why})
    if not people:
        for c in (raw["run"].get("payload") or {}).get("cohort_flows") or []:
            groups[c.get("archetype") or "unknown"] = (
                [{"did": "bought", "auto": False, "why": "bought"}] * (c.get("buys") or 0)
                + [{"did": "sold", "auto": False, "why": "sold"}] * (c.get("sells") or 0)
                + [{"did": "held", "auto": False, "why": "held"}] * (c.get("holds") or 0))
    rank = {"bought": 0, "sold": 1, "held": 2, "asleep": 3}
    order = [t for t in TEMPERAMENTS if t in groups] + sorted(t for t in groups if t not in TEMPERAMENTS)
    return {t: sorted(groups[t], key=lambda d: rank[d["did"]]) for t in order}


def _strip(day: date, raw: dict[str, Any] | None, history: Iterable[dict[str, Any]]) -> list[tuple[str, str]]:
    """(date, verdict) of the last stored days up to ``day``, oldest first; the day itself always last."""
    seen = {}
    for d in history:
        run = d.get("run") or {}
        if run.get("simulation_date") and run["simulation_date"] <= str(day):
            seen[run["simulation_date"]] = run.get("verdict") or "n/a"
    if raw is not None:
        seen[str(day)] = raw["run"].get("verdict") or "n/a"
    return sorted(seen.items())[-HISTORY_DAYS:]


def _long_day(day: date) -> str:
    return f"{_DAYS[day.weekday()]} {day.day:02d} {_MONTHS[day.month - 1]} {day.year}"


# ── HTML pieces ─────────────────────────────────────────────────────────────

def _e(v: Any) -> str:
    return _html.escape(str(v))


def _cell(width_pct: float, color: str, h: int = 8) -> str:
    return f'<td width="{width_pct:.2f}%" style="height:{h}px;font-size:0;line-height:0;background:{color}">&nbsp;</td>'


def _row_table(cells: str) -> str:
    return ('<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse">'
            f"<tr>{cells}</tr></table>")


def _band(title: str, body: str, note: str = "", bg: str = _CARD) -> str:
    cls = "kz-band" if bg == _BAND else "kz-card"
    sub = f'<span class="kz-muted" style="font:12px {_SANS};color:{_MUTED};letter-spacing:0;text-transform:none"> · {_e(note)}</span>' if note else ""
    return (f'<tr><td class="{cls} kz-pad kz-line" style="background:{bg};padding:22px 28px;border-top:1px solid {_LINE}">'
            f'<div class="kz-ink" style="font:700 11px {_SANS};letter-spacing:.12em;text-transform:uppercase;color:{_INK};margin-bottom:12px">'
            f"{_e(title)}{sub}</div>{body}</td></tr>")


def _meter(ratio: float, margin: float) -> str:
    """Net flow as % of crowd equity on a ±R axis, the ±margin neutral band shaded."""
    v, m = ratio * 100, margin * 100
    r = max(5.0, float(round(abs(v) * 1.25 + 0.5)))
    color = _SELL if v < 0 else _BUY
    points = sorted({-r, -m, 0.0, m, r, max(-r, min(r, v))})
    cells = []
    for a, b in zip(points, points[1:]):
        mid, width = (a + b) / 2, (b - a) / (2 * r) * 100
        if (v < 0 and v <= mid <= 0) or (v > 0 and 0 <= mid <= v):
            cells.append(_cell(width, color))
        else:
            neutral = -m <= mid <= m
            cells.append(f'<td width="{width:.2f}%" class="{"kz-neutral" if neutral else "kz-track"}" style="height:8px;font-size:0;'
                         f'line-height:0;background:{"#cfd6df" if neutral else "#e3e8ee"}">&nbsp;</td>')
    ticks = "".join(
        f'<td{align} class="kz-muted" style="font:10px {_MONO};color:{_MUTED};padding-top:4px">{_e(t)}</td>'
        for align, t in (("", f"−{r:.0f}%"), (' align="center"', f"neutral ±{m:.0f}%"), (' align="right"', f"+{r:.0f}%")))
    return _row_table("".join(cells)) + _row_table(ticks)


def _dot(person: dict[str, Any]) -> str:
    """One person: filled by what they did, hollow when asleep, ringed when a standing order or the
    schedule placed the order."""
    if person["did"] == "asleep":
        return ('<span title="asleep" style="display:inline-block;width:10px;height:10px;border-radius:7px;'
                'border:2px solid #cbd5e1;margin:0 5px 5px 0"></span>')
    color = {"bought": _BUY, "sold": _SELL}.get(person["did"], _HOLD)
    ring = f"box-shadow:0 0 0 2px {_CARD},0 0 0 4px {_INK};margin:0 8px 5px 3px" if person["auto"] else "margin:0 5px 5px 0"
    cls = ' class="kz-ring"' if person["auto"] else ""
    return (f'<span{cls} title="{_e(person["why"])}" style="display:inline-block;width:14px;height:14px;'
            f'border-radius:7px;background:{color};{ring}"></span>')


def _people_html(groups: dict[str, list[dict[str, Any]]]) -> str:
    rows = "".join(
        f'<tr><td valign="top" width="150" class="kz-plabel kz-ink2" style="padding:2px 12px 2px 0;font:13px/18px {_SANS};color:{_INK2};white-space:nowrap">'
        f'{_e(label(t)[:1].upper() + label(t)[1:])} <span class="kz-muted" style="color:{_FAINT};font:11px {_MONO}">{len(people)}</span></td>'
        f'<td valign="top" style="padding:4px 0 0;line-height:0">{"".join(_dot(p) for p in people)}</td></tr>'
        for t, people in groups.items())

    def key(mark: str, text: str) -> str:
        return f'<span style="white-space:nowrap">{mark} {_e(text)}</span> &nbsp; '

    disc = '<span style="display:inline-block;width:10px;height:10px;border-radius:5px;background:{}"></span>'
    legend = (key(disc.format(_BUY), "bought") + key(disc.format(_SELL), "sold") + key(disc.format(_HOLD), "held")
              + key('<span style="display:inline-block;width:6px;height:6px;border-radius:5px;border:2px solid #cbd5e1"></span>', "asleep")
              + key(f'<span class="kz-ringkey" style="display:inline-block;width:6px;height:6px;border-radius:5px;border:2px solid {_INK}"></span>',
                    "a standing order or the schedule placed it"))
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{rows}</table>'
            f'<div class="kz-muted" style="font:12px/1.8 {_SANS};color:{_MUTED};margin-top:8px">{legend}</div>')


def _facts_html(rows: list[tuple[str, str]]) -> str:
    return '<table role="presentation" width="100%" cellpadding="0" cellspacing="0">' + "".join(
        f'<tr><td valign="top" class="kz-muted kz-line" style="padding:7px 12px 7px 0;font:12px {_SANS};color:{_MUTED};overflow-wrap:anywhere;border-top:1px solid {_LINE}">{_e(k)}</td>'
        f'<td class="kz-ink2 kz-line" style="padding:7px 0;font:13px/1.5 {_SANS};color:{_INK2};border-top:1px solid {_LINE};{_NUM}">{_e(v)}</td></tr>'
        for k, v in rows) + "</table>"


def _strip_html(strip: list[tuple[str, str]]) -> str:
    cells = "".join(
        f'<td align="center" style="padding:0 2px"><div title="{_e(d)} · {_e(v)}" style="background:{_VERDICT_COLOR.get(v, _HOLD)};'
        f'color:#ffffff;border-radius:3px;font:700 11px/22px {_MONO};height:22px">{_ARROW.get(v, "–")}</div></td>' for d, v in strip)
    labels = "".join(f'<td align="center" class="kz-muted" style="padding:4px 2px 0;font:10px {_MONO};color:{_MUTED}">{_e(d[8:10])}</td>'
                     for d, _ in strip)
    return ('<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="table-layout:fixed">'
            f"<tr>{cells}</tr><tr>{labels}</tr></table>")


def _page(subject: str, preheader: str, masthead: str, body: str, *, footer: str = _FOOT) -> str:
    foot = (f'<tr><td class="kz-pad kz-muted" style="padding:16px 28px 8px;font:11px/1.6 {_SANS};color:{_FAINT}">'
            f'{_e(footer)}<br><a href="{KZAI_URL}" style="color:{_MUTED}">kzai.org</a></td></tr>')
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark">'
        f"<title>{_e(subject)}</title>{_STYLE}</head>"
        f'<body class="kz-page" style="margin:0;padding:0;background:{_PAGE}">'
        f'<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent">{_e(preheader)}{"&#8204;&nbsp;" * 40}</div>'
        f'<table role="presentation" class="kz-page" width="100%" cellpadding="0" cellspacing="0" style="background:{_PAGE}">'
        '<tr><td align="center" style="padding:24px 12px">'
        f'<table role="presentation" class="kz-wrap" width="100%" cellpadding="0" cellspacing="0" style="width:100%;max-width:640px;font-family:{_SANS};color:{_INK}">'
        f"{masthead}{body}"
        f'<tr><td class="kz-pad" style="background:{_PANEL};padding:10px 28px;border-radius:0 0 6px 6px;font-size:0;line-height:0">&nbsp;</td></tr>'
        f"{foot}</table></td></tr></table></body></html>")


def _masthead(day: date, symbol: str, right: str, people: str = "") -> str:
    return (
        f'<tr><td class="kz-pad" style="background:{_PANEL};padding:18px 28px 14px;border-radius:6px 6px 0 0">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>'
        f'<td style="font:800 16px {_SANS};color:#ffffff;letter-spacing:.18em">KZAI'
        f'<span style="font:500 12px {_SANS};color:{_PANEL_MUTED};letter-spacing:.04em"> &nbsp;{_e(symbol)} · A SIMULATED CROWD{_e(people)}</span></td>'
        f'<td align="right" style="font:12px {_MONO};color:{_PANEL_MUTED};white-space:nowrap">{_e(_long_day(day))}{_e(right)}</td></tr></table>'
        f'<div style="height:10px;font-size:0;line-height:0;border-bottom:1px solid {_PANEL_LINE}">&nbsp;</div></td></tr>')


# ── the two mails ───────────────────────────────────────────────────────────

def _summary(day: date, raw: dict[str, Any], history: Iterable[dict[str, Any]], symbol: str) -> dict[str, str]:
    run = raw["run"]
    symbol = run.get("symbol") or symbol
    verdict = str(run.get("verdict") or "n/a")
    subject = f"KZAI {symbol} {day} · {verdict.upper()}"
    line, heads, rows = _verdict_line(run), _heads(run), facts(raw)
    groups, strip = _groups(raw), _strip(day, raw, history)
    n_people = run.get("n_personas") or sum(len(g) for g in groups.values())

    text = [f"KZAI · {symbol} · {day} ({run.get('mode') or 'n/a'}) · {n_people} people", "",
            f"Verdict: {verdict.upper()} · {line}", f"Heads: {heads}", "", "The crowd by temperament:"]
    for t, people in groups.items():
        did = Counter(p["did"] for p in people)
        text.append(f"  {label(t):<20} {len(people):>2}   bought {did['bought']} · sold {did['sold']} · held {did['held'] + did['asleep']}"
                    + (f" ({did['asleep']} asleep)" if did["asleep"] else ""))
    text.append("")
    text += [f"{k}: {v}" for k, v in rows]
    if len(strip) > 1:
        text += ["", f"The last {len(strip)} closes (^ bullish, v bearish, - neutral): "
                 + "  ".join(f"{d[8:10]} {_TEXT_MARK.get(v, '-')}" for d, v in strip)]
    text += ["", KZAI_URL, _FOOT]

    color = _VERDICT_COLOR.get(verdict, _MUTED)
    asleep = run.get("heads_asleep") or 0
    figures = [("BUY", run.get("heads_buy"), _BUY), ("SELL", run.get("heads_sell"), _SELL), ("HOLD", run.get("heads_hold"), _HOLD)]
    if asleep:
        figures.append(("ASLEEP", asleep, _FAINT))
    figure_cells = "".join(
        f'<td valign="top" style="padding:14px 22px 0 0;white-space:nowrap"><div class="kz-muted" style="font:10px {_MONO};color:{_MUTED};letter-spacing:.1em">'
        f'<span style="color:{c}">●</span> {k}</div><div class="kz-ink" style="font:700 20px {_MONO};color:{_INK};{_NUM}">{_e(v)}</div></td>'
        for k, v, c in figures)
    meter = (_meter(run["flow_ratio"], run["verdict_margin"])
             if run.get("flow_ratio") is not None and run.get("verdict_margin") is not None else "")
    body = (
        f'<tr><td class="kz-card kz-pad" style="background:{_CARD};padding:24px 28px 22px">'
        f'<div class="kz-muted" style="font:10px {_MONO};color:{_MUTED};letter-spacing:.12em">WHAT THE CROWD\'S MONEY SAID</div>'
        f'<div class="kz-head kz-ink" style="font:700 26px/1.25 {_SANS};color:{_INK};margin:6px 0 2px">'
        f'<span style="color:{color}">{_ARROW.get(verdict, "–")}</span> {_e(verdict.upper())}</div>'
        f'<div class="kz-ink2" style="font:14px/1.5 {_MONO};color:{_INK2};margin-bottom:12px;{_NUM}">{_e(line)}</div>'
        f"{meter}"
        f'<table role="presentation" cellpadding="0" cellspacing="0"><tr>{figure_cells}</tr></table></td></tr>'
        + (_band("The crowd at the close", _people_html(groups), "one dot per person, by temperament", _BAND) if groups else "")
        + _band("The day in lines", _facts_html(rows))
        + (_band(f"The last {len(strip)} closes", _strip_html(strip), "what the crowd's money said each day", _BAND) if len(strip) > 1 else ""))
    masthead = _masthead(day, symbol, f" · {str(run.get('mode') or '').upper()}" if run.get("mode") else "", f" · {n_people} PEOPLE")
    return {"subject": subject, "text": "\n".join(text), "html": _page(subject, f"{verdict.upper()} · {line}", masthead, body),
            "kind": "summary"}


def _missing(day: date, symbol: str, reason: str | None) -> dict[str, str]:
    subject = f"KZAI {symbol} {day} · no result: it could not be produced"
    head = f"No result for {day}; it could not be produced."
    text = [f"KZAI · {symbol} · {day}", "", head] + ([reason] if reason else []) + ["", KZAI_URL, _FOOT]
    body = (f'<tr><td class="kz-card kz-pad" style="background:{_CARD};padding:22px 28px">'
            f'<div style="background:#fee2e2;border-left:3px solid {_SELL};padding:12px 14px;font:15px/1.5 {_SANS};color:#7f1d1d">'
            f"<b>{_e(head)}</b>" + (f'<div style="font:13px/1.5 {_SANS};margin-top:6px">{_e(reason)}</div>' if reason else "")
            + "</div></td></tr>")
    return {"subject": subject, "text": "\n".join(text), "html": _page(subject, head, _masthead(day, symbol, " · NO RESULT"), body),
            "kind": "missing"}


def compose_daily_mail(day: date, raw: dict[str, Any] | None, history: Iterable[dict[str, Any]] = (), *,
                       symbol: str, reason: str | None = None) -> dict[str, str]:
    """The night mail for ``day``: ``subject``, ``html``, ``text`` and ``kind`` (``summary`` or ``missing``).

    ``raw`` is the day as KZAI's API returned it, or None when the API has no such day; ``reason``
    then says what Kirke saw. ``history`` is Kirke's stored days (``kzai_days`` payloads) for the
    strip of the last 14 verdicts up to ``day``. Fields KZAI no longer sends (the analyst note, the
    payoff matrix, the trap side) are never read, so old and new days compose alike."""
    if raw is None:
        return _missing(day, symbol, reason)
    return _summary(day, raw, history, symbol)
