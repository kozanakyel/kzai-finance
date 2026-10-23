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
from core.btc.models import CrowdRunAudit, CrowdRunRecord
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
# Email-client HTML: tables for layout, inline styles, no web fonts, no scripts. The
# <style> block only adds what clients that read it can use (phone width, dark mode);
# without it the mail still reads. Same numbers as the text part, everything escaped.

_FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
_INK, _MUTED, _FAINT, _LINE, _CARD, _PAGE, _SOFT = "#0f172a", "#64748b", "#94a3b8", "#e2e8f0", "#ffffff", "#f1f5f9", "#f8fafc"
_GREEN, _RED, _AMBER, _SLATE = "#15803d", "#b91c1c", "#b45309", "#475569"
_GREEN_SOFT, _RED_SOFT, _AMBER_SOFT, _SLATE_SOFT = "#dcfce7", "#fee2e2", "#fef3c7", "#e2e8f0"
_VERDICT = {"bullish": (_GREEN, _GREEN_SOFT), "bearish": (_RED, _RED_SOFT)}
_STYLE = (
    "<style>"
    ":root{color-scheme:light dark;supported-color-schemes:light dark}"
    "@media (max-width:620px){.kz-wrap{width:100%!important}.kz-pad{padding-left:16px!important;padding-right:16px!important}"
    ".kz-bar{display:none!important}.kz-big{font-size:28px!important}}"
    "@media (prefers-color-scheme:dark){.kz-page{background:#0b1220!important}.kz-card{background:#111827!important}"
    ".kz-soft{background:#1f2937!important}.kz-ink{color:#e5e7eb!important}.kz-muted{color:#9ca3af!important}"
    ".kz-line{border-color:#1f2937!important}}"
    "</style>"
)


def _e(v) -> str:
    return _html.escape(str(v))


def _signed_color(v: float | None) -> str:
    return _GREEN if (v or 0) > 0 else _RED if (v or 0) < 0 else _SLATE


def _pct_or_na(v) -> str:
    return "n/a" if v is None else f"{v:+.2f}%"


def _compact_usd(v: float | None) -> str:
    if v is None:
        return "n/a"
    if abs(v) >= 1e6:
        return f"${v / 1e6:,.2f}M"
    return _usd(v)


def _chip(text: str, fg: str, bg: str) -> str:
    return (f'<span style="display:inline-block;padding:2px 9px;border-radius:999px;background:{bg};color:{fg};'
            f'font-size:12px;font-weight:600;line-height:18px;white-space:nowrap">{_e(text)}</span>')


def _bar(share: float, color: str, height: int = 8) -> str:
    """A horizontal bar, ``share`` in 0..1 of the track; table cells so every client draws it."""
    pct = max(0, min(100, round(share * 100)))
    if 0 < share and pct == 0:
        pct = 1
    cell = f"height:{height}px;font-size:0;line-height:0;mso-line-height-rule:exactly"
    cells = []
    if pct:
        cells.append(f'<td width="{pct}%" style="{cell};background:{color};border-radius:{height // 2}px">&nbsp;</td>')
    if pct < 100:
        cells.append(f'<td class="kz-soft" style="{cell};background:{_SOFT}">&nbsp;</td>')
    return ('<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:separate">'
            f'<tr>{"".join(cells)}</tr></table>')


def _stacked(segments: list[tuple[int, str]], height: int = 12) -> str:
    total = sum(n for n, _ in segments) or 1
    cell = f"height:{height}px;font-size:0;line-height:0"
    cells = [
        f'<td width="{max(1, round(n / total * 100))}%"{' class="kz-soft"' if c == _SOFT else ""} style="{cell};background:{c}">&nbsp;</td>'
        for n, c in segments if n
    ]
    return ('<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;'
            f'border-radius:6px;overflow:hidden"><tr>{"".join(cells)}</tr></table>')


def _section(title: str, body: str, note: str | None = None) -> str:
    head = (f'<div class="kz-muted" style="font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;'
            f'color:{_MUTED};margin:0 0 {4 if note else 12}px">{_e(title)}</div>')
    if note:
        head += f'<div class="kz-muted" style="font-size:13px;color:{_MUTED};margin:0 0 12px">{_e(note)}</div>'
    return (f'<tr><td class="kz-card kz-pad kz-line" style="background:{_CARD};padding:22px 28px;border-top:1px solid {_LINE}">'
            f"{head}{body}</td></tr>")


def _tile(label: str, value: str, sub: str, color: str = _INK) -> str:
    return (f'<td width="50%" valign="top" style="padding:0 6px 12px 0">'
            f'<div class="kz-soft" style="background:{_SOFT};border-radius:10px;padding:12px 14px">'
            f'<div class="kz-muted" style="font-size:12px;color:{_MUTED}">{_e(label)}</div>'
            f'<div{' class="kz-ink"' if color == _INK else ""} style="font-size:20px;font-weight:700;color:{color};margin:2px 0">{_e(value)}</div>'
            f'<div class="kz-muted" style="font-size:12px;color:{_MUTED}">{_e(sub)}</div></div></td>')


def _flow_rows(rows: list[dict], name_key: str, detail: bool) -> str:
    peak = max((abs(c["net_usd"]) for c in rows), default=0) or 1
    out = []
    for c in rows:
        name = str(c[name_key]).replace("_", " ")
        sub = _e(f'n {c["n"]} · buy/sell/hold {c["buys"]}/{c["sells"]}/{c["holds"]}')
        if detail:
            sub += '<br>' + _e(f'buy {_usd(c["buy_usd"])} · sell {_usd(c["sell_usd"])}')
        color = _signed_color(c["net_usd"])
        out.append(
            '<tr>'
            f'<td valign="top" width="42%" style="padding:7px 12px 7px 0"><div class="kz-ink" style="font-size:14px;font-weight:600;color:{_INK}">{_e(name)}</div>'
            f'<div class="kz-muted" style="font-size:12px;color:{_MUTED}">{sub}</div></td>'
            f'<td valign="middle" width="36%" class="kz-bar" style="padding:7px 12px 7px 0">{_bar(abs(c["net_usd"]) / peak, color)}</td>'
            f'<td valign="middle" align="right" style="padding:7px 0;white-space:nowrap;font-size:14px;font-weight:700;color:{color}">'
            f'{_e(_usd_signed(c["net_usd"]))}</td></tr>'
        )
    return '<table role="presentation" width="100%" cellpadding="0" cellspacing="0">' + "".join(out) + "</table>"


def _render_html(
    day: date, symbol: str, results: dict[str, str], record: CrowdRunRecord | None, audit: CrowdRunAudit | None,
    bad: list[str], narrative: dict, note_ok: bool, url: str | None, subject: str,
) -> str:
    verdict = record.verdict if record else ""
    accent, accent_soft = _VERDICT.get(verdict, (_SLATE, _SLATE_SOFT))
    rows: list[str] = []

    # header band: who, when, how every step went
    steps = " ".join(
        _chip(f'{k.split(":")[-1]} {v}', _GREEN if v in OK_STATUSES else _RED, _GREEN_SOFT if v in OK_STATUSES else _RED_SOFT)
        for k, v in results.items()
    )
    when = day.strftime("%a %d %b %Y")
    rows.append(
        f'<tr><td class="kz-pad" style="background:{_INK};padding:20px 28px;border-radius:14px 14px 0 0">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>'
        f'<td style="color:#ffffff;font-size:18px;font-weight:800;letter-spacing:.12em">KZAI'
        f'<span style="color:{_FAINT};font-size:13px;font-weight:500;letter-spacing:0"> &nbsp;daily crowd · {_e(symbol)}</span></td>'
        f'<td align="right" style="color:#cbd5e1;font-size:13px;white-space:nowrap">{_e(when)}</td></tr></table></td></tr>'
    )
    run_link = f' &nbsp;<a href="{_e(url)}" style="color:{_MUTED};font-size:12px">run log</a>' if url else ""
    rows.append(f'<tr><td class="kz-card kz-pad" style="background:{_CARD};padding:14px 28px 0">{steps}{run_link}</td></tr>')

    if bad or record is None:
        what = ", ".join(bad) if bad else "No crowd run was stored for this day."
        rows.append(
            f'<tr><td class="kz-card kz-pad" style="background:{_CARD};padding:14px 28px 0">'
            f'<div style="background:{_RED_SOFT};border-left:4px solid {_RED};border-radius:8px;padding:12px 14px;color:#7f1d1d;font-size:14px">'
            f"<b>Something failed.</b> {_e(what)}</div></td></tr>"
        )
    if record is not None and record.warnings:
        items = "".join(f'<li style="margin:2px 0">{_e(w)}</li>' for w in record.warnings)
        rows.append(
            f'<tr><td class="kz-card kz-pad" style="background:{_CARD};padding:14px 28px 0">'
            f'<div style="background:{_AMBER_SOFT};border-left:4px solid {_AMBER};border-radius:8px;padding:10px 14px;color:#78350f;font-size:13px">'
            f'<b>Warnings</b><ul style="margin:4px 0 0;padding-left:18px">{items}</ul></div></td></tr>'
        )

    if record is not None:
        m = record.payload.get("market") or {}
        belief = record.payload.get("belief") or {}
        chips = [_chip(record.mode, _SLATE, _SLATE_SOFT)]
        chips.append(_chip(f'trap side {record.trap_side.replace("_", " ")}', _AMBER if record.trap_side != "none" else _SLATE,
                           _AMBER_SOFT if record.trap_side != "none" else _SLATE_SOFT))
        rows.append(
            f'<tr><td class="kz-card kz-pad" style="background:{_CARD};padding:16px 28px 6px">'
            f'<div style="background:{accent_soft};border-radius:12px;padding:18px 20px">'
            f'<div class="kz-big" style="font-size:34px;line-height:38px;font-weight:800;letter-spacing:.02em;color:{accent}">{_e(record.verdict.upper())}</div>'
            f'<div style="font-size:15px;color:{_INK};margin:4px 0 10px">{_e(_verdict_line(record))}</div>'
            f'{" ".join(chips)}</div></td></tr>'
        )

        bal = f"{record.belief_balance:+.2f}" if record.belief_balance is not None else "n/a"
        belief_sub = (f'bullish/bearish/unclear {belief.get("heads_bullish", 0)}/{belief.get("heads_bearish", 0)}/'
                      f'{belief.get("heads_unclear", 0)}') if belief else "checklist population"
        tiles = [
            _tile("BTC close", _usd(record.close), f'24h {_pct_or_na(m.get("price_change_24h_pct"))} · 7d {_pct_or_na(m.get("price_change_7d_pct"))}'),
            _tile("Net flow", _usd_signed(record.net_flow_usd), f"{record.flow_ratio * 100:+.2f}% of equity · gross {_usd(record.gross_flow_usd)}",
                  _signed_color(record.net_flow_usd)),
            _tile("Heads", f"{record.heads_buy} / {record.heads_sell} / {record.heads_hold}",
                  "buy / sell / hold" + (f" · {record.heads_asleep} asleep" if record.heads_asleep else "")),
            _tile("Belief balance", bal, belief_sub, _signed_color(record.belief_balance)),
            _tile("Market maker", _usd_signed(record.market_maker.equity_usd),
                  f"inventory {record.market_maker.inventory_btc:+.4f} BTC · fees {_usd(record.market_maker.fee_income_usd)}"),
            _tile("Crowd equity", _compact_usd(record.crowd_equity_usd), f"calls {record.n_called}/{record.n_personas} · cost ${record.cost_usd:.4f}"),
        ]
        grid = "".join(f"<tr>{tiles[i]}{tiles[i + 1]}</tr>" for i in range(0, len(tiles), 2))
        awake_hold = max(record.heads_hold - record.heads_asleep, 0)
        heads = _stacked([(record.heads_buy, _GREEN), (record.heads_sell, _RED), (awake_hold, "#cbd5e1"), (record.heads_asleep, _SOFT)])
        legend = (f'<div class="kz-muted" style="font-size:12px;color:{_MUTED};margin-top:6px">'
                  f'<span style="color:{_GREEN}">■</span> buy {record.heads_buy} &nbsp; <span style="color:{_RED}">■</span> sell {record.heads_sell}'
                  f' &nbsp; <span style="color:#cbd5e1">■</span> hold {awake_hold} &nbsp; <span style="color:{_FAINT}">□</span> asleep {record.heads_asleep}</div>')
        rows.append(
            f'<tr><td class="kz-card kz-pad" style="background:{_CARD};padding:14px 22px 4px 28px">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{grid}</table>'
            f'<div style="padding:0 6px 16px 0">{heads}{legend}</div></td></tr>'
        )

        if _cohort_rows(record):
            rows.append(_section("Who moved the money", _flow_rows(_cohort_rows(record), "archetype", detail=True),
                                 "Net flow by cohort · who supplied the verdict"))
        if _subtype_rows(record):
            moving = [c for c in _subtype_rows(record) if round(c["net_usd"])]
            still = [c for c in _subtype_rows(record) if not round(c["net_usd"])]
            body = _flow_rows(moving, "subtype", detail=False) if moving else ""
            if still:
                names = ", ".join(f'{str(c["subtype"]).replace("_", " ")} {c["n"]}' for c in still)
                body += f'<div class="kz-muted" style="font-size:12px;color:{_MUTED};margin-top:8px">No net flow: {_e(names)}</div>'
            rows.append(_section("Net flow by sub-type", body))

        if record.forced_flows:
            shocks = sorted(record.forced_flows, key=lambda x: x.shock_pct)
            peak = max(max(f.forced_sell_usd, f.forced_buy_usd) for f in shocks) or 1
            mrows = "".join(
                '<tr>'
                f'<td valign="middle" width="56" style="padding:6px 12px 6px 0">{_chip(f"{f.shock_pct:+.0f}%", _SLATE, _SLATE_SOFT)}</td>'
                f'<td valign="middle" width="58%" style="padding:6px 12px 6px 0">{_bar(f.forced_sell_usd / peak, _RED)}'
                + (f'<div style="height:4px;font-size:0;line-height:0">&nbsp;</div>{_bar(f.forced_buy_usd / peak, _GREEN)}' if f.forced_buy_usd else "")
                + '</td>'
                f'<td valign="middle" align="right" class="kz-ink" style="padding:6px 0;font-size:13px;color:{_INK};white-space:nowrap">'
                f'sell <b style="color:{_RED}">{_e(_usd(f.forced_sell_usd))}</b> ({f.n_forced_sellers})<br>'
                f'buy <b style="color:{_GREEN}">{_e(_usd(f.forced_buy_usd))}</b> ({f.n_forced_buyers})</td></tr>'
                for f in shocks
            )
            rows.append(_section("Payoff matrix", f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{mrows}</table>',
                                 "What the crowd's own stops and targets would force at each shock"))

        posts = list(record.payload.get("top_posts") or [])
        if posts:
            cards = "".join(
                f'<div class="kz-soft" style="background:{_SOFT};border-left:3px solid {_FAINT};border-radius:8px;padding:10px 14px;margin:0 0 8px">'
                f'<div class="kz-muted" style="font-size:12px;font-weight:700;color:{_MUTED}">{_e(p["code"])} · round {_e(p["round"])}</div>'
                f'<div class="kz-ink" style="font-size:14px;line-height:1.5;color:{_INK}">“{_e(p["text"])}”</div></div>'
                for p in posts[:3]
            )
            rows.append(_section("What they said", cards))

        if note_ok:
            body = ""
            for label, key in NARRATIVE_SECTIONS:
                if narrative.get(key):
                    body += (f'<div class="kz-ink" style="font-size:15px;font-weight:700;color:{_INK};margin:14px 0 4px">{_e(label)}</div>'
                             f'<div class="kz-ink" style="font-size:15px;line-height:1.6;color:#1e293b">{_e(narrative[key])}</div>')
            if narrative.get("watch_tomorrow"):
                items = "".join(
                    f'<tr><td valign="top" style="padding:6px 10px 6px 0;width:22px">{_chip(str(i), _AMBER, _AMBER_SOFT)}</td>'
                    f'<td class="kz-ink" style="padding:6px 0;font-size:14px;line-height:1.5;color:{_INK}">{_e(c)}</td></tr>'
                    for i, c in enumerate(narrative["watch_tomorrow"], 1)
                )
                body += (f'<div class="kz-ink" style="font-size:15px;font-weight:700;color:{_INK};margin:18px 0 4px">Watch tomorrow</div>'
                         f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{items}</table>')
            body += f'<div class="kz-muted" style="font-size:12px;color:{_MUTED};margin-top:12px">{_e(narrative.get("disclaimer", ""))}</div>'
            rows.append(_section("Analyst note", body, narrative.get("model") or None))
        elif narrative:
            rows.append(_section("Analyst note", f'<div style="font-size:14px">Analyst note unavailable: {_e(narrative.get("fallback_reason", ""))}</div>'))
        else:
            rows.append(_section("Analyst note", '<div style="font-size:14px">No analyst note stored for this day.</div>'))

        details = [
            ("Close", f'{_usd(record.close)} · 24h {m.get("price_change_24h_pct")}% · 7d {m.get("price_change_7d_pct")}% · RSI {m.get("rsi")} · vol {m.get("vol_regime")}'),
            ("Net flow", f"{_usd_signed(record.net_flow_usd)} ({record.flow_ratio * 100:+.2f}% of equity) · gross {_usd(record.gross_flow_usd)} · activity {record.activity_ratio * 100:.2f}%"),
            ("Heads", f"buy/sell/hold {record.heads_buy}/{record.heads_sell}/{record.heads_hold} · herding heads {record.headcount_herding if record.headcount_herding is not None else 'n/a'} · capital {record.capital_herding if record.capital_herding is not None else 'n/a'}"),
            ("Rule check", _rule_check(audit)),
            ("Reflexes", _reflex_line(record)),
            ("Belief", _belief_line(record)),
            ("Crowd equity", _usd(record.crowd_equity_usd)),
            ("Market maker", f"inventory {record.market_maker.inventory_btc:+.4f} BTC · cash {_usd(record.market_maker.cash_usd)} · equity {_usd_signed(record.market_maker.equity_usd)} · fees {_usd(record.market_maker.fee_income_usd)}"),
            ("Calls", f"{record.n_called}/{record.n_personas} · fallbacks {record.n_fallback} · cost ${record.cost_usd:.4f}"),
        ]
        drows = "".join(
            f'<tr><td valign="top" class="kz-muted kz-line" style="padding:7px 14px 7px 0;font-size:13px;color:{_MUTED};white-space:nowrap;border-top:1px solid {_LINE}">{_e(k)}</td>'
            f'<td class="kz-ink kz-line" style="padding:7px 0;font-size:13px;color:{_INK};border-top:1px solid {_LINE}">{_e(v)}</td></tr>'
            for k, v in details
        )
        rows.append(_section("Details", f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{drows}</table>'))

    rows.append(f'<tr><td class="kz-card" style="background:{_CARD};height:14px;border-radius:0 0 14px 14px;font-size:0;line-height:0">&nbsp;</td></tr>')
    links = '<a href="https://kzai.org" style="color:#475569">kzai.org</a>' + (f' · <a href="{_e(url)}" style="color:#475569">run log</a>' if url else "")
    rows.append(
        f'<tr><td class="kz-pad" style="padding:18px 28px 8px;font-size:12px;line-height:1.5;color:{_FAINT}">'
        "Every number above is read from stored rows. For informational purposes only. Not financial advice."
        f"<br>{links}</td></tr>"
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
        f'<table role="presentation" class="kz-wrap" width="640" cellpadding="0" cellspacing="0" style="width:640px;max-width:640px;font-family:{_FONT};color:{_INK}">'
        f'{"".join(rows)}'
        "</table></td></tr></table></body></html>"
    )


def compose_daily_mail(
    day: date,
    symbol: str,
    results: dict[str, str],
    record: CrowdRunRecord | None,
    audit: CrowdRunAudit | None = None,
) -> MailContent:
    """Subject + plain text + HTML for one symbol-day.

    ``record`` is the newest stored crowd run for the day (None when the crowd
    step produced nothing). ``results`` is the runner's step → status map.
    ``audit`` is that run's checklist audit (plan 019 stage 0), printed beside the
    head count; None prints "not computed", never a guess.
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
            f"Close {_usd(record.close)} · 24h {m.get('price_change_24h_pct')}% · 7d {m.get('price_change_7d_pct')}% · "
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
            f"Market maker: inventory {record.market_maker.inventory_btc:+.4f} BTC · cash {_usd(record.market_maker.cash_usd)} · "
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

    html = _render_html(day, symbol, results, record, audit, bad, narrative, note_ok, url, subject)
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
