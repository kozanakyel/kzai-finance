"""The brand theme for every chart (brand v2): paper, ink, KZAI sea and Kirke orange; Mona Sans and IBM Plex Mono.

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

PAPER = "#f7f5f0"
INK = "#111111"
FAINT = "#55504a"
LINE = "#d9d4cb"
TRACK = "#e6e1d8"
SEA = "#23465a"          # KZAI crowd data, first series
TERRACOTTA = "#b8471f"   # the opposite series (Kirke orange, deep tone for paper)
SANS = "Mona Sans"
MONO = "IBM Plex Mono"

# The mono face ships as Medium and SemiBold only; matplotlib asks for "normal" and says so.
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)

_FONTS = Path(__file__).parent / "fonts"
for _font in [*_FONTS.glob("*.ttf"), *_FONTS.glob("*.otf")]:
    font_manager.fontManager.addfont(str(_font))

RC = {
    "font.family": SANS, "font.size": 11.5, "text.color": INK, "axes.labelcolor": FAINT,
    "axes.edgecolor": LINE, "axes.facecolor": "none", "figure.facecolor": "none", "savefig.facecolor": "none",
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "axes.spines.bottom": False,
    "xtick.color": FAINT, "ytick.color": FAINT, "xtick.major.size": 0, "ytick.major.size": 0,
    "xtick.labelsize": 11, "ytick.labelsize": 11, "legend.frameon": False, "legend.fontsize": 11,
    "svg.fonttype": "none", "svg.hashsalt": "kirke", "axes.unicode_minus": False,
}

# Every chart is drawn at the width of the text column (190 mm of an A4 sheet) and saved at
# exactly that size, so a point of chart text is a point on the printed page.
WIDTH_IN = 7.48
SMALL = 10.5


@dataclass(frozen=True)
class ChartImage:
    kind: str
    svg: str
    png: bytes


def new_figure(height_in: float) -> tuple[Figure, plt.Axes]:
    with plt.rc_context(RC):
        figure, axes = plt.subplots(figsize=(WIDTH_IN, height_in), layout="constrained")
        figure.get_layout_engine().set(w_pad=0.02, h_pad=0.02)
    return figure, axes


def legend_below(figure: Figure, entries: list[tuple[object, str]], ncol: int) -> None:
    """A legend under the plot, inside the figure, so the saved size never changes."""
    handles, labels = zip(*entries)
    figure.legend(handles, labels, loc="outside lower left", ncol=ncol, handlelength=1.0, handletextpad=0.5,
                  columnspacing=1.6, borderaxespad=0.1)


def finish(figure: Figure, kind: str) -> ChartImage:
    """Save the figure as a responsive inline SVG and as a PNG on paper colour."""
    with plt.rc_context(RC):
        svg_buffer = io.StringIO()
        figure.savefig(svg_buffer, format="svg", metadata={"Date": None})
        png_buffer = io.BytesIO()
        figure.savefig(png_buffer, format="png", dpi=160, facecolor=PAPER)
    plt.close(figure)
    svg = svg_buffer.getvalue()
    svg = svg[svg.index("<svg"):]
    # Let the page size the chart: keep the viewBox, drop the fixed point size.
    svg = re.sub(r'<svg([^>]*?)\swidth="[^"]*"\sheight="[^"]*"', r'<svg\1', svg, count=1)
    svg = svg.replace("<svg", f'<svg class="chart chart-{kind}" role="img"', 1)
    return ChartImage(kind=kind, svg=svg, png=png_buffer.getvalue())
