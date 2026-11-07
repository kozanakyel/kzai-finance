"""The daily result email — composed from stored rows, sent once per runner flow.

Policy (owner decision 2026-09-18): one email per day, its body is the analyst
note plus the day's numbers; a failed step turns the same email into the alert
instead of sending a second one. The 04:17 retry, when it finds the day already
stored and nothing broken, sends nothing — a duplicate mail is noise.

``compose_daily_mail`` is pure (record + step statuses in, subject/text/html
out) so its shape is pinned by free tests; ``send_daily_mail`` is the one
network call and never raises into the runner.
"""
from __future__ import annotations

import html as _html
import os
from dataclasses import dataclass
from datetime import date

from core.config.settings import settings
from core.crowd.models import CrowdRunAudit, CrowdRunRecord, PersonaDayRecord
from core.exceptions.errors import UnknownAssetError
from core.market import get_asset
from infra.libs.logger import get_logger
from infra.services.resend_service import ResendService

logger = get_logger("infra.daily_mail")

NARRATIVE_SECTIONS: tuple[tuple[str, str], ...] = (
    ("Market maker", "market_maker_read"),
    ("Game theory", "game_theory_read"),
    ("The crowd", "crowd_read"),
    ("What changed", "what_changed"),
)
OK_STATUSES = {"ok", "skipped"}


@dataclass(frozen=True)
class MailContent:
    subject: str
    text: str
    html: str
    kind: str  # "result" | "failed" | "warn"


def should_send(results: dict[str, str]) -> bool:
    """Send when a crowd day was produced or any step went bad; stay quiet on an all-skipped retry."""
    bad = [k for k, v in results.items() if v not in OK_STATUSES]
    crowd_ran = any(k.endswith(":crowd") and v == "ok" for k, v in results.items())
    return bool(bad) or crowd_ran


def _pct(v: float | None, digits: int = 2) -> str:
    return "n/a" if v is None else f"{v:+.{digits}f}%"


def _usd(v: float | None) -> str:
    return "n/a" if v is None else f"${v:,.0f}"


def _asset_unit(symbol: str) -> str:
    try:
        return get_asset(symbol).unit_name
    except UnknownAssetError:
        return symbol


def _price(symbol: str, v: float | None) -> str:
    """A close printed with the registry's decimals: $75,742.61 for BTC, $0.0408 for STRK."""
    if v is None:
        return "n/a"
    try:
        return get_asset(symbol).fmt_price(v)
    except UnknownAssetError:
        return f"${v:,.2f}"


def _units(record: CrowdRunRecord, decimals: int) -> str:
    return f"{record.market_maker.inventory_units:+.{decimals}f} {_asset_unit(record.symbol)}"


def _usd_signed(v: float | None) -> str:
    if v is None:
        return "n/a"
    if round(v) == 0:
        return "$0"
    return f"{'-' if v < 0 else '+'}${abs(v):,.0f}"


def _verdict_line(record: CrowdRunRecord) -> str:
    """Magnitude next to the verdict (owner decision 2026-09-21).

    "margin 1%" printed alone was read as the size of the lead; it is the
    threshold. So: the side, the flow ratio, and how many margins it is.
    """
    ratio = record.flow_ratio * 100
    margin = record.verdict_margin * 100
    side = {"bullish": "net buyer", "bearish": "net seller"}.get(record.verdict, "net flow")
    if record.verdict == "neutral" or not record.verdict_margin:
        return f"{side} {ratio:+.2f}% of equity · inside the ±{margin:.0f}% margin"
    return f"{side} {ratio:+.2f}% of equity · {abs(record.flow_ratio) / record.verdict_margin:.1f}× the ±{margin:.0f}% margin"


def _cohort_rows(record: CrowdRunRecord) -> list[dict]:
    return list(record.payload.get("cohort_flows") or [])


def _run_url() -> str | None:
    server, repo, run_id = os.getenv("GITHUB_SERVER_URL"), os.getenv("GITHUB_REPOSITORY"), os.getenv("GITHUB_RUN_ID")
    if server and repo and run_id:
        return f"{server}/{repo}/actions/runs/{run_id}"
    return None


def _rule_check(audit: CrowdRunAudit | None) -> str:
    """Plan 019 stage 0: how much of the day a fixed rule table reproduces."""
    return audit.summary() if audit is not None else "not computed for this run"


def _reflex_line(record: CrowdRunRecord) -> str:
    """Plan 019 stage 2: orders no model placed, and the cash that arrived today."""
    fills = list(record.payload.get("reflex_fills") or [])
    if not fills and not record.deposits_usd:
        return "no standing order fired · no deposits"
    names = ", ".join(f"{f['code']} {f['name']} {_usd_signed(f['usd'])}" for f in fills[:6])
    more = f" (+{len(fills) - 6} more)" if len(fills) > 6 else ""
    return (
        f"{record.n_reflex_orders} standing-order fill(s)"
        + (f": {names}{more}" if names else "")
        + f" · deposits {_usd(record.deposits_usd)}"
    )


def _posts_line(record: CrowdRunRecord) -> str:
    """Plan 019 stage 5: the day's first posts, quoted; words never move the numbers."""
    posts = list(record.payload.get("top_posts") or [])
    if not posts:
        return "no posts today" if record.payload.get("n_messages") is not None else "n/a"
    return " · ".join(f"{p['code']} ({p['round']}): \"{p['text']}\"" for p in posts[:3])


def _belief_line(record: CrowdRunRecord) -> str:
    """Plan 019 stage 3/7: what the awake people thought, beside what their money did.
    A run before judgement has no belief block and says so."""
    belief = record.payload.get("belief") or {}
    if not belief:
        return "n/a (checklist population)"
    bal = f"{record.belief_balance:+.2f}" if record.belief_balance is not None else "n/a"
    line = (
        f"balance {bal} · bullish/bearish/unclear/no read {belief.get('heads_bullish', 0)}/{belief.get('heads_bearish', 0)}/"
        f"{belief.get('heads_unclear', 0)}/{belief.get('heads_no_read', 0)}"
    )
    if record.pent_up_buy_usd is not None and record.pent_up_sell_usd is not None:
        line += f" · pent-up buy {_usd(record.pent_up_buy_usd)} sell {_usd(record.pent_up_sell_usd)}"
    n_beliefs = record.payload.get("n_beliefs")
    if n_beliefs:
        line += f" · {n_beliefs} beliefs rewritten tonight (Sunday reflection)"
    return line


def _subtype_rows(record: CrowdRunRecord) -> list[dict]:
    return list(record.payload.get("subtype_cohort_flows") or [])


# ── html ─────────────────────────────────────────────────────────────────────
# The crowd first: a sentence built from the stored numbers, then every person as a dot;
# the money's verdict is a strip under them, not a headline. Email-client HTML: tables and
# inline styles, no images, no web fonts, no scripts. The <style> block only adds phone
# width and dark mode where a client reads it. Same numbers as the text part, all escaped.

_SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,Roboto,Helvetica,Arial,sans-serif"
_MONO = "'SF Mono',SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
_NUM = "font-variant-numeric:tabular-nums"
# Buy/sell pair validated for colour vision (deutan ΔE 12.9 light and dark); sell is always
# left and buy right, and every direction also carries ▲/▼, so colour is never alone.
_BUY, _SELL, _HOLD = "#0e9f8e", "#e8553a", "#94a3b8"
_INK, _INK2, _MUTED, _FAINT = "#0b1220", "#334155", "#64748b", "#94a3b8"
_LINE, _BAND, _PAGE, _CARD = "#e2e8f0", "#f4f6f9", "#e9edf2", "#ffffff"
_PANEL, _PANEL_LINE, _PANEL_INK, _PANEL_MUTED = "#0b1220", "#1e293b", "#e2e8f0", "#94a3b8"
_AMBER = "#fbbf24"
_VERDICT_COLOR = {"bullish": _BUY, "bearish": _SELL}
_ARROW = {"bullish": "▲", "bearish": "▼"}
_ARCHETYPE_ORDER = ("cautious_investor", "methodical_investor", "whale_accumulator", "speculator", "fomo_trader", "panic_seller")
_STYLE = (
    "<style>"
    ":root{color-scheme:light dark;supported-color-schemes:light dark}"
    "@media (max-width:620px){.kz-wrap{width:100%!important}.kz-pad{padding-left:16px!important;padding-right:16px!important}"
    ".kz-fig{display:inline-block!important;width:50%!important;box-sizing:border-box;border-left:0!important;padding-left:0!important}"
    ".kz-plabel{width:112px!important}.kz-head{font-size:21px!important}}"
    "@media (prefers-color-scheme:dark){.kz-page{background:#05080f!important}.kz-card{background:#0f1623!important}"
    ".kz-band{background:#131c2b!important}.kz-ink{color:#e5e7eb!important}.kz-ink2{color:#cbd5e1!important}"
    ".kz-muted{color:#94a3b8!important}.kz-line{border-color:#1f2937!important}.kz-axis{background:#64748b!important}"
    ".kz-ring{box-shadow:0 0 0 2px #0f1623,0 0 0 4px #e5e7eb!important}.kz-ringkey{border-color:#e5e7eb!important}"
    ".kz-track{background:#1f2937!important}.kz-neutral{background:#334155!important}}"
    "</style>"
)


def _e(v) -> str:
    return _html.escape(str(v))


def _label(archetype: str) -> str:
    return str(archetype).replace("_", " ").capitalize()


def _pct_or_na(v, digits: int = 2) -> str:
    return "n/a" if v is None else f"{v:+.{digits}f}%"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _cell(width_pct: float, color: str, h: int = 8, extra: str = "") -> str:
    return (f'<td width="{width_pct:.2f}%" style="height:{h}px;font-size:0;line-height:0;background:{color}{extra}">&nbsp;</td>')


def _row_table(cells: str, extra: str = "") -> str:
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse{extra}">'
            f"<tr>{cells}</tr></table>")


def _signed_html(v: float | None) -> str:
    if v is None:
        return "n/a"
    if round(v) == 0:
        return f'<span class="kz-muted" style="color:{_MUTED}">$0</span>'
    arrow, color = ("▲", _BUY) if v > 0 else ("▼", _SELL)
    return f'<span style="color:{color}">{arrow}</span> {_e(_usd_signed(v))}'


def _band(title: str, body: str, note: str = "", bg: str = _CARD) -> str:
    cls = "kz-band" if bg == _BAND else "kz-card"
    sub = (f'<span class="kz-muted" style="font:12px {_SANS};color:{_MUTED};letter-spacing:0;text-transform:none"> · {_e(note)}</span>'
           if note else "")
    return (f'<tr><td class="{cls} kz-pad kz-line" style="background:{bg};padding:22px 28px;border-top:1px solid {_LINE}">'
            f'<div class="kz-ink" style="font:700 11px {_SANS};letter-spacing:.12em;text-transform:uppercase;color:{_INK};margin-bottom:12px">'
            f"{_e(title)}{sub}</div>{body}</td></tr>")


def _meter(ratio: float, margin: float) -> str:
    """Net flow as % of crowd equity on a ±R axis, the ±margin neutral band shaded."""
    v, m = ratio * 100, margin * 100
    r = max(5.0, float(round(abs(v) * 1.25 + 0.5)))
    color = _SELL if v < 0 else _BUY
    pts = sorted({-r, -m, 0.0, m, r, max(-r, min(r, v))})
    cells = []
    for a, b in zip(pts, pts[1:]):
        mid = (a + b) / 2
        filled = (v < 0 and v <= mid <= 0) or (v > 0 and 0 <= mid <= v)
        width = (b - a) / (2 * r) * 100
        if filled:
            cells.append(_cell(width, color))
        else:
            neutral = -m <= mid <= m
            cells.append(f'<td width="{width:.2f}%" class="{"kz-neutral" if neutral else "kz-track"}" style="height:8px;font-size:0;'
                         f'line-height:0;background:{"#cfd6df" if neutral else "#e3e8ee"}">&nbsp;</td>')
    ticks = "".join(
        f'<td{align} class="kz-muted" style="font:10px {_MONO};color:{_MUTED};padding-top:4px">{_e(t)}</td>'
        for align, t in (("", f"−{r:.0f}%"), (' align="center"', f"neutral ±{m:.0f}%"), (' align="right"', f"+{r:.0f}%"))
    )
    return _row_table("".join(cells)) + _row_table(ticks)


def _diverging(rows: list[tuple[str, str, float, float, str]], scale: float) -> str:
    """Per row: name and figure on one line, then sell growing left and buy growing right of one axis."""
    out = []
    for name, sub, sell, buy, figure in rows:
        sp = min(100.0, sell / scale * 100) if scale else 0.0
        bp = min(100.0, buy / scale * 100) if scale else 0.0
        left = _row_table((_cell(100 - sp, "transparent") if sp < 100 else "") + (_cell(sp, _SELL, 8, ";border-radius:3px 0 0 3px") if sp else ""))
        right = _row_table((_cell(bp, _BUY, 8, ";border-radius:0 3px 3px 0") if bp else "") + (_cell(100 - bp, "transparent") if bp < 100 else ""))
        out.append(
            f'<tr><td valign="bottom" style="padding:8px 10px 3px 0"><span class="kz-ink" style="font:600 13px {_SANS};color:{_INK}">{_e(name)}</span>'
            f' <span class="kz-muted" style="font:12px {_SANS};color:{_MUTED};{_NUM}">{_e(sub)}</span></td>'
            f'<td valign="bottom" align="right" class="kz-ink" style="padding:8px 0 3px;font:600 13px {_MONO};color:{_INK};white-space:nowrap;{_NUM}">{figure}</td></tr>'
            '<tr><td colspan="2" style="padding:0 0 6px">'
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse"><tr>'
            f'<td width="50%" style="padding:0">{left if sp else "&nbsp;"}</td>'
            f'<td width="2" class="kz-axis" style="background:{_INK2};height:14px;font-size:0;line-height:0">&nbsp;</td>'
            f'<td width="50%" style="padding:0">{right if bp else "&nbsp;"}</td></tr></table></td></tr>'
        )
    head = (f'<tr><td colspan="2" align="center" class="kz-muted" style="font:10px {_MONO};color:{_MUTED};letter-spacing:.08em;padding-bottom:2px">'
            "◀ SELL &nbsp;&nbsp;│&nbsp;&nbsp; BUY ▶</td></tr>")
    return '<table role="presentation" width="100%" cellpadding="0" cellspacing="0">' + head + "".join(out) + "</table>"


def _dot(color: str | None, title: str, auto: bool = False) -> str:
    """One person. Filled by what they did; hollow when they did not look; ringed when a
    standing order acted for them."""
    if color is None:
        return (f'<span title="{_e(title)}" style="display:inline-block;width:10px;height:10px;border-radius:7px;'
                'border:2px solid #cbd5e1;margin:0 5px 5px 0"></span>')
    ring = f"box-shadow:0 0 0 2px {_CARD},0 0 0 4px {_INK};margin:0 8px 5px 3px" if auto else "margin:0 5px 5px 0"
    cls = ' class="kz-ring"' if auto else ""
    return (f'<span{cls} title="{_e(title)}" style="display:inline-block;width:14px;height:14px;'
            f'border-radius:7px;background:{color};{ring}"></span>')


def _people_grid(record: CrowdRunRecord, day_records: list | None) -> str:
    """Every person by archetype. Without the day's rows (an older caller) the dots come from
    the cohort counts, and 'did not look' / 'standing order' cannot be told apart."""
    groups: dict[str, list[str]] = {}
    detailed = bool(day_records)
    if detailed:
        for d in sorted(day_records, key=lambda d: d.persona_code):
            if d.decision.asleep:
                dot = _dot(None, f"{d.persona_code} · did not look")
            else:
                auto = d.decision.order_source in ("reflex", "schedule")
                color = {"BUY": _BUY, "SELL": _SELL}.get(d.order.side.value, _HOLD)
                what = d.decision.trigger.replace("_", " ") if auto else d.order.side.value.lower()
                dot = _dot(color, f"{d.persona_code} · {what}", auto)
            groups.setdefault(d.archetype, []).append(dot)
    else:
        for c in _cohort_rows(record):
            groups[c["archetype"]] = ([_dot(_BUY, "bought")] * c["buys"] + [_dot(_SELL, "sold")] * c["sells"]
                                      + [_dot(_HOLD, "held")] * c["holds"])
    if not groups:
        return ""
    order = [a for a in _ARCHETYPE_ORDER if a in groups] + sorted(a for a in groups if a not in _ARCHETYPE_ORDER)
    rows = "".join(
        f'<tr><td valign="top" width="150" class="kz-plabel kz-ink2" style="padding:2px 12px 2px 0;font:13px/18px {_SANS};color:{_INK2};white-space:nowrap">'
        f'{_e(_label(a))} <span class="kz-muted" style="color:{_FAINT};font:11px {_MONO}">{len(groups[a])}</span></td>'
        f'<td valign="top" style="padding:4px 0 0;line-height:0">{"".join(groups[a])}</td></tr>'
        for a in order
    )

    def key(color: str | None, text: str, ring: bool = False) -> str:
        if ring:
            mark = f'<span class="kz-ringkey" style="display:inline-block;width:6px;height:6px;border-radius:5px;border:2px solid {_INK}"></span>'
        elif color is None:
            mark = '<span style="display:inline-block;width:6px;height:6px;border-radius:5px;border:2px solid #cbd5e1"></span>'
        else:
            mark = f'<span style="display:inline-block;width:10px;height:10px;border-radius:5px;background:{color}"></span>'
        return f'<span style="white-space:nowrap">{mark} {_e(text)}</span> &nbsp; '

    legend = key(_BUY, "bought") + key(_SELL, "sold") + key(_HOLD, "held")
    if detailed:
        legend += key(None, "did not look") + key(None, "a standing order acted", ring=True)
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{rows}</table>'
            f'<div class="kz-muted" style="font:12px/1.8 {_SANS};color:{_MUTED};margin-top:8px">{legend}</div>')


def _crowd_sentence(record: CrowdRunRecord, change_24h: float | None) -> tuple[str, str]:
    """Headline and sub-line from stored numbers only; no model writes these words."""
    n, asleep = record.n_personas, record.heads_asleep
    awake_hold = max(record.heads_hold - asleep, 0)
    move = f"a {abs(change_24h):.1f}% {'drop' if change_24h < 0 else 'rise'}" if change_24h else "a flat close"
    if record.heads_buy + record.heads_sell == 0:
        head = f"None of the {n} traded on {move}."
    elif record.heads_sell >= record.heads_buy:
        head = f"{record.heads_sell} of {n} sold into {move}. {record.heads_buy} bought."
    else:
        head = f"{record.heads_buy} of {n} bought into {move}. {record.heads_sell} sold."
    bits = [f"{awake_hold} held"] + ([f"{asleep} did not look"] if asleep else [])
    # stops, targets and rebalancing bands alike; scheduled DCA buys are "schedule", not counted here
    standing = [f for f in (record.payload.get("reflex_fills") or []) if f.get("source") == "reflex"]
    if standing:
        bits.append(f"{_plural(len(standing), 'standing order')} fired with no one deciding")
    sub = ", ".join(bits) + "."
    belief = record.payload.get("belief") or {}
    readers = belief.get("heads_bullish", 0) + belief.get("heads_bearish", 0) + belief.get("heads_unclear", 0)
    if readers:
        lean, k = max((("bearish", belief.get("heads_bearish", 0)), ("bullish", belief.get("heads_bullish", 0))), key=lambda x: x[1])
        sub += f" {k} of the {readers} who gave a read called the day {lean}."
    return head, sub


def _lead_split(text: str) -> tuple[str, str]:
    i = text.find(". ")
    return (text, "") if i < 0 else (text[: i + 1], text[i + 2:])


def _render_html(
    day: date, symbol: str, results: dict[str, str], record: CrowdRunRecord | None, audit: CrowdRunAudit | None,
    bad: list[str], narrative: dict, note_ok: bool, url: str | None, subject: str,
    day_records: list | None = None, history: list[CrowdRunRecord] | None = None,
) -> str:
    rows: list[str] = []
    m = (record.payload.get("market") or {}) if record else {}

    # masthead: who, when, the tape, how every step went
    ch24 = m.get("price_change_24h_pct")
    arrow24 = ("▲", _BUY) if (ch24 or 0) > 0 else ("▼", _SELL) if (ch24 or 0) < 0 else ("", _PANEL_MUTED)
    tape = [(symbol, _price(symbol, record.close) if record else "n/a")]
    if record:
        tape += [("24H", f'<span style="color:{arrow24[1]}">{arrow24[0]}</span> {_e(_pct_or_na(ch24))}'),
                 ("7D", _e(_pct_or_na(m.get("price_change_7d_pct")))), ("RSI", _e(m.get("rsi", "n/a"))), ("VOL", _e(m.get("vol_regime", "n/a")))]
    tape_cells = "".join(
        f'<td style="padding:0 18px 6px 0;white-space:nowrap"><div style="font:10px {_MONO};color:{_PANEL_MUTED};letter-spacing:.08em">{_e(k)}</div>'
        f'<div style="font:600 14px {_MONO};color:{_PANEL_INK};{_NUM}">{v}</div></td>' for k, v in tape
    )
    steps = " &nbsp;".join(
        f'<span style="color:{_PANEL_MUTED if v in OK_STATUSES else _SELL};white-space:nowrap">{"✓" if v in OK_STATUSES else "✕"} {_e(k.split(":")[-1])}'
        + ("" if v in OK_STATUSES else f" {_e(v)}") + "</span>"
        for k, v in results.items()
    )
    run_link = f' &nbsp;<a href="{_e(url)}" style="color:{_PANEL_MUTED}">run log</a>' if url else ""
    people = f" · {record.n_personas} PEOPLE" if record else ""
    rows.append(
        f'<tr><td class="kz-pad" style="background:{_PANEL};padding:18px 28px 14px;border-radius:6px 6px 0 0">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>'
        f'<td style="font:800 16px {_SANS};color:#ffffff;letter-spacing:.18em">KZAI'
        f'<span style="font:500 12px {_SANS};color:{_PANEL_MUTED};letter-spacing:.04em"> &nbsp;A SIMULATED CROWD{people}</span></td>'
        f'<td align="right" style="font:12px {_MONO};color:{_PANEL_MUTED};white-space:nowrap">{_e(day.strftime("%a %d %b %Y").upper())}'
        + (f" · {_e(record.mode.upper())}" if record else "") + "</td></tr></table>"
        f'<div style="height:12px;font-size:0;line-height:0;border-bottom:1px solid {_PANEL_LINE}">&nbsp;</div>'
        f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin-top:12px"><tr>{tape_cells}</tr></table>'
        f'<div style="font:11px {_MONO};color:{_PANEL_MUTED};margin-top:4px">{steps}{run_link}</div></td></tr>'
    )

    if bad or record is None:
        what = ", ".join(bad) if bad else "No crowd run was stored for this day."
        rows.append(
            f'<tr><td class="kz-card kz-pad" style="background:{_CARD};padding:16px 28px 0">'
            f'<div style="background:#fee2e2;border-left:3px solid {_SELL};padding:10px 14px;font:14px {_SANS};color:#7f1d1d">'
            f"<b>Something failed.</b> {_e(what)}</div></td></tr>"
        )
    if record is not None and record.warnings:
        rows.append(
            f'<tr><td class="kz-card kz-pad" style="background:{_CARD};padding:16px 28px 0">'
            f'<div style="background:#fffbeb;border-left:3px solid #d97706;padding:8px 12px;font:12px/1.6 {_SANS};color:#92400e">'
            "<b>Warnings</b><br>" + "<br>".join(f"⚠ {_e(w)}" for w in record.warnings) + "</div></td></tr>"
        )

    if record is not None:
        # the crowd first: a sentence, then every person
        head, sub = _crowd_sentence(record, ch24)
        verdict_color = _VERDICT_COLOR.get(record.verdict, _MUTED)
        trap = record.trap_side.replace("_", " ")
        rows.append(
            f'<tr><td class="kz-card kz-pad" style="background:{_CARD};padding:26px 28px 22px">'
            f'<div class="kz-muted" style="font:10px {_MONO};color:{_MUTED};letter-spacing:.12em">THE CROWD AT THE CLOSE</div>'
            f'<div class="kz-head kz-ink" style="font:700 24px/1.25 {_SANS};color:{_INK};margin:6px 0">{_e(head)}</div>'
            f'<div class="kz-ink2" style="font:15px/1.5 {_SANS};color:{_INK2};margin-bottom:18px">{_e(sub)}</div>'
            f"{_people_grid(record, day_records)}"
            f'<div class="kz-band" style="margin-top:20px;background:{_BAND};border-radius:6px;padding:14px 16px">'
            f'<div class="kz-muted" style="font:10px {_MONO};color:{_MUTED};letter-spacing:.1em">WHAT THEIR MONEY SAID</div>'
            f'<div class="kz-ink" style="font:600 13px/1.5 {_MONO};color:{_INK};margin:4px 0 10px">'
            f'<span style="color:{verdict_color}">{_ARROW.get(record.verdict, "–")}</span> {_e(record.verdict)} · {_e(_verdict_line(record))}</div>'
            f"{_meter(record.flow_ratio, record.verdict_margin)}"
            f'<div class="kz-muted" style="font:12px {_SANS};color:{_MUTED};margin-top:10px">trap side: '
            f'<b class="kz-ink" style="color:{_INK}">{_e(trap)}</b></div></div></td></tr>'
        )

        bal = f"{record.belief_balance:+.2f}" if record.belief_balance is not None else "n/a"
        figs = [
            ("NET FLOW", _signed_html(record.net_flow_usd), f"gross {_usd(record.gross_flow_usd)}"),
            ("BELIEF", _e(bal), "bearish −1 · bullish +1"),
            ("MARKET MAKER", _e(_usd_signed(record.market_maker.equity_usd)), _units(record, 2)),
            ("CROWD", _e(f"${record.crowd_equity_usd / 1e6:,.2f}M" if abs(record.crowd_equity_usd) >= 1e6 else _usd(record.crowd_equity_usd)),
             f"calls {record.n_called}/{record.n_personas} · ${record.cost_usd:.3f}"),
        ]
        fig_cells = "".join(
            f'<td width="25%" valign="top" class="kz-fig kz-line" style="padding:16px 10px 16px {"0" if i == 0 else "14px"};'
            f'{"" if i == 0 else f"border-left:1px solid {_LINE};"}">'
            f'<div class="kz-muted" style="font:10px {_MONO};color:{_MUTED};letter-spacing:.1em">{k}</div>'
            f'<div class="kz-ink" style="font:700 17px {_MONO};color:{_INK};margin:4px 0 2px;{_NUM};white-space:nowrap">{v}</div>'
            f'<div class="kz-muted" style="font:11px {_SANS};color:{_MUTED}">{_e(s)}</div></td>'
            for i, (k, v, s) in enumerate(figs)
        )
        rows.append(f'<tr><td class="kz-card kz-pad kz-line" style="background:{_CARD};padding:0 28px;border-top:1px solid {_LINE}">'
                    f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>{fig_cells}</tr></table></td></tr>')

        if history and len(history) > 1:
            cells, labels = [], []
            for r in history[-14:]:
                c = _VERDICT_COLOR.get(r.verdict, _HOLD)
                cells.append(f'<td align="center" style="padding:0 2px"><div title="{_e(r.simulation_date)} · {_e(r.verdict)}" '
                             f'style="background:{c};color:#ffffff;border-radius:3px;font:700 11px/22px {_MONO};height:22px">'
                             f'{_ARROW.get(r.verdict, "–")}</div></td>')
                labels.append(f'<td align="center" class="kz-muted" style="padding:4px 2px 0;font:10px {_MONO};color:{_MUTED}">'
                              f'{r.simulation_date.strftime("%d")}</td>')
            rows.append(_band(f"The last {len(cells)} closes",
                              '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="table-layout:fixed">'
                              f'<tr>{"".join(cells)}</tr><tr>{"".join(labels)}</tr></table>', "what the crowd's money said each day", _BAND))

        cohorts = _cohort_rows(record)
        if cohorts:
            scale = max(max(c["sell_usd"], c["buy_usd"]) for c in cohorts) or 1
            rows.append(_band("Who moved the money", _diverging(
                [(_label(c["archetype"]), f'{c["n"]} people · {c["buys"]} bought · {c["sells"]} sold', c["sell_usd"], c["buy_usd"],
                  _signed_html(c["net_usd"])) for c in cohorts], scale), "net flow by cohort · who supplied the verdict"))

        if record.forced_flows:
            shocks = sorted(record.forced_flows, key=lambda x: x.shock_pct)
            scale = max(max(f.forced_sell_usd, f.forced_buy_usd) for f in shocks) or 1
            prow = []
            for f in shocks:
                side, usd = ("sell", f.forced_sell_usd) if f.forced_sell_usd >= f.forced_buy_usd else ("buy", f.forced_buy_usd)
                prow.append((f"{f.shock_pct:+.0f}%", f"{f.n_forced_sellers} forced to sell · {f.n_forced_buyers} to buy",
                             f.forced_sell_usd, f.forced_buy_usd, f'<span class="kz-muted" style="color:{_MUTED}">{side}</span> {_e(_usd(usd))}'))
            rows.append(_band("If the price moves", _diverging(prow, scale), "payoff matrix: their own stops and targets, not a forecast", _BAND))

        posts = list(record.payload.get("top_posts") or [])
        if posts:
            archetype_of = {d.persona_code: d.archetype for d in (day_records or [])}
            cards = ""
            for p in posts[:3]:
                who = f' · {_e(_label(archetype_of[p["code"]]))}' if p["code"] in archetype_of else ""
                cards += (
                    f'<tr><td valign="top" width="44" style="padding:0 10px 14px 0"><div style="width:36px;height:36px;border-radius:18px;'
                    f'background:{_PANEL};color:#ffffff;font:700 12px/36px {_MONO};text-align:center">{_e(str(p["code"])[:2])}</div></td>'
                    f'<td valign="top" style="padding:0 0 14px"><div class="kz-ink" style="font:600 13px {_SANS};color:{_INK}">{_e(p["code"])}'
                    f'<span class="kz-muted" style="font:12px {_SANS};color:{_MUTED};font-weight:400">{who} · round {_e(p["round"])}</span></div>'
                    f'<div class="kz-band kz-ink2" style="background:{_BAND};border-radius:4px 12px 12px 12px;padding:10px 14px;margin-top:4px;'
                    f'font:14px/1.5 {_SANS};color:{_INK2}">{_e(p["text"])}</div></td></tr>'
                )
            rows.append(_band("What they said", f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{cards}</table>',
                              "on the feed, to each other"))

        # the analyst: one card per question, alternating bands, the first sentence as the lead
        if note_ok:
            shown = 0
            for label, key in NARRATIVE_SECTIONS:
                if not narrative.get(key):
                    continue
                lead, rest = _lead_split(str(narrative[key]))
                bg = _BAND if shown % 2 == 0 else _CARD
                rows.append(
                    f'<tr><td class="{"kz-band" if bg == _BAND else "kz-card"} kz-pad kz-line" style="background:{bg};padding:22px 28px;border-top:1px solid {_LINE}">'
                    f'<div class="kz-muted" style="font:10px {_MONO};color:{_MUTED};letter-spacing:.12em">ANALYST NOTE · {_e(label.upper())}</div>'
                    f'<div class="kz-ink" style="font:600 17px/1.4 {_SANS};color:{_INK};margin:6px 0">{_e(lead)}</div>'
                    + (f'<div class="kz-ink2" style="font:14px/1.65 {_SANS};color:{_INK2}">{_e(rest)}</div>' if rest else "")
                    + "</td></tr>"
                )
                shown += 1
        else:
            reason = (f"Analyst note unavailable: {narrative.get('fallback_reason', '')}" if narrative
                      else "No analyst note stored for this day.")
            rows.append(_band("Analyst note", f'<div class="kz-ink2" style="font:14px {_SANS};color:{_INK2}">{_e(reason)}</div>', bg=_BAND))

        # details: the rest of the record, for whoever wants it
        body = ""
        subtypes = _subtype_rows(record)
        if subtypes:
            moving = [c for c in subtypes if round(c["net_usd"])]
            still = [c for c in subtypes if not round(c["net_usd"])]
            body += (f'<div class="kz-ink" style="font:600 13px {_SANS};color:{_INK};margin-bottom:6px">Net flow by sub-type</div>'
                     '<table role="presentation" width="100%" cellpadding="0" cellspacing="0">'
                     + "".join(
                         f'<tr><td class="kz-ink2" style="padding:3px 10px 3px 0;font:13px {_SANS};color:{_INK2}">{_e(_label(c["subtype"]))}'
                         f' <span class="kz-muted" style="color:{_FAINT};font:11px {_MONO}">{c["n"]} · {c["buys"]}/{c["sells"]}/{c["holds"]}</span></td>'
                         f'<td align="right" class="kz-ink" style="padding:3px 0;font:600 12px {_MONO};color:{_INK};{_NUM};white-space:nowrap">{_signed_html(c["net_usd"])}</td></tr>'
                         for c in moving)
                     + "</table>")
            if still:
                names = ", ".join(f'{_label(c["subtype"]).lower()} {c["n"]}' for c in still)
                body += f'<div class="kz-muted" style="font:12px/1.5 {_SANS};color:{_MUTED};margin:6px 0 16px">No net flow: {_e(names)}</div>'
        details = [
            ("Close", f'{_price(record.symbol, record.close)} · 24h {m.get("price_change_24h_pct")}% · 7d {m.get("price_change_7d_pct")}% · RSI {m.get("rsi")} · vol {m.get("vol_regime")}'),
            ("Net flow", f"{_usd_signed(record.net_flow_usd)} ({record.flow_ratio * 100:+.2f}% of equity) · gross {_usd(record.gross_flow_usd)} · activity {record.activity_ratio * 100:.2f}%"),
            ("Heads", f"buy/sell/hold {record.heads_buy}/{record.heads_sell}/{record.heads_hold} · asleep {record.heads_asleep} · herding heads "
                      f"{record.headcount_herding if record.headcount_herding is not None else 'n/a'} · capital {record.capital_herding if record.capital_herding is not None else 'n/a'}"),
            ("Rule check", _rule_check(audit)),
            ("Reflexes", _reflex_line(record)),
            ("Belief", _belief_line(record)),
            ("Crowd equity", _usd(record.crowd_equity_usd)),
            ("Market maker", f"inventory {_units(record, 4)} · cash {_usd(record.market_maker.cash_usd)} · equity {_usd_signed(record.market_maker.equity_usd)} · fees {_usd(record.market_maker.fee_income_usd)}"),
            ("Calls", f"{record.n_called}/{record.n_personas} · fallbacks {record.n_fallback} · cost ${record.cost_usd:.4f}"),
        ]
        body += '<table role="presentation" width="100%" cellpadding="0" cellspacing="0">' + "".join(
            f'<tr><td valign="top" class="kz-muted kz-line" style="padding:6px 12px 6px 0;font:12px {_SANS};color:{_MUTED};white-space:nowrap;border-top:1px solid {_LINE}">{_e(k)}</td>'
            f'<td class="kz-ink2 kz-line" style="padding:6px 0;font:12px/1.5 {_SANS};color:{_INK2};border-top:1px solid {_LINE}">{_e(v)}</td></tr>'
            for k, v in details
        ) + "</table>"
        rows.append(_band("Details", body))

    # watch tomorrow closes on the dark panel; without it the panel is a thin band
    watch = narrative.get("watch_tomorrow") if (record is not None and note_ok) else None
    if watch:
        items = "".join(
            f'<tr><td valign="top" style="font:600 12px {_MONO};color:{_AMBER};padding:10px 12px 10px 0">{i:02d}</td>'
            f'<td style="font:14px/1.5 {_SANS};color:{_PANEL_INK};padding:10px 0;border-top:1px solid {_PANEL_LINE}">{_e(c)}</td></tr>'
            for i, c in enumerate(watch, 1)
        )
        rows.append(
            f'<tr><td class="kz-pad" style="background:{_PANEL};padding:22px 28px 20px;border-radius:0 0 6px 6px">'
            f'<div style="font:700 11px {_SANS};letter-spacing:.12em;color:#ffffff;margin-bottom:6px">WATCH TOMORROW'
            f'<span style="font:12px {_SANS};color:{_PANEL_MUTED};letter-spacing:0"> · conditions, not predictions</span></div>'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{items}</table>'
            f'<div style="font:11px {_SANS};color:{_PANEL_MUTED};margin-top:10px">{_e(narrative.get("disclaimer", ""))}'
            + (f' · note by {_e(narrative.get("model"))}' if narrative.get("model") else "") + "</div></td></tr>"
        )
    else:
        disclaimer = f'<span style="font:11px {_SANS};color:{_PANEL_MUTED}">{_e(narrative.get("disclaimer", ""))}</span>' if narrative.get("disclaimer") else "&nbsp;"
        rows.append(f'<tr><td class="kz-pad" style="background:{_PANEL};padding:10px 28px;border-radius:0 0 6px 6px">{disclaimer}</td></tr>')

    links = f'<a href="https://kzai.org" style="color:{_MUTED}">kzai.org</a>' + (f' · <a href="{_e(url)}" style="color:{_MUTED}">run log</a>' if url else "")
    rows.append(
        f'<tr><td class="kz-pad kz-muted" style="padding:16px 28px 8px;font:11px/1.6 {_SANS};color:{_FAINT}">'
        "Every number above is read from stored rows. The people are simulated; their money is a ledger. "
        f"For informational purposes only. Not financial advice.<br>{links}</td></tr>"
    )

    preheader = _e(subject.split(" · ", 1)[-1] if record else subject)
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark">'
        f"<title>{_e(subject)}</title>{_STYLE}</head>"
        f'<body class="kz-page" style="margin:0;padding:0;background:{_PAGE}">'
        f'<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent">{preheader}{"&#8204;&nbsp;" * 40}</div>'
        f'<table role="presentation" class="kz-page" width="100%" cellpadding="0" cellspacing="0" style="background:{_PAGE}">'
        '<tr><td align="center" style="padding:24px 12px">'
        f'<table role="presentation" class="kz-wrap" width="640" cellpadding="0" cellspacing="0" style="width:640px;max-width:640px;font-family:{_SANS};color:{_INK}">'
        f'{"".join(rows)}</table></td></tr></table></body></html>'
    )


def compose_daily_mail(
    day: date,
    symbol: str,
    results: dict[str, str],
    record: CrowdRunRecord | None,
    audit: CrowdRunAudit | None = None,
    day_records: list[PersonaDayRecord] | None = None,
    history: list[CrowdRunRecord] | None = None,
) -> MailContent:
    """Subject + plain text + HTML for one symbol-day.

    ``record`` is the newest stored crowd run for the day (None when the crowd
    step produced nothing). ``results`` is the runner's step → status map.
    ``audit`` is that run's checklist audit (plan 019 stage 0), printed beside the
    head count; None prints "not computed", never a guess. ``day_records`` (the run's
    ``persona_days``) draw every person in the HTML; ``history`` (the latest run of each of
    the last days, oldest first, today included) draws the verdict strip. Both are optional
    and change only the HTML: without them it falls back to cohort counts and no strip.
    """
    bad = sorted(k for k, v in results.items() if v not in OK_STATUSES)
    narrative = (record.payload.get("narrative") if record else None) or {}
    note_ok = bool(narrative) and not narrative.get("is_fallback")
    warn = bool(record) and (record.n_fallback > 0 or (bool(narrative) and not note_ok) or bool(record.warnings))

    if bad:
        kind = "failed"
        subject = f"FAILED · KZAI {symbol} {day} · " + ", ".join(f"{k.split(':')[-1]}={results[k]}" for k in bad)
    elif record is None:
        kind = "failed"
        subject = f"FAILED · KZAI {symbol} {day} · no crowd run stored"
    else:
        kind = "warn" if warn else "result"
        subject = (
            f"{'WARN · ' if warn else ''}KZAI {symbol} {day} · {record.verdict.upper()} · "
            f"buy/sell/hold {record.heads_buy}/{record.heads_sell}/{record.heads_hold}"
            + (f"/asleep {record.heads_asleep}" if record.heads_asleep else "")
        )
        if record.trap_side != "none":
            subject += f" · {record.trap_side.replace('_', ' ')}"

    # ── plain text ───────────────────────────────────────────────────────────
    lines: list[str] = [f"KZAI Finance · {symbol} · {day}", ""]
    lines.append("Steps: " + ", ".join(f"{k.split(':')[-1]}={v}" for k, v in results.items()))
    url = _run_url()
    if url:
        lines.append(f"Run: {url}")
    lines.append("")

    if record is not None:
        m = record.payload.get("market") or {}
        lines += [
            f"VERDICT {record.verdict.upper()} · {_verdict_line(record)} · mode {record.mode}",
            f"Close {_price(record.symbol, record.close)} · 24h {m.get('price_change_24h_pct')}% · 7d {m.get('price_change_7d_pct')}% · "
            f"RSI {m.get('rsi')} · vol regime {m.get('vol_regime')}",
            f"Net flow {_usd_signed(record.net_flow_usd)} ({record.flow_ratio * 100:+.2f}% of equity) · "
            f"gross {_usd(record.gross_flow_usd)} · activity {record.activity_ratio * 100:.2f}%",
            f"Heads buy/sell/hold {record.heads_buy}/{record.heads_sell}/{record.heads_hold} · "
            f"asleep {record.heads_asleep} · "
            f"herding heads {record.headcount_herding if record.headcount_herding is not None else 'n/a'} · "
            f"capital {record.capital_herding if record.capital_herding is not None else 'n/a'} · "
            f"crowd equity {_usd(record.crowd_equity_usd)}",
            f"Rule check: {_rule_check(audit)}",
            f"Reflexes: {_reflex_line(record)}",
            f"Belief: {_belief_line(record)}",
            f"Said: {_posts_line(record)}",
            f"Market maker: inventory {record.market_maker.inventory_units:+.4f} BTC · cash {_usd(record.market_maker.cash_usd)} · "
            f"equity {_usd_signed(record.market_maker.equity_usd)} · fees {_usd(record.market_maker.fee_income_usd)}",
            f"Trap side: {record.trap_side.replace('_', ' ')}",
        ]
        if record.forced_flows:
            lines.append("Payoff matrix:")
            for f in sorted(record.forced_flows, key=lambda x: x.shock_pct):
                lines.append(
                    f"  {f.shock_pct:+.0f}%  forced sell {_usd(f.forced_sell_usd)} ({f.n_forced_sellers})   "
                    f"forced buy {_usd(f.forced_buy_usd)} ({f.n_forced_buyers})"
                )
        if _cohort_rows(record):
            lines.append("Net flow by cohort:")
            for c in _cohort_rows(record):
                lines.append(
                    f"  {c['archetype']:<22} n {c['n']:>2}  buy/sell/hold {c['buys']}/{c['sells']}/{c['holds']}  "
                    f"buy {_usd(c['buy_usd'])}  sell {_usd(c['sell_usd'])}  net {_usd_signed(c['net_usd'])}"
                )
        if _subtype_rows(record):
            lines.append("Net flow by sub-type:")
            for c in _subtype_rows(record):
                lines.append(
                    f"  {c['subtype']:<22} n {c['n']:>2}  buy/sell/hold {c['buys']}/{c['sells']}/{c['holds']}  "
                    f"net {_usd_signed(c['net_usd'])}"
                )
        lines.append(
            f"Calls {record.n_called}/{record.n_personas} · fallbacks {record.n_fallback} · cost ${record.cost_usd:.4f}"
        )
        lines.append("")
        if note_ok:
            lines.append(f"ANALYST NOTE ({narrative.get('model', '')})")
            for label, key in NARRATIVE_SECTIONS:
                if narrative.get(key):
                    lines += [f"{label}. {narrative[key]}", ""]
            if narrative.get("watch_tomorrow"):
                lines.append("Watch tomorrow:")
                lines += [f"- {c}" for c in narrative["watch_tomorrow"]]
                lines.append("")
            lines.append(narrative.get("disclaimer", ""))
        elif narrative:
            lines.append(f"Analyst note unavailable: {narrative.get('fallback_reason', '')}")
        else:
            lines.append("No analyst note stored for this day.")
        if record.warnings:
            lines += ["", "Warnings:"] + [f"! {w}" for w in record.warnings]
    else:
        lines.append("No crowd run was stored for this day. See the step statuses above and the run log.")
    lines += ["", "Every number above is read from stored rows. For informational purposes only. Not financial advice."]
    text = "\n".join(lines)

    html = _render_html(day, symbol, results, record, audit, bad, narrative, note_ok, url, subject, day_records, history)
    return MailContent(subject=subject, text=text, html=html, kind=kind)


async def send_daily_mail(content: MailContent, service: ResendService | None = None) -> str | None:
    """Send once; log and return None on any problem — the runner's exit code never depends on mail."""
    to = [a.strip() for a in settings.daily_mail_to.split(",") if a.strip()]
    svc = service or ResendService()
    if not to or not svc.configured:
        logger.info("daily_mail skipped - %s", "no DAILY_MAIL_TO" if not to else "no RESEND_API_KEY")
        return None
    try:
        message_id = await svc.send(
            to=to, subject=content.subject, html=content.html, text=content.text,
            from_=settings.daily_mail_from, tags={"kind": content.kind},
        )
    except Exception as exc:  # noqa: BLE001 - mail is telemetry
        logger.error("daily_mail FAILED: %r", exc)
        return None
    logger.info("daily_mail sent id=%s kind=%s to=%d recipient(s) subject=%r", message_id, content.kind, len(to), content.subject)
    return message_id
