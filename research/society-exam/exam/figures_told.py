"""The two figures of Shortcut #131, step 1.  python -m exam.figures_told <result.png> <other direction.png>"""
from __future__ import annotations

import json
import sys

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from exam import data, prompts_told, score_told

CHASING = (0, 3, 7, 10)
SERIES = {"trade": ("Only the trades told", "#257de0"), "feeling": ("Only the feelings told", "#f47230")}


def style() -> None:
    plt.rcParams.update({"font.family": ["Inter", "DejaVu Sans"], "font.size": 13, "text.color": "#191919"})


def other_direction(out: str) -> None:
    """Three careful moments in a chasing past: how much less people buy, by the life they were given."""
    found = json.loads((data.ROOT / "results" / "told_after.json").read_text())
    told_as = {"feeling": "Only the feelings told", "trade": "Only the trades told", "both": "Both told, as in live texts"}
    lives = {"chasing_lives": ("Six lives that were FOMO from the start", "#257de0"), "careful_lives": ("Six careful lives rewritten as chasing", "#b4b4ae")}
    style()
    fig, ax = plt.subplots(figsize=(6, 6.4), dpi=200)
    fig.subplots_adjust(left=0.05, right=0.95, top=0.69, bottom=0.12)
    for row, (kind, name) in enumerate(told_as.items()):
        ax.text(1.2, -row + 0.34, name, fontsize=13, fontweight="bold", va="center")
        for shift, (life, (_, colour)) in zip((0.12, -0.14), lives.items()):
            cell = found[kind][life]
            low, high = (100 * v for v in cell["over_people"])
            ax.hlines(-row + shift, low, high, color=colour, lw=2, alpha=0.45)
            ax.plot(100 * cell["mean"], -row + shift, "o", ms=10, color=colour, mec="white", mew=1.5)
            ax.text(high + 1.5, -row + shift, f"{100 * cell['mean']:.0f}", va="center", fontsize=13)
    ax.axvline(0, color="#8c8c86", lw=1)
    ax.set(xlim=(-9, 75), ylim=(-2.45, 0.55), yticks=[], xticks=(0, 20, 40, 60))
    ax.set_xlabel("Points less buying (line: 95% interval over people)", color="#666666", fontsize=12, labelpad=8)
    ax.grid(axis="x", color="#e6e6e2", lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors="#666666")
    for side in ax.spines.values():
        side.set_visible(False)
    marks = [plt.Line2D([], [], color=colour, marker="o", lw=0, ms=9, label=name) for name, colour in lives.values()]
    fig.legend(handles=marks, loc="upper left", bbox_to_anchor=(0.02, 0.805), frameon=False, handletextpad=0.3, fontsize=12)
    fig.text(0.04, 0.925, "30% caution barely moves real FOMO\nlives when both halves are told", fontsize=17, fontweight="bold", va="center", linespacing=1.25)
    fig.text(0.04, 0.84, "Three of ten chasing moments rewritten as careful. 10 nights.", color="#666666", fontsize=12, va="center")
    fig.savefig(out, facecolor="white")


def main(out: str) -> None:
    people = json.loads((data.ROOT / "results" / "told.json").read_text())["buy_by_person"]
    style()
    fig, ax = plt.subplots(figsize=(6, 6.9), dpi=200)
    fig.subplots_adjust(left=0.11, right=0.96, top=0.79, bottom=0.17)
    for shift, (kind, (name, colour)) in zip((0.09, -0.09), SERIES.items()):
        cells = [100 * np.array([p[f"{kind}/{mix}"] for p in people.values()]) for mix in prompts_told.MIXES]
        mean, x = np.array([c.mean() for c in cells]), np.array(CHASING) + shift
        low, high = np.array([score_told.interval(c) for c in cells]).T
        ax.vlines(x, low.clip(0), high.clip(max=100), color=colour, lw=2, alpha=0.45)
        ax.plot(x, mean, color=colour, lw=2, marker="o", ms=8, mec="white", mew=1.5, label=name)
        for at, value in zip(x, mean):
            up = kind == "trade"
            ax.annotate(f"{value:.0f}%", (at, value), xytext=(-9 if up else 9, 7 if up else -7), textcoords="offset points",
                        ha="right" if up else "left", va="bottom" if up else "top", color="#191919", fontsize=12)
    ax.set(xlim=(-0.9, 10.9), ylim=(-7, 108), xticks=CHASING, yticks=(0, 25, 50, 75, 100))
    ax.set_xticklabels(["0\nall careful", "3\n70/30", "7\n30/70", "10\nall chasing"])
    ax.set_yticklabels([f"{t}%" for t in (0, 25, 50, 75, 100)], color="#666666")
    ax.grid(axis="y", color="#e6e6e2", lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.legend(loc="upper left", frameon=False, bbox_to_anchor=(-0.01, 1.01), handlelength=1.4)
    ax.set_xlabel("Chasing moments among the ten in a person's past", color="#666666", labelpad=8)
    fig.text(0.04, 0.95, "Either half of the past is enough", fontsize=19, fontweight="bold", va="center")
    fig.text(0.04, 0.875, "Share of answers that buy. 12 people, 10 nights, 2 repeats.\nBars: 95% interval over people.", color="#666666", fontsize=12, va="center", linespacing=1.4)
    fig.savefig(out, facecolor="white")


if __name__ == "__main__":
    main(sys.argv[1])
    other_direction(sys.argv[2])
