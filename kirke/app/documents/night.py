"""Single-column close letter with an optional editorial opening. Only aggregate facts leave the desk."""
from __future__ import annotations

from datetime import date
from typing import Any

from app.documents import daily_mail as dm

Market = tuple[str, dict[str, Any] | None, list[dict[str, Any]], str | None]
_ICONS = {"BTC": ("₿", "#ed9114", "Bitcoin"), "ETH": ("♦", "#6377d6", "Ethereum"),
          "STRK": ("✦", "#55408a", "Starknet")}


def _badge(label: str) -> str:
    bg, fg = {"bullish": ("#cbf4eb", "#056b59"), "bearish": ("#ffe4dc", "#a42e1c")}.get(
        label, ("#e7ecf4", "#45556d"))
    return (f'<span style="font:bold 11px Arial;background:{bg};color:{fg};padding:5px 7px;'
            f'border-radius:5px">{dm._e(label.upper())}</span>')


def _pair(left: str, right: str) -> str:
    return dm._row_table(f'<td>{left}</td><td align="right">{right}</td>')


def _reading(raw: dict) -> str:
    run = raw["run"]
    buys, sells = run["heads_buy"], run["heads_sell"]
    groups = dm._groups(raw)
    buyers = [t for t, people in groups.items() if any(p["did"] == "bought" for p in people)]
    if buys and len(buyers) == 1:
        return f"Only {dm.label(buyers[0])} bought. " + ("Nobody sold." if not sells else f"{sells} sold.")
    up = sum(p.get("outlook_tomorrow") == "up" for p in raw["people"])
    if 0 < up < buys and dm._outlook(raw["people"]):
        return f"{buys} bought today. Only {up} expected a rise tomorrow."
    return f"{buys} bought and {sells} sold. Net flow was {run['flow_ratio']:+.2%} of crowd equity."


def compose(day: date, markets: list[Market], *, opening: tuple[str, str] | None = None) -> dict[str, str]:
    ready = [(s.removesuffix("USDT"), r["run"]) for s, r, _, _ in markets if r]
    count = f"{len(ready)}/{len(markets)} markets completed"
    subject = f"KZAI Daily · {day} · {count}"
    title = "No verified closes"
    if ready:
        leader, run = max(ready, key=lambda item: abs(item[1]["flow_ratio"]))
        title = (f"{leader} led net {'buying' if run['flow_ratio'] > 0 else 'selling'}"
                 if run["flow_ratio"] else "Net flow was flat")
    notes = []
    for ticker, close in ready:
        buys, sells = close["heads_buy"], close["heads_sell"]
        if not sells:
            notes.append(f"{ticker} had {buys} buyers and no sellers.")
        elif sells > buys:
            notes.append(f"Sellers outnumbered buyers in {ticker} ({sells} to {buys}).")
        else:
            notes.append(f"In {ticker}, {buys} bought and {sells} sold.")
    note = " ".join(notes)
    if opening:
        title, note = opening
    if len(ready) != len(markets):
        note += " Some closes are unavailable."
    top = _pair('<b style="letter-spacing:3px">KZAI</b> <i style="color:#afbed2"> / Kirke</i>', dm._long_day(day))
    top += ('<div style="margin-top:23px;color:#65dfc6;letter-spacing:1.6px;font:bold 11px Arial">KIRKE’S NIGHT NOTE</div>'
            f'<div style="font:30px/1.15 Georgia,serif;margin:12px 0">{dm._e(title)}</div>'
            f'<div style="color:#d3deed;font:15px/1.6 Arial">{dm._e(note)}</div>')
    cards, details = [], []
    plain = [subject, title, note]
    for symbol, raw, history, reason in markets:
        code = symbol.removesuffix("USDT")
        glyph, color, name = _ICONS.get(code, ("●", "#48617e", code))
        icon = (f'<span style="display:inline-block;text-align:center;width:27px;background:{color};color:white;'
                f'border-radius:50%;font:bold 19px/27px Arial">{glyph}</span>&nbsp; ')
        verdict = raw["run"]["verdict"] if raw else "missing"
        flow = "—"
        if raw:
            ratio = raw["run"]["flow_ratio"]
            shade = "#ff9b85" if ratio < 0 else "#67e2ca"
            flow = f'<b style="color:{shade}">{ratio:+.2%}</b>'
        top += '<div style="border-top:1px solid #304159;margin-top:12px;padding-top:11px">' + dm._row_table(
            f'<td>{icon}<b>{dm._e(code)}</b></td><td align="right">{flow}</td>'
            f'<td width="34%" align="right">{_badge(verdict)}</td>') + '</div>'
        if not raw:
            plain.append(f"{symbol}: {reason}")
            cards.append(dm._band(name, dm._e(reason)))
            continue
        run = raw["run"]
        reading = _reading(raw)
        text = dm.compose_daily_mail(day, raw, history, symbol=symbol)["text"]
        plain.extend([reading, text.removesuffix(dm._FOOT).rstrip()])
        counts = [run[f"heads_{key}"] for key in ("buy", "sell", "hold")]
        bar = dm._row_table("".join(dm._cell(100 * n / sum(counts), c) for n, c in
                                   zip(counts, (dm._BUY, dm._SELL, dm._HOLD)) if n))
        labels = dm._row_table(f'<td>{counts[0]} bought</td><td align="center">{counts[1]} sold</td>'
                               f'<td align="right">{counts[2]} held</td>')
        facts = dict(dm.facts(raw))
        orders = facts.pop("Orders")
        outlook = facts.pop("Tomorrow's outlook", "No responses")
        strip = dm._strip(day, raw, history)
        card = (_pair(f'{icon}<b style="font-size:20px">{dm._e(name)}</b>', _badge(verdict))
                + f'<p>{dm._e(reading)}</p>{bar}<div style="margin:7px 0 12px">{labels}</div>'
                + f'<b>Orders</b> · {dm._e(orders)}'
                + '<div class="kz-band" style="background:#eef3f9;padding:12px;border-radius:8px;margin:14px 0">'
                + f'<b>Tomorrow’s outlook</b><br>{dm._e(outlook)}</div>'
                + f'<small>LAST {len(strip)} CLOSES</small>{dm._strip_html(strip)}')
        cards.append(f'<tr><td style="padding-top:12px"><div class="kz-card kz-ink kz-pad" style="background:white;'
                     f'padding:20px;border-radius:14px;font:14px/1.55 Arial;color:#253751">{card}</div></td></tr>')
        groups = dm._groups(raw)
        rows = [("Flow", dm._verdict_line(run)), ("Heads", dm._heads(run)), *facts.items()]
        for role, people in groups.items():
            bought = sum(p["did"] == "bought" for p in people)
            sold = sum(p["did"] == "sold" for p in people)
            asleep = sum(p["did"] == "asleep" for p in people)
            rows.append((dm.label(role), f"{bought} bought · {sold} sold · {len(people)-bought-sold} held ({asleep} asleep)"))
        details.append(dm._band(f"{name} · Details", dm._facts_html(rows)))
    header = ('<tr><td class="kz-pad" style="padding:22px;background:#0b1526;color:white;border-top:4px solid #35d5b6;'
              f'font:14px Arial">{top}<p style="font-size:12px;color:#c4d4ea">Net flow / crowd equity · {count}</p></td></tr>')
    footer = ("AI-assisted night note. Figures computed from KZAI’s API. The crowd and wallets are simulated. "
              "Not financial advice.") if opening else dm._FOOT
    plain.append(footer)
    html = dm._page(subject, note, header, "".join(cards + details), footer=footer)
    return {"subject": subject, "html": html, "text": "\n\n".join(plain), "kind": "night"}
