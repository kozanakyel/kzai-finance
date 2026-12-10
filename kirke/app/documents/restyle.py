"""Give a stored issue page the current look (brand v2) without building it again.

A published page is one self-contained HTML file: the stylesheet, the seal and the charts are inline.
This swaps those three for today's (``assets/page.css``, ``assets/kirke-seal.svg`` and the chart palette
of ``app/charts/theme.py``), leaves every word and number as it was, prints the PDF again and redraws
the three page pictures for the home page.

    python -m app.documents.restyle weekly/4            # writes the files under ./restyled/weekly/4
    python -m app.documents.restyle weekly/4 --put      # also stores them in the bucket

Without ``--put`` nothing is stored: the files are written next to you to be looked at first.
"""
from __future__ import annotations

import argparse
import asyncio
import re
from pathlib import Path

from app.documents.pages import page_images
from app.documents.pdf import page_count, print_pdf
from app.documents.render import _assets
from app.infra.storage.base import report_storage

# The chart palette before brand v2, and what each colour is now (see app/charts/theme.py).
CHART_COLOURS = {
    "#f7f0e2": "#f7f5f0",
    "#17120e": "#111111",
    "#6b5f53": "#55504a",
    "#d8cdb8": "#d9d4cb",
    "#e4d9c3": "#e6e1d8",
    "#1a6f9e": "#23465a",
    "#c2552b": "#b8471f",
}
FONTS = ("https://fonts.googleapis.com/css2?family=Oswald:wght@200;300&family=Mona+Sans:wdth,wght@75..125,400..600"
         "&family=IBM+Plex+Mono:wght@400;500;600&display=swap")

_STYLE = re.compile(r"<style>/\* The page of every publication.*?</style>", re.S)
_SEAL = re.compile(r'(<div class="brand">)<svg\b.*?</svg>', re.S)
_FONTS = re.compile(r'<link rel="stylesheet" href="https://fonts\.googleapis\.com/css2\?[^"]*">')
_CHART = re.compile(r'<svg class="chart\b.*?</svg>', re.S)


def restyle(html: str) -> str:
    css, seal = _assets()
    out, n = _STYLE.subn(lambda _: f"<style>{css}</style>", html, count=1)
    if n != 1:
        raise ValueError("the page has no publication stylesheet to replace")
    out, n = _SEAL.subn(lambda m: m.group(1) + seal, out, count=1)
    if n != 1:
        raise ValueError("the page has no seal in its masthead")
    out = _FONTS.sub(f'<link rel="stylesheet" href="{FONTS}">', out, count=1)
    out = out.replace('<meta name="theme-color" content="#a8441f">', '<meta name="theme-color" content="#0a0a0a">')

    def chart(match: re.Match) -> str:
        svg = match.group(0)
        for old, new in CHART_COLOURS.items():
            svg = re.sub(old, new, svg, flags=re.I)
        return svg.replace("'Inter'", "'Mona Sans'").replace("Inter,", "'Mona Sans',").replace('font-family="Inter"', 'font-family="Mona Sans"')

    return _CHART.sub(chart, out)


async def run(prefix: str, put: bool) -> dict:
    prefix = prefix.strip("/")
    store = report_storage()
    html = restyle((await store.get(f"{prefix}/index.html")).decode("utf-8"))
    pdf = await print_pdf(html)
    pictures = page_images(pdf)
    out = Path("restyled") / prefix
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    (out / "report.pdf").write_bytes(pdf)
    for number, data in enumerate(pictures, 1):
        (out / f"page-{number}.jpg").write_bytes(data)
    stored = []
    if put:
        await store.put(f"{prefix}/index.html", html.encode("utf-8"), "text/html; charset=utf-8")
        await store.put(f"{prefix}/report.pdf", pdf, "application/pdf")
        for number, data in enumerate(pictures, 1):
            await store.put(f"{prefix}/page-{number}.jpg", data, "image/jpeg")
        stored = [f"{prefix}/index.html", f"{prefix}/report.pdf", *(f"{prefix}/page-{n}.jpg" for n in range(1, len(pictures) + 1))]
    return {"folder": str(out), "pages": page_count(pdf), "stored": stored}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("prefix", help="the issue's folder in the bucket, e.g. weekly/4")
    parser.add_argument("--put", action="store_true", help="store the restyled files in the bucket")
    args = parser.parse_args()
    print(asyncio.run(run(args.prefix, args.put)))


if __name__ == "__main__":
    main()
