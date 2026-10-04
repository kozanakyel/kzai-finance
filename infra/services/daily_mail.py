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
from core.domain.crowd import CrowdRunAudit, CrowdRunRecord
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

    # ── html (same content, light styling, everything escaped) ───────────────
    e = _html.escape
    verdict_color = {"bullish": "#1e8e4e", "bearish": "#c0392b"}.get(record.verdict if record else "", "#6b7280")
    parts: list[str] = [
        '<div style="font-family:Segoe UI,Helvetica,Arial,sans-serif;max-width:680px;margin:0 auto;color:#1f2937;line-height:1.45">',
        f'<h2 style="margin:0 0 4px">KZAI Finance · {e(symbol)} · {e(str(day))}</h2>',
        '<p style="margin:0 0 12px;color:#6b7280;font-size:13px">Steps: '
        + ", ".join(f"{e(k.split(':')[-1])}=<b>{e(v)}</b>" for k, v in results.items())
        + (f' · <a href="{e(url)}">run log</a>' if url else "")
        + "</p>",
    ]
    if bad or record is None:
        parts.append(
            '<p style="padding:10px 12px;background:#fdecea;border-left:4px solid #c0392b;border-radius:4px">'
            "<b>Something failed.</b> " + e(", ".join(bad) if bad else "No crowd run was stored for this day.") + "</p>"
        )
    if record is not None:
        m = record.payload.get("market") or {}
        parts.append(
            f'<div style="margin:8px 0 12px;padding:10px 14px;background:#f9fafb;border-left:4px solid {verdict_color};border-radius:4px">'
            f'<div style="font-size:22px"><b style="color:{verdict_color}">{e(record.verdict.upper())}</b> '
            f'<span style="font-size:15px;color:#374151">· {e(_verdict_line(record))}</span></div>'
            f'<div style="color:#6b7280;font-size:13px;margin-top:2px">{e(record.mode)} · '
            f'trap side {e(record.trap_side.replace("_", " "))}</div></div>'
        )
        rows = [
            ("Close", f"{_usd(record.close)} · 24h {m.get('price_change_24h_pct')}% · 7d {m.get('price_change_7d_pct')}% · RSI {m.get('rsi')} · vol {m.get('vol_regime')}"),
            ("Net flow", f"{_usd_signed(record.net_flow_usd)} ({record.flow_ratio * 100:+.2f}% of equity) · gross {_usd(record.gross_flow_usd)} · activity {record.activity_ratio * 100:.2f}%"),
            ("Heads", f"buy/sell/hold {record.heads_buy}/{record.heads_sell}/{record.heads_hold} · herding heads {record.headcount_herding if record.headcount_herding is not None else 'n/a'} · capital {record.capital_herding if record.capital_herding is not None else 'n/a'}"),
            ("Rule check", _rule_check(audit)),
            ("Reflexes", _reflex_line(record)),
            ("Belief", _belief_line(record)),
            ("Said", _posts_line(record)),
            ("Crowd equity", _usd(record.crowd_equity_usd)),
            ("Market maker", f"inventory {record.market_maker.inventory_btc:+.4f} BTC · cash {_usd(record.market_maker.cash_usd)} · equity {_usd_signed(record.market_maker.equity_usd)} · fees {_usd(record.market_maker.fee_income_usd)}"),
            ("Calls", f"{record.n_called}/{record.n_personas} · fallbacks {record.n_fallback} · cost ${record.cost_usd:.4f}"),
        ]
        parts.append('<table style="border-collapse:collapse;font-size:14px;width:100%">')
        for k, v in rows:
            parts.append(
                f'<tr><td style="padding:4px 8px 4px 0;color:#6b7280;white-space:nowrap;vertical-align:top">{e(k)}</td>'
                f'<td style="padding:4px 0">{e(v)}</td></tr>'
            )
        parts.append("</table>")
        if record.forced_flows:
            parts.append('<p style="margin:12px 0 4px;color:#6b7280;font-size:13px">Payoff matrix</p>')
            parts.append('<table style="border-collapse:collapse;font-size:13px">'
                         '<tr style="color:#6b7280"><td style="padding:2px 10px 2px 0">shock</td><td style="padding:2px 10px">forced sell</td><td style="padding:2px 10px">forced buy</td></tr>')
            for f in sorted(record.forced_flows, key=lambda x: x.shock_pct):
                parts.append(
                    f'<tr><td style="padding:2px 10px 2px 0">{f.shock_pct:+.0f}%</td>'
                    f'<td style="padding:2px 10px">{_usd(f.forced_sell_usd)} ({f.n_forced_sellers})</td>'
                    f'<td style="padding:2px 10px">{_usd(f.forced_buy_usd)} ({f.n_forced_buyers})</td></tr>'
                )
            parts.append("</table>")
        if _cohort_rows(record):
            parts.append('<p style="margin:12px 0 4px;color:#6b7280;font-size:13px">Net flow by cohort · who supplied the verdict</p>')
            parts.append('<table style="border-collapse:collapse;font-size:13px;width:100%">'
                         '<tr style="color:#6b7280"><td style="padding:2px 10px 2px 0">cohort</td><td style="padding:2px 10px">buy/sell/hold</td>'
                         '<td style="padding:2px 10px;text-align:right">buy</td><td style="padding:2px 10px;text-align:right">sell</td>'
                         '<td style="padding:2px 0 2px 10px;text-align:right">net</td></tr>')
            for c in _cohort_rows(record):
                net_color = "#1e8e4e" if c["net_usd"] > 0 else "#c0392b" if c["net_usd"] < 0 else "#6b7280"
                parts.append(
                    f'<tr><td style="padding:2px 10px 2px 0">{e(c["archetype"])} <span style="color:#9ca3af">n {c["n"]}</span></td>'
                    f'<td style="padding:2px 10px">{c["buys"]}/{c["sells"]}/{c["holds"]}</td>'
                    f'<td style="padding:2px 10px;text-align:right">{_usd(c["buy_usd"])}</td>'
                    f'<td style="padding:2px 10px;text-align:right">{_usd(c["sell_usd"])}</td>'
                    f'<td style="padding:2px 0 2px 10px;text-align:right;color:{net_color}"><b>{_usd_signed(c["net_usd"])}</b></td></tr>'
                )
            parts.append("</table>")
        if _subtype_rows(record):
            parts.append('<p style="margin:12px 0 4px;color:#6b7280;font-size:13px">Net flow by sub-type</p>')
            parts.append('<table style="border-collapse:collapse;font-size:13px;width:100%">'
                         '<tr style="color:#6b7280"><td style="padding:2px 10px 2px 0">sub-type</td><td style="padding:2px 10px">buy/sell/hold</td>'
                         '<td style="padding:2px 0 2px 10px;text-align:right">net</td></tr>')
            for c in _subtype_rows(record):
                net_color = "#1e8e4e" if c["net_usd"] > 0 else "#c0392b" if c["net_usd"] < 0 else "#6b7280"
                parts.append(
                    f'<tr><td style="padding:2px 10px 2px 0">{e(str(c["subtype"]).replace("_", " "))} <span style="color:#9ca3af">n {c["n"]}</span></td>'
                    f'<td style="padding:2px 10px">{c["buys"]}/{c["sells"]}/{c["holds"]}</td>'
                    f'<td style="padding:2px 0 2px 10px;text-align:right;color:{net_color}"><b>{_usd_signed(c["net_usd"])}</b></td></tr>'
                )
            parts.append("</table>")
        parts.append('<hr style="border:0;border-top:1px solid #e5e7eb;margin:16px 0">')
        if note_ok:
            parts.append(f'<p style="margin:0 0 6px;color:#6b7280;font-size:13px">Analyst note · {e(narrative.get("model", ""))}</p>')
            head = 'style="margin:14px 0 3px;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:#6b7280"'
            for label, key in NARRATIVE_SECTIONS:
                if narrative.get(key):
                    parts.append(f'<p {head}><b>{e(label)}</b></p>'
                                 f'<p style="margin:0;font-size:15px;line-height:1.55">{e(narrative[key])}</p>')
            if narrative.get("watch_tomorrow"):
                parts.append(f'<p {head}><b>Watch tomorrow</b></p><ul style="margin:0 0 10px;padding-left:20px;font-size:15px;line-height:1.55">')
                parts += [f'<li style="margin:0 0 4px">{e(c)}</li>' for c in narrative["watch_tomorrow"]]
                parts.append("</ul>")
            parts.append(f'<p style="color:#6b7280;font-size:12px">{e(narrative.get("disclaimer", ""))}</p>')
        elif narrative:
            parts.append(f"<p>Analyst note unavailable: {e(narrative.get('fallback_reason', ''))}</p>")
        else:
            parts.append("<p>No analyst note stored for this day.</p>")
        if record.warnings:
            parts.append('<p style="margin:8px 0 4px;color:#b45309"><b>Warnings</b></p><ul style="margin:0;padding-left:20px;color:#b45309">')
            parts += [f"<li>{e(w)}</li>" for w in record.warnings]
            parts.append("</ul>")
    parts.append('<p style="margin-top:18px;color:#9ca3af;font-size:12px">Every number above is read from stored rows. '
                 "For informational purposes only. Not financial advice.</p></div>")
    return MailContent(subject=subject, text=text, html="".join(parts), kind=kind)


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
