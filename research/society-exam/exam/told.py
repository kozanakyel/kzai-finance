"""Shortcut #131, step 1: character or copied trades? Needs EXAM_DATA; `send` SPENDS MONEY and needs EXAM_ANTHROPIC_KEY.

    python -m exam.told lock <folder>        locks/told.json, once, before the first call
    python -m exam.told send <folder> [again]
    python -m exam.told read <folder>        store finished rounds, print the cost
    python -m exam.told result <folder> <folder of the #114 answers>      results/told.json

<folder> holds texts.json (private) and nights.json (the ten nights frozen for #114).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from exam import batch, data, prompts_told, score_told, settings

LOCK, OUT = data.ROOT / "locks" / "told.json", data.ROOT / "results" / "told.json"
ROUNDS = {f"{kind}-{mix.replace('_', '')}-{repeat}": (kind, mix) for repeat in (1, 2) for kind in prompts_told.KINDS
          for mix in prompts_told.MIXES} | {"both-mostlycareful-1": ("both", "mostly_careful")}
OLD_ROUNDS = ("mostlycareful1", "mostlycareful2", "mostlycareful3", "mostlycareful4")        # the same text, asked in #114
CAP_USD, MISSING_LIMIT = 15.0, 0.05
JUDGES = ("exam/told.py", "exam/prompts_told.py", "exam/score_told.py", "exam/prompts.py")


def nights(folder: Path) -> dict[str, dict]:
    return json.loads((folder / "nights.json").read_text())


def requests_for(folder: Path, name: str) -> dict[str, dict]:
    kind, mix = ROUNDS[name]
    return {f"{night}_{code}_{name}": prompts_told.request(folder, facts, code, kind, mix)
            for night, facts in nights(folder).items() for code in prompts_told.people(folder)}


def content(folder: Path) -> dict:
    days = {night: facts["asset"]["symbol"] for night, facts in nights(folder).items()}
    if set(settings.check()["unused_nights"]) & set(days):
        raise ValueError("a reserved night")
    return {
        "story": "Shortcut #131, step 1",
        "approved": "by the owner on a decision card, 2027-01-01 21:06 UTC; ceiling for all of #131 raised to $15 at 21:06 UTC",
        "nights": days, "people": {code: p["from"] for code, p in prompts_told.people(folder).items()}, "rounds": ROUNDS,
        "added_before_the_lock": "3/7 in both kinds (480 calls), so that the chasing lives are also asked in their own direction",
        "judged_on": "BUY or not",
        "measures": {
            "feeling_poles": "no trade told: chasing buys more often than careful",
            "feeling_second_side": "no trade told: 7/3 buys more often than 10/0",
            "trade_poles": "no feeling told: chasing buys more often than careful", "trade_second_side": "the same at 7/3",
            "weight": "3/7 over 7/3, each kind", "own_direction": "careful lives 7/3 over 10/0, chasing lives 0/10 over 3/7, each kind",
            "feeling_minus_trade_poles": "which half carries more"},
        "seen": "both 95% t intervals, over the 12 people and over the 10 nights, lie above 0; the wider one is printed",
        "reading": "score_told.verdict, from feeling_poles, trade_poles and feeling_second_side only",
        "drift": "the #114 text asked once more; if new minus old has a 95% interval without 0, old answers are not compared with new ones",
        "missing": "no valid action: sent once more; more than 5% missing in one version after that: no reading",
        "reported_without_rule": ["each person", "careful and chasing lives", "nights that rose and fell", "SELL", "answer for tomorrow"],
        "cap_usd": CAP_USD, "expected_usd": 3.6, "cap_rule": "sent only if spent + worst case of everything unread <= cap",
        "texts": hashlib.sha256((folder / "texts.json").read_bytes()).hexdigest(),
        "judges": {name: hashlib.sha256((data.ROOT / name).read_bytes()).hexdigest() for name in JUDGES},
        "requests": {name: settings.digest({k: settings.digest(v) for k, v in requests_for(folder, name).items()}) for name in ROUNDS},
    }


def check(folder: Path) -> None:
    locked, now = json.loads(LOCK.read_text()), json.loads(json.dumps(content(folder)))
    if changed := [key for key in now if now[key] != locked.get(key)]:
        raise ValueError(f"no longer what was locked: {', '.join(changed)}")


def worst(requests: dict[str, dict]) -> float:
    letters = sum(len(r["system"][0]["text"]) + len(r["messages"][0]["content"]) for r in requests.values())
    return 0.45 * letters * batch.PRICE["cache_creation_input_tokens"] + sum(r["max_tokens"] for r in requests.values()) * batch.PRICE["output_tokens"]


def action(row: dict) -> str | None:
    said = (row["answer"] or {}).get("action")
    return said if said in ("BUY", "SELL", "HOLD") else None


def answers(folder: Path) -> dict[str, dict]:
    """id -> row; a second try fills in only where the first gave nothing."""
    found: dict[str, dict] = {}
    for row in sorted(batch.results(folder), key=lambda r: r["round"] == "again"):
        if row["id"] not in found or action(found[row["id"]]) is None:
            found[row["id"]] = row
    return found


def send(folder: Path, again: bool) -> None:
    """All rounds go out together, each shuffled, so that no version is asked earlier than another."""
    check(folder)
    sent = batch.ledger(folder)
    everything = {name: requests_for(folder, name) for name in ROUNDS}
    if again:
        empty = {key for key, row in answers(folder).items() if action(row) is None}
        outgoing = {"again": {k: v for requests in everything.values() for k, v in requests.items() if k in empty}}
    else:
        outgoing = everything
    outgoing = {name: requests for name, requests in outgoing.items() if name not in sent and requests}
    unread = [name for name in sent if name in everything and not (folder / f"results-{name}.jsonl.gz").exists()]
    total = batch.spent(folder) + sum(worst(everything[n]) for n in unread) + sum(map(worst, outgoing.values()))
    if total > CAP_USD:
        raise SystemExit(f"not sent: the worst case ${total:.2f} passes ${CAP_USD}")
    api = batch.client()
    for name, requests in outgoing.items():
        rows = [{"custom_id": k, "params": v} for k, v in requests.items()]
        random.Random(name).shuffle(rows)
        sent[name] = api.messages.batches.create(requests=rows).id
        batch.save(folder, sent)
        print("sent", name, len(rows), sent[name])
    print(f"worst case ${total:.2f}")


def read(folder: Path) -> None:
    api, waiting = batch.client(), 0
    for name, batch_id in batch.ledger(folder).items():
        path = folder / f"results-{name}.jsonl.gz"
        if path.exists():
            continue
        state = api.messages.batches.retrieve(batch_id)
        if state.processing_status != "ended":
            waiting += 1
            continue
        rows = []
        for item in api.messages.batches.results(batch_id):
            row = {"id": item.custom_id, "round": name, "type": item.result.type, "usage": {}, "answer": None}
            if item.result.type == "succeeded":
                message = item.result.message
                text = "".join(b.text for b in message.content if b.type == "text")
                row |= {"usage": message.usage.to_dict(), "stop": message.stop_reason, "model": message.model, "text": text, "answer": batch.answer_of(text)}
            rows.append(row)
        with gzip.open(path, "wt") as fh:
            fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(rows, key=lambda r: r["id"]))
        print(name, len(rows), "valid", sum(action(r) is not None for r in rows))          # no result is shown while rounds are out
    print(f"waiting for {waiting} rounds, spent ${batch.spent(folder):.4f}")


def cube(found: dict[str, dict], codes: list[str], days: list[str], rounds: list[str], what: str = "BUY") -> np.ndarray:
    """people x nights x repeats: 1 for `what`, 0 for another valid action, nan for nothing."""
    out = np.full((len(codes), len(days), len(rounds)), np.nan)
    for i, code in enumerate(codes):
        for j, day in enumerate(days):
            for k, name in enumerate(rounds):
                row = found.get(f"{day}_{code}_{name}")
                if row and action(row):
                    out[i, j, k] = action(row) == what
    return out


def summary(folder: Path, old: Path) -> dict:
    found, people, days = answers(folder), prompts_told.people(folder), list(nights(folder))
    codes, cells = list(people), dict.fromkeys(ROUNDS.values())
    of = {cell: [name for name, c in ROUNDS.items() if c == cell] for cell in cells}
    buy = {cell: cube(found, codes, days, names) for cell, names in of.items()}
    sell = {cell: cube(found, codes, days, names, "SELL") for cell, names in of.items()}
    label = lambda cell: "/".join(cell)
    missing = {label(cell): float(np.isnan(c).mean()) for cell, c in buy.items()}
    if max(missing.values()) > MISSING_LIMIT:
        raise ValueError(f"more than 5% missing: {missing}")
    careful = np.array([p["side"] == "careful" for p in people.values()])
    rose = np.array([facts["market"]["price_change_24h_pct"] > 0 for facts in nights(folder).values()])
    scores = score_told.measures(buy, careful)
    before = cube({row["id"]: row for row in batch.results(old)}, codes, days, list(OLD_ROUNDS))
    drift = score_told.judged(score_told.gap(buy["both", "mostly_careful"], before))
    drift["same"] = all(low <= 0 <= high for low, high in (drift["over_people"], drift["over_nights"]))
    share = lambda table, where: {label(cell): float(np.nanmean(where(c))) for cell, c in table.items()}
    return {
        "verdict": score_told.verdict({name: m["seen"] for name, m in scores.items()}), "measures": scores, "drift": drift,
        "missing": missing, "cost_usd": batch.spent(folder), "answers": len(found),
        "buy": share(buy, lambda c: c), "sell": share(sell, lambda c: c),
        "buy_from_careful_lives": share(buy, lambda c: c[careful]), "buy_from_chasing_lives": share(buy, lambda c: c[~careful]),
        "buy_nights_rose": share(buy, lambda c: c[:, rose]), "buy_nights_fell": share(buy, lambda c: c[:, ~rose]),
        "buy_by_person": {code: {label(cell): float(np.nanmean(c[i])) for cell, c in buy.items()} for i, code in enumerate(codes)},
        "tomorrow": {label(cell): dict(Counter(str(batch.said(r["answer"])) for k, r in found.items() if k.split("_")[2] in names)) for cell, names in of.items()},
    }


def main() -> None:
    command, folder = sys.argv[1], Path(sys.argv[2])
    if command == "lock":
        if LOCK.exists():
            raise SystemExit("already locked")
        LOCK.write_text(json.dumps(content(folder), indent=1, ensure_ascii=False) + "\n")
    elif command == "send":
        send(folder, sys.argv[3:] == ["again"])
    elif command == "read":
        read(folder)
    elif command == "result":
        check(folder)
        OUT.write_text(json.dumps(summary(folder, Path(sys.argv[3])), indent=1, ensure_ascii=False) + "\n")
        print(OUT.read_text())
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
