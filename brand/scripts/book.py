"""Write brand/book/brand-book.html, the brand book (v2), from the tokens and brand/dist.

The colour, type and file pages are generated, so the book cannot drift from the tokens.
Open the file in a browser; it reads its pictures from ../dist.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

BRAND = Path(__file__).resolve().parents[1]
T = json.loads((BRAND / "tokens" / "tokens.json").read_text())
C = {k: v["value"] for k, v in T["colour"].items()}

CSS = """
:root{--g:#0A0A0A;--p:#141414;--b:#F2E9D8;--d:rgba(242,233,216,.62);--h:rgba(242,233,216,.16);--k:#E2623A;--z:#7FB2CC;--t:#E8A93B}
*{box-sizing:border-box}body{margin:0;background:var(--g);color:var(--b);font-family:'Mona Sans',system-ui,sans-serif;font-size:17px;line-height:1.6}
main{max-width:1180px;margin:0 auto;padding:72px 40px 120px}
h1,h2{font-family:Oswald,sans-serif;font-weight:200;letter-spacing:-.02em;margin:0}
h1{font-size:clamp(56px,9vw,120px);line-height:.95}h2{font-size:56px;line-height:1;margin-bottom:24px}
h3{font-family:'Mona Sans',sans-serif;font-stretch:75%;font-weight:600;font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:var(--d);margin:0 0 10px}
section{border-top:1px solid var(--h);padding:64px 0}p{margin:0 0 14px;max-width:760px}.dim{color:var(--d)}
.lab{font-family:'Mona Sans',sans-serif;font-stretch:75%;font-weight:500;font-size:13px;letter-spacing:.14em;text-transform:uppercase}
.mono{font-family:'IBM Plex Mono',monospace;font-size:13px}
.grid{display:grid;gap:24px}.g3{grid-template-columns:repeat(3,minmax(0,1fr))}.g4{grid-template-columns:repeat(4,minmax(0,1fr))}.g2{grid-template-columns:repeat(2,minmax(0,1fr))}
@media(max-width:800px){.g3,.g4,.g2{grid-template-columns:1fr}}
.card{border:1px solid var(--h);padding:20px}.sw{height:96px;margin-bottom:12px;border:1px solid var(--h)}
img{display:block;max-width:100%}.light{background:#F4F1EA;color:#111;padding:20px}
nav a{color:var(--d);text-decoration:none;margin-right:18px}nav a:hover{color:var(--b)}
table{border-collapse:collapse;width:100%}td,th{border-top:1px solid var(--h);padding:10px 12px 10px 0;text-align:left;vertical-align:top}th{font-weight:500;color:var(--d)}
"""

BRANDS = [
    ("kzai", "KZAI", "The research lab. From individual decisions to collective behaviour: a simulated society of 38 investors with memory, habits and wallets, and its daily record.", "#7FB2CC", "the ship's crew"),
    ("kirke", "Kirke", "The research publication. Real markets. Simulated investors. Behavioural finance. Its letter is Kirke Weekly, a behavioural finance research letter.", "#E2623A", "Circe with the cup"),
    ("tiresias", "Tiresias", "The seer. The planned research desk; the logo is ready, the product is not.", "#E8A93B", "the old seer with his staff"),
]


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def family() -> str:
    cards = "".join(
        f'<div class="card"><img src="../dist/{k}/medallion.svg" alt="{n} medallion" style="width:100%;max-width:320px;margin:0 auto 20px">'
        f'<div class="lab" style="color:{c}">{n}</div><p class="dim" style="margin-top:8px">{esc(d)}</p>'
        f'<p class="mono dim">Drawing: {esc(f)}. Colour: {c}.</p></div>'
        for k, n, d, c, f in BRANDS
    )
    return (f'<section id="family"><h2>One family</h2><p>Three names from the Odyssey, one system. Every page stands on the same black, '
            f'is written in the same bone ink and the same three typefaces, and each brand owns exactly one colour. KZAI is the record, Kirke is the letter, '
            f'Tiresias is the seer. Kirke is “a letter from KZAI”.</p><div class="grid g3">{cards}</div></section>')


def marks() -> str:
    rows = "".join(
        f'<div class="card"><div class="lab" style="color:{c}">{n}</div><div style="display:flex;align-items:center;gap:20px;margin-top:16px">'
        f'<img src="../dist/{k}/medallion.svg" style="width:128px" alt=""><img src="../dist/{k}/mark.svg" style="width:64px" alt="">'
        f'<img src="../dist/{k}/icon-32.png" style="width:32px;image-rendering:auto" alt=""><img src="../dist/{k}/icon-16.png" style="width:16px" alt=""></div></div>'
        for k, n, _, c, _ in BRANDS
    )
    return (f'<section id="marks"><h2>Marks</h2><p>Each mark is one drawing in two renderings. From {T["mark"]["halftone_min_px"]} px up it is the '
            f'<b>halftone medallion</b>: the drawing as bone dots on the black disc, with a faint ring. Below that it is the <b>flat mark</b>: the same drawing, '
            f'solid, in the brand’s colour on the black disc. Favicons, app icons under 64 px and small avatars are always flat. Nothing else is a logo: no monogram, no closed eye, no “Tondo K”.</p>'
            f'<div class="grid g3">{rows}</div>'
            f'<h3 style="margin-top:40px">On light grounds</h3><div class="light grid g3">'
            + "".join(f'<img src="../dist/{k}/medallion-onlight.svg" style="width:160px" alt="">' for k, *_ in BRANDS)
            + '</div><p class="dim" style="margin-top:14px">On daylight or paper the medallion drops its disc and prints in ink dots; the flat mark keeps its black disc.</p></section>')


def words() -> str:
    lock = "".join(f'<img src="../dist/{k}/lockup-night.svg" alt="{n} lockup" style="height:72px;margin:0 0 24px">' for k, n, *_ in BRANDS)
    return (f'<section id="wordmarks"><h2>Wordmarks</h2><p>Oswald Light in capitals, tracked +0.22 em, outlined so no font is needed. '
            f'Marcellus and tracked Fraunces are retired. The lockup puts the medallion to the left of the word, its height equal to the medallion’s, '
            f'with clear space of one cap height all round.</p>{lock}</section>')


def colour() -> str:
    sw = "".join(
        f'<div><div class="sw" style="background:{v["value"]}"></div><div class="lab">{esc(k)}</div><div class="mono dim">{v["value"]}</div>'
        f'<p class="dim" style="font-size:14px">{esc(v["use"])}</p></div>'
        for k, v in T["colour"].items()
    )
    acc = "".join(
        f'<div><div style="display:flex"><div class="sw" style="flex:1;background:{v["night"]}"></div><div class="sw" style="flex:1;background:{v["light"]}"></div></div>'
        f'<div class="lab">{k}</div><div class="mono dim">night {v["night"]} · light {v["light"]}</div></div>'
        for k, v in T["accent"].items()
    )
    arch = "".join(
        f'<tr><td>{k.replace("_", " ")}</td><td class="mono">{v["glyph"]}</td><td><span style="color:{v["night"]}">■</span> <span class="mono">{v["night"]}</span></td>'
        f'<td><span style="color:{v["light"]};background:#F4F1EA;padding:0 4px">■</span> <span class="mono">{v["light"]}</span></td></tr>'
        for k, v in T["archetype"].items() if not k.startswith("$")
    )
    return (f'<section id="colour"><h2>Colour</h2><p>Black and bone carry everything. Each brand adds one colour, a brighter tone for black grounds and a deeper one for light grounds. '
            f'Cream, olive, clay and the old dark sea leave the brand.</p><div class="grid g4">{sw}</div>'
            f'<h3 style="margin-top:40px">One colour per brand</h3><div class="grid g3">{acc}</div>'
            f'<h3 style="margin-top:40px">KZAI data colours</h3><p class="dim">{esc(T["archetype"]["$use"])}</p>'
            f'<table><tr><th>temperament</th><th>glyph</th><th>on black</th><th>on light</th></tr>{arch}</table></section>')


def typeface() -> str:
    return ('<section id="type"><h2>Type</h2><div class="grid g3">'
            '<div><div style="font-family:Oswald;font-weight:200;font-size:72px;line-height:1">Oswald</div><p class="dim">Display: headlines, wordmarks, big numbers. Weights 200 and 300. Large and light; never bold.</p></div>'
            '<div><div style="font-size:56px;line-height:1.1;font-weight:500">Mona Sans</div><p class="dim">Text and interface, 400 to 600. Labels in its condensed width (75%), capitals, tracked.</p></div>'
            '<div><div class="mono" style="font-size:44px;line-height:1.2">Plex Mono</div><p class="dim">Dates, sources, labels on charts, data. Already in use; it stays.</p></div>'
            '</div><p style="margin-top:24px">Retired: Fraunces, Inter, Marcellus, Caveat. All three faces are under the SIL Open Font License and load from Fontsource or Google Fonts.</p></section>')


def pages() -> str:
    return ('<section id="pages"><h2>Where it lives</h2><table>'
            '<tr><th>Surface</th><th>Ground</th><th>Header and footer</th><th>Accent</th></tr>'
            '<tr><td>kirkeai.org</td><td>black</td><td>black, hairline below</td><td>Kirke #E2623A</td></tr>'
            '<tr><td>kzai.org</td><td>daylight #F4F1EA</td><td>black (different from the body)</td><td>KZAI sea #23465A on light, #7FB2CC on black</td></tr>'
            '<tr><td>Kirke Weekly, web issue page</td><td>black</td><td>black masthead, Kirke-orange rule</td><td>Kirke; crowd numbers in KZAI sea</td></tr>'
            '<tr><td>Kirke Weekly, PDF</td><td>paper #F7F5F0</td><td>black masthead with the halftone Circe</td><td>Kirke deep #B8471F; crowd in sea #23465A</td></tr>'
            '<tr><td>X avatars, share cards</td><td>black</td><td>n/a</td><td>the brand’s one colour, once</td></tr>'
            '</table></section>')


def diagrams() -> str:
    return ('<section id="diagrams"><h2>Diagrams and motion</h2><p>Hairlines (1 px, bone at 16% on black, ink on light), outlined boxes, labels in Plex Mono. '
            'No glow, no gradients, no fake depth. One accent marks the point the text is about.</p>'
            '<p>Motion only where it carries data. The KZAI crowd ring moves because the day moves: posts to the feed, messages between people, evening groups, then the trades. '
            'Everything else is still. Reduced-motion settings stop it.</p></section>')


def files() -> str:
    rows = "".join(
        f'<tr><td class="mono">{p.relative_to(BRAND / "dist")}</td><td class="mono dim">{p.stat().st_size // 1024 or 1} KB</td></tr>'
        for p in sorted((BRAND / "dist").rglob("*")) if p.is_file()
    )
    return (f'<section id="files"><h2>Files</h2><p>All generated by <span class="mono">brand/scripts/build.py</span> from the masters and the tokens. '
            f'Change the tokens or a master, run the script, commit the result. <span class="mono">--sync</span> copies the files the sites and the desk use.</p>'
            f'<table>{rows}</table></section>')


def decisions() -> str:
    items = [
        "Kirke stays black (direction A, “Oracle”): Oswald, Mona Sans, halftone Circe.",
        "KZAI becomes daylight: light body, black header and footer, so header and body are never the same colour.",
        "Tiresias is the old seer with his staff at every size; the closed eye, serpents and monogram concepts were dropped.",
        "The Kirke Weekly issue page is black on the web and printed on paper as a PDF; one template, two themes.",
        "The brand book is this HTML file only; there is no PDF of it.",
        "Every mark was restyled from the same drawings: halftone medallions, flat small marks, Oswald wordmarks.",
    ]
    return ('<section id="decisions"><h2>Decisions, December 2026</h2><ol>' + "".join(f"<li><p>{esc(i)}</p></li>" for i in items) + "</ol></section>")


def build() -> Path:
    body = (
        '<main><nav class="lab"><a href="#family">Family</a><a href="#marks">Marks</a><a href="#wordmarks">Wordmarks</a><a href="#colour">Colour</a>'
        '<a href="#type">Type</a><a href="#pages">Where it lives</a><a href="#diagrams">Diagrams</a><a href="#files">Files</a><a href="#decisions">Decisions</a></nav>'
        '<header style="padding:64px 0"><div class="lab" style="color:var(--k)">Brand book · v2 · December 2026</div>'
        '<h1>KZAI · Kirke · Tiresias</h1><p class="dim" style="margin-top:20px;font-size:20px">One black, one ink, three typefaces, one colour each.</p></header>'
        + family() + marks() + words() + colour() + typeface() + pages() + diagrams() + files() + decisions() + "</main>"
    )
    doc = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
           '<title>Brand book v2 · KZAI · Kirke · Tiresias</title><link rel="icon" href="../dist/kirke/mark.svg">'
           '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Oswald:wght@200;300&family=Mona+Sans:wdth,wght@75..125,400..600&family=IBM+Plex+Mono:wght@400;500&display=swap">'
           f'<style>{CSS}</style></head><body>{body}</body></html>\n')
    out = BRAND / "book" / "brand-book.html"
    out.write_text(doc)
    return out


if __name__ == "__main__":
    print(build())
