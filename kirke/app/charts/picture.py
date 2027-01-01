"""Pictures the letter's agent designs: any chart Vega-Lite can describe, and the one it cannot, a flow.

The catalogue (``app/charts/registry.py``) draws fixed kinds. The weekly letter needs a picture shaped by
the week's finding, so the agent writes the chart as a specification and code draws it:

    - the numbers come only from filed evidence rows; a spec that carries its own values is refused
    - colours are names from Kirke's palette ($crowd, $market, $ink, $dim, $line), never hex codes
    - every picture is drawn three times from one spec: narrow and wide for the black page, wide for paper
    - the PNG (for the mail, and for the agent's one look at it) comes from the narrow or the wide drawing

Drawing is done by vl-convert (Vega-Lite in a library, no browser, no network).
"""
from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import vl_convert as vlc

Ground = Literal["night", "paper"]
NARROW, WIDE = 340, 640          # the width of the text column on a phone and on the page, in CSS pixels
VERSION = "v6.4"
SANS = "Mona-Sans"               # the family name inside the font files; the page's web font is "Mona Sans"
MAX_MARKS = 1500

PALETTE: dict[str, dict[str, str]] = {
    "night": {"$ink": "#f2e9d8", "$dim": "#b9b1a3", "$line": "#35312b", "$crowd": "#3d9bcb", "$market": "#e2623a",
              "$mute": "#6d675e", "$ground": "#0a0a0a"},
    "paper": {"$ink": "#111111", "$dim": "#55504a", "$line": "#d9d4cb", "$crowd": "#2b6f94", "$market": "#b8471f",
              "$mute": "#8d867b", "$ground": "#f7f5f0"},
}
_TOKEN = re.compile(r"\$(?:ink|dim|line|crowd|market|mute|ground)\b")
_COLOUR_KEYS = {"color", "fill", "stroke", "background"}
_HEX = re.compile(r"^#[0-9a-fA-F]{3,8}$")
_MARKS = ("layer", "vconcat", "hconcat", "concat", "facet", "repeat", "mark")

vlc.register_font_directory(str(Path(__file__).parent / "fonts"))


@dataclass(frozen=True)
class Picture:
    narrow: str          # SVG, for a phone
    wide: str            # SVG, for the page
    paper: str           # SVG, for the PDF
    png_narrow: bytes
    png_mail: bytes


def _walk(value: Any):
    if isinstance(value, dict):
        for k, v in value.items():
            yield k, v
            yield from _walk(v)
    elif isinstance(value, list):
        for v in value:
            yield from _walk(v)


def spec_problems(spec: dict[str, Any], tables: dict[str, list[dict[str, Any]]]) -> list[str]:
    """What is wrong with a spec before it is drawn, in words the agent can act on."""
    problems: list[str] = []
    if not isinstance(spec, dict) or not any(k in spec for k in _MARKS):
        return ["spec must be a Vega-Lite spec with a mark, layer, vconcat, hconcat or facet"]
    known = {c for rows in tables.values() for c in (rows[0] if rows else {})}
    made = {str(v) for k, v in _walk(spec) if k == "as" and isinstance(v, str)}
    made |= {str(x) for k, v in _walk(spec) if k in ("as", "fold") and isinstance(v, list) for x in v}
    for k, v in _walk(spec):
        if k == "data" and (not isinstance(v, dict) or set(v) - {"name"}):
            problems.append('data may only name a filed table: {"name": "E12"}; the numbers never go into the spec')
        elif k == "data" and v.get("name") not in tables:
            problems.append(f"data names {v.get('name')!r}; the tables given are {', '.join(tables)}")
        elif k in ("url", "values") and k == "url":
            problems.append("no urls in a spec")
        elif k == "field" and isinstance(v, str) and v not in known and v not in made and v not in ("key", "value"):
            problems.append(f"field {v!r} is not a column of {', '.join(tables)} (columns: {', '.join(sorted(known))})")
        elif k in _COLOUR_KEYS and isinstance(v, str) and _HEX.match(v):
            problems.append(f"{k} {v}: use the palette names $crowd, $market, $ink, $dim, $mute, $line")
        elif k == "range" and isinstance(v, list) and any(isinstance(x, str) and _HEX.match(x) for x in v):
            problems.append("a colour range uses the palette names, not hex codes")
        elif k in ("width", "title") and k == "width" and isinstance(v, (int, float)) and v > 60:
            problems.append("leave width out: the page sets it")
    return list(dict.fromkeys(problems))


def _theme(ground: Ground) -> dict[str, Any]:
    c = PALETTE[ground]
    text = {"font": SANS, "fontSize": 13}
    return {
        "background": "transparent", "font": SANS, "padding": 2,
        "view": {"stroke": None},
        "axis": {"labelFont": SANS, "labelFontSize": 13, "labelColor": c["$dim"], "titleFont": SANS, "titleFontSize": 13,
                 "titleFontWeight": "normal", "titleColor": c["$dim"], "gridColor": c["$line"], "domain": False, "ticks": False,
                 "labelPadding": 6, "labelLimit": 150},
        "axisX": {"grid": False},
        "legend": {"labelFont": SANS, "labelFontSize": 13, "labelColor": c["$ink"], "title": None, "orient": "bottom",
                   "symbolType": "square", "symbolStrokeWidth": 0, "columns": 2, "labelLimit": 260},
        "header": {"labelFont": SANS, "labelFontSize": 13, "labelColor": c["$ink"], "labelFontWeight": "bold", "title": None,
                   "labelAnchor": "start", "labelLimit": 300},
        "title": {"font": SANS, "fontSize": 14, "color": c["$ink"], "anchor": "start", "fontWeight": "bold"},
        "text": {**text, "color": c["$ink"]}, "bar": {"color": c["$crowd"]}, "line": {"color": c["$ink"], "strokeWidth": 2},
        "point": {"color": c["$crowd"], "filled": True, "size": 70}, "circle": {"color": c["$crowd"], "opacity": 1},
        "square": {"color": c["$crowd"], "opacity": 1}, "rule": {"color": c["$dim"]}, "tick": {"color": c["$crowd"]},
        "area": {"color": c["$crowd"]}, "rect": {"color": c["$crowd"]},
        "range": {"category": [c["$crowd"], c["$market"], c["$dim"], c["$mute"]],
                  "ramp": [c["$ground"], c["$market"]], "heatmap": [c["$ground"], c["$market"]],
                  "diverging": [c["$market"], c["$line"], c["$crowd"]]},
    }


def _ink(value: Any, ground: Ground) -> Any:
    """Palette names -> the ground's colours, anywhere in the spec (also inside expressions)."""
    if isinstance(value, str):
        return _TOKEN.sub(lambda m: PALETTE[ground][m.group(0)], value)
    if isinstance(value, dict):
        return {k: _ink(v, ground) for k, v in value.items()}
    if isinstance(value, list):
        return [_ink(v, ground) for v in value]
    return value


def _sized(spec: dict[str, Any], width: int, *, inner: bool = False) -> dict[str, Any]:
    """Give every view its width. Side-by-side views stack on a phone."""
    spec = dict(spec)
    if "hconcat" in spec:
        views = spec.pop("hconcat")
        if width <= NARROW or len(views) > 3:
            return {**spec, "vconcat": [_sized(v, width, inner=True) for v in views]}
        each = (width - 24 * (len(views) - 1)) // len(views)
        return {**spec, "hconcat": [_sized(v, each, inner=True) for v in views]}
    if "vconcat" in spec:
        return {**spec, "vconcat": [_sized(v, width, inner=True) for v in spec["vconcat"]]}
    if "facet" in spec and "spec" in spec:
        columns = 1 if width <= NARROW else min(int(spec.get("columns") or 2), 3)
        if isinstance(spec["facet"], dict) and ("row" in spec["facet"] or "column" in spec["facet"]):
            return {**spec, "spec": _sized(spec["spec"], width, inner=True)}
        return {**spec, "columns": columns, "spec": _sized(spec["spec"], (width - 24 * (columns - 1)) // columns, inner=True)}
    channel = (spec.get("encoding") or {})
    if inner or "row" in channel or "facet" in channel:
        spec["width"] = max(120, width - 76)       # room for the y labels, the same in every stacked view
    else:
        spec["width"] = width
        spec["autosize"] = {"type": "fit-x", "contains": "padding"}
    return spec


def _svg(spec: dict[str, Any], tables: dict[str, list[dict[str, Any]]], width: int, ground: Ground) -> str:
    full = _sized(_ink(spec, ground), width)
    full.setdefault("data", {"name": next(iter(tables))})
    full["datasets"] = tables
    full["config"] = _theme(ground)
    svg = vlc.vegalite_to_svg(json.dumps(full, default=str), vl_version=VERSION)
    return svg


def _responsive(svg: str, css: str) -> str:
    """Keep the drawing's own size as its largest: a narrow chart is never blown up."""
    size = re.search(r'<svg[^>]*?\swidth="([\d.]+)"[^>]*?\sheight="([\d.]+)"', svg)
    svg = re.sub(r'(<svg[^>]*?)\swidth="[^"]*"([^>]*?)\sheight="[^"]*"', r"\1\2", svg, count=1)
    svg = svg.replace(SANS, "Mona Sans")
    limit = f' style="max-width:{float(size.group(1)):.0f}px"' if size else ""
    return svg.replace("<svg", f'<svg class="{css}"{limit} role="img"', 1)


def draw(spec: dict[str, Any], tables: dict[str, list[dict[str, Any]]]) -> Picture:
    """Draw a checked spec over filed tables. Raises ValueError with Vega's words when it cannot."""
    try:
        narrow, wide = _svg(spec, tables, NARROW, "night"), _svg(spec, tables, WIDE, "night")
        paper = _svg(spec, tables, WIDE, "paper")
    except ValueError as exc:
        raise ValueError(f"Vega-Lite could not draw it: {str(exc)[:400]}") from exc
    return _picture(narrow, wide, paper)


def _picture(narrow: str, wide: str, paper: str) -> Picture:
    marks = narrow.count("<path") + narrow.count("<text")
    if marks > MAX_MARKS:
        raise ValueError(f"the picture has {marks} marks; aggregate the rows (at most {MAX_MARKS})")
    return Picture(narrow=_responsive(narrow, "narrow"), wide=_responsive(wide, "wide"), paper=_responsive(paper, "paper"),
                   png_narrow=vlc.svg_to_png(_on_ground(narrow, "night"), scale=1.5),
                   png_mail=vlc.svg_to_png(_on_ground(narrow, "night"), scale=3))


def _on_ground(svg: str, ground: Ground) -> str:
    """The drawing on its own ground with a margin, for a PNG that must stand alone."""
    size = re.search(r'<svg[^>]*?\swidth="([\d.]+)"[^>]*?\sheight="([\d.]+)"', svg)
    w, h = (float(size.group(1)), float(size.group(2))) if size else (WIDE, 400.0)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w + 24:.0f}" height="{h + 24:.0f}">'
            f'<rect width="100%" height="100%" fill="{PALETTE[ground]["$ground"]}"/><g transform="translate(12,12)">{svg}</g></svg>')


# ---- the flow: who moved whom -------------------------------------------------------------------------------

def _money(value: float) -> str:
    return f"${value:,.0f}"


def _text(x: float, y: float, words: str, anchor: str, size: int, colour: str, *, weight: int = 400) -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-family="{SANS}" font-size="{size}" '
            f'font-weight="{weight}" fill="{colour}">{html.escape(words)}</text>')


def _stack(totals: dict[str, float], scale: float, top: float, least: float, gap: float) -> dict[str, tuple[float, float]]:
    """Where each bar starts and how tall it is; every bar keeps room for its two lines of label."""
    out, y = {}, top
    for name, total in totals.items():
        h = max(total * scale, 3)
        out[name] = (y, h)
        y += max(h, least) + gap
    return out


def _flow_svg(rows: list[dict[str, Any]], left: str, right: str, width: int, ground: Ground) -> str:
    c = PALETTE[ground]
    outs: dict[str, float] = {}
    ins: dict[str, float] = {}
    own: dict[str, float] = {}
    for r in rows:
        s, t, v = str(r["source"]), str(r["target"]), float(r["value"] or 0)
        outs[s], ins[t] = outs.get(s, 0) + v, ins.get(t, 0) + v
        if r.get("source_own") is not None:
            own[s] = float(r["source_own"])
    outs = dict(sorted(outs.items(), key=lambda kv: -kv[1]))
    ins = dict(sorted(ins.items(), key=lambda kv: -kv[1]))
    total = sum(outs.values()) or 1
    scale = 300 / total
    label = min(150.0, width * 0.32)
    x0, x1 = label, width - label
    sources, targets = _stack(outs, scale, 34, 40, 14), _stack(ins, scale, 34, 40, 14)
    shift = (sum(max(h, 40) + 14 for _, h in targets.values()) - sum(max(h, 40) + 14 for _, h in sources.values())) / 2
    if shift > 0:
        sources = {k: (y + shift, h) for k, (y, h) in sources.items()}
    parts = [_text(0, 13, left, "start", 13, c["$dim"]), _text(width, 13, right, "end", 13, c["$dim"])]
    from_y, to_y = {k: y for k, (y, _) in sources.items()}, {k: y for k, (y, _) in targets.items()}
    order_s, order_t = list(outs), list(ins)
    for r in sorted(rows, key=lambda r: (order_s.index(str(r["source"])), order_t.index(str(r["target"])))):
        s, t, h = str(r["source"]), str(r["target"]), float(r["value"] or 0) * scale
        y, yy, mid = from_y[s], to_y[t], (x0 + x1) / 2
        shade = 0.95 if order_s.index(s) % 2 == 0 else 0.6
        parts.append(f'<path d="M{x0:.1f} {y:.1f}C{mid:.1f} {y:.1f} {mid:.1f} {yy:.1f} {x1:.1f} {yy:.1f}V{yy + h:.1f}'
                     f'C{mid:.1f} {yy + h:.1f} {mid:.1f} {y + h:.1f} {x0:.1f} {y + h:.1f}Z" fill="{c["$crowd"]}" opacity="{shade}"/>')
        from_y[s], to_y[t] = y + h, yy + h
    for name, (y, h) in sources.items():
        parts.append(f'<rect x="{x0 - 6:.1f}" y="{y:.1f}" width="6" height="{h:.1f}" fill="{c["$ink"]}"/>')
        parts.append(_text(0, y + 12, name, "start", 14, c["$ink"]))
        parts.append(_text(0, y + 32, _money(own.get(name, outs[name])), "start", 17, c["$market"] if own else c["$ink"], weight=600))
    for name, (y, h) in targets.items():
        parts.append(f'<rect x="{x1:.1f}" y="{y:.1f}" width="6" height="{h:.1f}" fill="{c["$ink"]}"/>')
        parts.append(_text(width, y + 12, name, "end", 14, c["$ink"]))
        parts.append(_text(width, y + 32, _money(ins[name]), "end", 17, c["$ink"], weight=600))
    bottom = max(y + max(h, 40) for y, h in [*sources.values(), *targets.values()]) + 4
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{bottom:.0f}" viewBox="0 0 {width} {bottom:.0f}">'
            + "".join(parts) + "</svg>")


def draw_flow(rows: list[dict[str, Any]], left: str, right: str) -> Picture:
    """Ribbons from sources to targets, as thick as their dollars. Columns: source, target, value, and
    optionally source_own (what the source itself did, printed beside its name instead of the ribbon's total)."""
    if not rows or not {"source", "target", "value"} <= set(rows[0]):
        raise ValueError("a flow needs the columns source, target and value")
    if len(rows) > 24 or len({r["source"] for r in rows}) > 6 or len({r["target"] for r in rows}) > 8:
        raise ValueError("a flow shows at most 6 sources, 8 targets and 24 ribbons; group the small ones as 'Others' in SQL")
    if any((r["value"] or 0) <= 0 for r in rows):
        raise ValueError("every value of a flow must be positive")
    return _picture(_flow_svg(rows, left, right, NARROW, "night"), _flow_svg(rows, left, right, WIDE, "night"),
                    _flow_svg(rows, left, right, WIDE, "paper"))
