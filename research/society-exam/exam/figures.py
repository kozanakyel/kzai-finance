"""Figures of the step 1 report: python -m exam.figures <folder>. Reads only results/step1.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from exam.run import OUT

BLUE, ORANGE, GRAY, INK, SOFT, GRID = "#257de0", "#f47230", "#c4c4c4", "#191919", "#666666", "#e6e6e6"
WIDTH = 3.9
plt.rcParams.update({
    "font.family": ["Inter", "DejaVu Sans"], "font.size": 8, "axes.edgecolor": "#bbbbbb", "axes.linewidth": .7,
    "axes.spines.top": False, "axes.spines.right": False, "xtick.color": SOFT, "ytick.color": INK,
    "axes.labelcolor": SOFT, "axes.titlesize": 8.6, "axes.titleweight": "semibold", "axes.titlelocation": "left",
    "xtick.major.size": 0, "ytick.major.size": 0, "text.color": INK, "savefig.dpi": 300,
    "figure.constrained_layout.use": True, "axes.axisbelow": True, "legend.frameon": False, "legend.fontsize": 7.4})


def stacked(ax, rows, labels, colors, smallest=6):
    """Horizontal 100% bars; parts below `smallest` percent stay unlabelled."""
    for y, row in enumerate(reversed(rows)):
        left = 0.0
        for value, color in zip(row, colors):
            ax.barh(y, value, left=left, color=color, height=.62, ec="white", lw=1.2)
            if value >= smallest:
                ax.text(left + value / 2, y, f"{value:.0f}%", ha="center", va="center", fontsize=7.4,
                        color="white" if color == BLUE else INK)
            left += value
    ax.set_yticks(range(len(labels)), list(reversed(labels)))
    ax.set_xlim(0, 100)
    ax.set_xticks([])
    ax.spines[["bottom", "left"]].set_visible(False)


def authors(result, folder):
    orders = result["orders"]
    fig, ax = plt.subplots(figsize=(WIDTH, 1.35))
    names = ("tonight", "own_standing_order", "persona_file_rule")
    stacked(ax, [[orders[n]["share_pct"] for n in names]], [""], (BLUE, GRAY, ORANGE))
    ax.set_title("Dollars traded, by who wrote the order")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (BLUE, GRAY, ORANGE)]
    fig.legend(handles, ["tonight's decision", "own earlier stop/target", "rule in our file"],
               loc="outside lower center", ncol=3, handlelength=1, columnspacing=1, fontsize=7)
    plt.savefig(folder / "authors.png")


def reasons(result, folder):
    found = result["hold_reasons"]
    names = {"schedule": "Own schedule, band\nor running orders", "level": "Waits for a\nprice level",
             "news": "Waits for news\nor a document", "restraint": "Only keeps\nhands off", "leader": "Leader did\nnot move",
             "no_loss_sale": "Will not sell\nat a loss", "no_cash": "No cash"}
    fig, ax = plt.subplots(figsize=(WIDTH, 3.0))
    total = sum(found["reader"].values())
    for y, key in enumerate(reversed(names)):
        for shift, source, color in ((.19, "reader", BLUE), (-.19, "rules_same_notes", GRAY)):
            value = 100 * found[source][key] / total
            ax.barh(y + shift, value, height=.34, color=color)
            ax.text(value + .5, y + shift, f"{value:.0f}%", va="center", fontsize=7)
    ax.set_yticks(range(len(names)), list(reversed(names.values())), fontsize=7.3)
    ax.set_xlim(0, 33)
    ax.set_xticks([])
    ax.spines[["bottom", "left"]].set_visible(False)
    ax.set_title(f"Stated reason in {total} random HOLD notes")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (BLUE, GRAY)]
    fig.legend(handles, ["my reading", "word rules"], loc="outside lower center", ncol=2, handlelength=1)
    plt.savefig(folder / "reasons.png")


def slope(result, folder):
    found, human = result["human"], result["human"]["human"]["slope_active_share"]
    rows = [("Real people\n(eToro, crypto)", human["value"],
             [human["value"] - 1.96 * human["se"], human["value"] + 1.96 * human["se"]], ORANGE),
            ("KZAI people", found["slope"]["value"], found["slope"]["interval"], BLUE),
            ("KZAI without\nwhales", found["slope_without_whales"]["value"], found["slope_without_whales"]["interval"], BLUE)]
    _, ax = plt.subplots(figsize=(WIDTH, 2.1))
    for y, (_, value, (low, high), color) in enumerate(reversed(rows)):
        ax.plot([low, high], [y, y], color=color, lw=2)
        ax.plot(value, y, "o", ms=8, color=color, mec="white")
        ax.text(value, y + .22, f"{value:+.2f}%", ha="center", fontsize=8, fontweight="semibold")
    ax.axvline(0, color="#999999", lw=.8)
    ax.set_yticks(range(3), [r[0] for r in reversed(rows)])
    ax.set_ylim(-.4, 2.6)
    ax.grid(axis="x", color=GRID, lw=.5)
    ax.set_xlabel("Change in coins held when the price rises 1% that day")
    plt.savefig(folder / "slope.png")


def main() -> None:
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    result = json.loads(OUT.read_text())
    for draw in (authors, reasons, slope):
        draw(result, folder)
        plt.close("all")


if __name__ == "__main__":
    main()
