"""The brand theme for every chart: bone paper, ink, sea blue and terracotta; Inter and IBM Plex Mono.

A figure is drawn once and saved twice: SVG for the web page and the PDF (text stays text, so
it prints sharp) and PNG for mail, where clients do not show vector images reliably.
"""
from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

from matplotlib import font_manager  # noqa: E402
from matplotlib import pyplot as plt  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

PAPER = "#f7f0e2"
INK = "#17120e"
FAINT = "#6b5f53"
LINE = "#d8cdb8"
TRACK = "#e4d9c3"
SEA = "#1a6f9e"          # KZAI crowd data, first series
TERRACOTTA = "#c2552b"   # the opposite series
SANS = "Inter"
MONO = "IBM Plex Mono"

# The mono face ships as Medium and SemiBold only; matplotlib asks for "normal" and says so.
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)

_FONTS = Path(__file__).parent / "fonts"
for _font in _FONTS.glob("*.ttf"):
    font_manager.fontManager.addfont(str(_font))

RC = {
    "font.family": SANS, "font.size": 8.5, "text.color": INK, "axes.labelcolor": FAINT,
    "axes.edgecolor": LINE, "axes.facecolor": "none", "figure.facecolor": "none", "savefig.facecolor": "none",
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "axes.spines.bottom": False,
    "xtick.color": FAINT, "ytick.color": FAINT, "xtick.major.size": 0, "ytick.major.size": 0,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.frameon": False, "legend.fontsize": 8,
    "svg.fonttype": "none", "svg.hashsalt": "kirke", "axes.unicode_minus": False,
}

# Page charts span the text column of an A4 page (170 mm).
WIDTH_IN = 6.7


@dataclass(frozen=True)
class ChartImage:
    kind: str
    svg: str
    png: bytes


def new_figure(height_in: float) -> tuple[Figure, plt.Axes]:
    with plt.rc_context(RC):
        figure, axes = plt.subplots(figsize=(WIDTH_IN, height_in))
    return figure, axes


def finish(figure: Figure, kind: str) -> ChartImage:
    """Save the figure as a responsive inline SVG and as a PNG on paper colour."""
    with plt.rc_context(RC):
        svg_buffer = io.StringIO()
        figure.savefig(svg_buffer, format="svg", bbox_inches="tight", pad_inches=0.02, metadata={"Date": None})
        png_buffer = io.BytesIO()
        figure.savefig(png_buffer, format="png", dpi=200, bbox_inches="tight", pad_inches=0.08, facecolor=PAPER)
    plt.close(figure)
    svg = svg_buffer.getvalue()
    svg = svg[svg.index("<svg"):]
    # Let the page size the chart: keep the viewBox, drop the fixed point size.
    svg = re.sub(r'<svg([^>]*?)\swidth="[^"]*"\sheight="[^"]*"', r'<svg\1', svg, count=1)
    svg = svg.replace("<svg", f'<svg class="chart chart-{kind}" role="img"', 1)
    return ChartImage(kind=kind, svg=svg, png=png_buffer.getvalue())
