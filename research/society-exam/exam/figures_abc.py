"""Figures of the combined report on Pilots A to E: python -m exam.figures_abc <folder>. Reads only results/*.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from exam import data
from exam.figures import BLUE, GRAY, GRID, ORANGE, SOFT, WIDTH, plt, stacked

COLORS = (BLUE, GRAY, ORANGE)
GROUPS = {"panic_seller": "Panic sellers", "fomo_trader": "FOMO traders", "whale_accumulator": "Whales", "speculator": "Speculators",
          "methodical_investor": "Methodical", "cautious_investor": "Cautious"}


def read(name: str) -> dict:
    return json.loads((data.ROOT / "results" / f"{name}.json").read_text())


def legend(fig, names, colors=COLORS):
    fig.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in colors], names, loc="outside lower center", ncol=3, handlelength=1)


def shares(table: dict) -> list[float]:
    return [100 * table[a] for a in ("BUY", "HOLD", "SELL")]


def effects(folder: Path) -> None:
    """What each change does to buy, hold or sell, on one scale."""
    a, b, c, d, e = (read(name) for name in ("pilot_a_after", "pilot_b", "pilot_c", "pilot_d", "pilot_e"))
    rows = [("Life story taken away", a["action_story_effect"]), ("Leader's posts taken away*", c["leader"]),
            ("Ready-made habits taken out", d["action"]["role"]), ("Diary taken away", c["diary"]), ("Everyone's posts taken away", c["posts"]), ("True stop status shown", b["true_stop"]),
            ("Scorecard taken away", b["without_rule"]["scorecard_on_action"]), ("Chosen orders taken out**", e["action"]["edit_effect"]), ("Loss erased", c["loss"]),
            ("Softer question on tomorrow", b["without_rule"]["optional_on_action"])]
    _, ax = plt.subplots(figsize=(WIDTH, 2.8))
    ax.axvline(0, color="#999999", lw=.8)
    for y, (_, found) in enumerate(reversed(rows)):
        color = BLUE if found["low"] > 0 else "#8a8a8a"
        ax.plot([100 * found["low"], 100 * found["high"]], [y, y], color=color, lw=2.2, solid_capstyle="round")
        ax.plot(100 * found["mean"], y, "o", ms=6, color=color, mec="white", mew=1)
        ax.text(100 * found["high"] + 1.5, y, f"{100 * found['mean']:.0f}".replace("-0", "0"), va="center", fontsize=7.8)
    ax.set_yticks(range(len(rows)), [name for name, _ in reversed(rows)])
    ax.set_xlim(-7, 46)
    ax.grid(axis="x", color=GRID, lw=.6)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("points beyond repeat noise")
    ax.set_title("Buy, hold or sell: what moves it")
    plt.savefig(folder / "effects.png")


def story(folder: Path) -> None:
    a, after = read("pilot_a"), read("pilot_a_after")
    said = [("up", "flat"), ("unsure",), ("down",)]
    total = {k: {q: a["answers"][f"{k}1"][q] + a["answers"][f"{k}2"][q] for q in ("up", "flat", "unsure", "down")} for k in ("story", "blank")}
    rows = [[100 * sum(total[k][q] for q in qs) / sum(total[k].values()) for qs in said] for k in ("story", "blank")]
    fig, ax = plt.subplots(figsize=(WIDTH, 1.35))
    stacked(ax, rows, ["With the story", "Without"], COLORS)
    ax.set_title("What they expect for tomorrow")
    legend(fig, ["flat or up", "unsure", "down"])
    plt.savefig(folder / "story_answers.png")
    fig, ax = plt.subplots(figsize=(WIDTH, 2.6))
    table = after["action_by_group"]
    stacked(ax, [shares(table[g]) for g in GROUPS] + [shares(table["no_story"])], [*GROUPS.values(), "No story"], COLORS)
    ax.axhline(.5, color="#999999", lw=.8)
    ax.set_title("Same wallet, same news: what they did")
    legend(fig, ["bought", "held", "sold"])
    plt.savefig(folder / "story_actions.png")


def shown(folder: Path) -> None:
    s = read("pilot_b")["shifts"]
    said = [("up", "flat"), ("unsure", "not_my_horizon"), ("down",)]
    rows = [[100 * sum(s[cell]["answer"][q][which] for q in qs) for qs in said]
            for cell, which in (("nocard", "today"), ("nocard", "cell"), ("optional", "cell"))]
    fig, ax = plt.subplots(figsize=(WIDTH, 1.75))
    stacked(ax, rows, ["Today's setup", "No scorecard", "Softer question"], COLORS)
    ax.set_title("What they expect for tomorrow")
    legend(fig, ["flat or up", "unsure", "down"])
    plt.savefig(folder / "shown.png")


def leader(folder: Path) -> None:
    split = read("pilot_c_after")["leader"]
    fig, ax = plt.subplots(figsize=(WIDTH, 1.8))
    for x, key in enumerate(("leader_bought", "leader_did_not")):
        for shift, cell, color in ((-.2, "buy_with_post", BLUE), (.2, "buy_without_post", GRAY)):
            value = 100 * split[key][cell]
            ax.bar(x + shift, value, width=.36, color=color)
            ax.text(x + shift, value + 1.2, f"{value:.0f}%", ha="center", fontsize=8)
    ax.set_xticks([0, 1], [f"{split[k]['nights']} nights {what}" for k, what in
                           (("leader_bought", "FOMO-03 bought"), ("leader_did_not", "FOMO-03 did not buy"))])
    ax.set_yticks([])
    ax.set_ylim(0, 54)
    ax.spines["left"].set_visible(False)
    ax.set_title("Followers who bought that night")
    legend(fig, ["saw FOMO-03's posts", "posts taken away"], (BLUE, GRAY))
    plt.savefig(folder / "leader.png")


def side_by_side(path: Path, tables: list[tuple[str, dict, dict]]) -> None:
    """Two panels of actions per archetype; each table is (title, per archetype, no story)."""
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.7), sharey=True)
    for ax, (name, groups, blank) in zip(axes, tables):
        rows = [shares(groups[g]) for g in GROUPS] + [shares(blank)]
        stacked(ax, rows, [*GROUPS.values(), "No story"], COLORS, smallest=16)
        ax.axhline(.5, color="#999999", lw=.8)
        ax.set_title(name, color=SOFT)
    legend(fig, ["bought", "held", "sold"])
    plt.savefig(path)


def models(folder: Path) -> None:
    two = read("pilot_c")["second_model"]
    side_by_side(folder / "models.png", [(name, two[key]["by_group"], two[key]["no_story"])
                                         for key, name in (("haiku", "Haiku"), ("deepseek", "DeepSeek"))])


def role(folder: Path) -> None:
    groups, blank = read("pilot_d")["by_group"], read("pilot_a_after")["action_by_group"]["no_story"]
    side_by_side(folder / "role.png", [("Full life", groups["story"], blank), ("Habits and labels out", groups["life"], blank)])


def selective(folder: Path) -> None:
    groups, blank = read("pilot_e")["by_group"], read("pilot_a_after")["action_by_group"]["no_story"]
    side_by_side(folder / "selective.png", [("Full life", groups["story"], blank), ("Chosen orders out", groups["edit"], blank)])


def within(folder: Path) -> None:
    """Two people of one group against one person asked twice."""
    table = read("within_groups")["action"]
    rows = [("All groups", "all"), *((GROUPS[g], g) for g in GROUPS)]
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.7), sharey=True)
    for ax, (name, key) in zip(axes, (("Full life", "full_life"), ("Habits and labels out", "habits_out"))):
        cells = [table[key][g] for _, g in rows] + [table["no_story"]["all"]]
        for y, c in enumerate(reversed(cells)):
            ax.plot([100 * c["self"], 100 * c["others"]], [y, y], color=GRID, lw=3, solid_capstyle="round", zorder=1)
            ax.plot(100 * c["self"], y, "o", ms=8.5, color=ORANGE, mec="white", mew=.8, zorder=2)
            ax.plot(100 * c["others"], y, "o", ms=6, color=BLUE, mec="white", mew=.8, zorder=3)
        ax.set_yticks(range(len(cells)), [f"{n} ({c['people']})" for n, c in zip([*(r[0] for r in rows), "No story"], cells)][::-1])
        ax.axhline(.5, color="#999999", lw=.8)
        ax.set_xlim(-4, 74)
        ax.grid(axis="x", color=GRID, lw=.6)
        ax.spines["left"].set_visible(False)
        ax.set_title(name, color=SOFT)
    fig.legend([plt.Line2D([], [], marker="o", ls="", color=c) for c in (BLUE, ORANGE)],
               ["two people of one group", "one person asked twice"], loc="outside lower center", ncol=2, handlelength=1)
    plt.savefig(folder / "within.png")


def main() -> None:
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for draw in (effects, story, shown, leader, models, role, within, selective):
        draw(folder)
        plt.close("all")


if __name__ == "__main__":
    main()
