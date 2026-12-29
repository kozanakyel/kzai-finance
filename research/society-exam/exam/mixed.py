"""The mixed-profile pilot (Shortcut #114). Needs EXAM_DATA; `send` SPENDS MONEY and needs EXAM_ANTHROPIC_KEY.

    python -m exam.mixed nights <folder> <prompts-23-27-dec.json.gz>    freeze the ten nights, once
    python -m exam.mixed lock <folder>                                  locks/mixed.json, once, before the first call
    python -m exam.mixed send <folder> <round> [<round> ...]
    python -m exam.mixed read <folder>                                  store finished rounds, print the cost
    python -m exam.mixed result <folder>                                results/mixed.json
"""
from __future__ import annotations

import gzip
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from exam import batch, data, prompts_mixed, score_mixed, settings

LOCK, OUT = data.ROOT / "locks" / "mixed.json", data.ROOT / "results" / "mixed.json"
NIGHTS = {"2026-12-06": "BTCUSDT", "2026-12-12": "BTCUSDT", "2026-12-19": "BTCUSDT", "2026-12-24": "STRKUSDT", "2026-12-25": "ETHUSDT",
          "2026-12-10": "BTCUSDT", "2026-12-14": "BTCUSDT", "2026-12-20": "BTCUSDT", "2026-12-23": "ETHUSDT", "2026-12-27": "STRKUSDT"}
STEP_1 = {"careful1": "careful", "chasing1": "chasing", "careful2": "careful", "chasing2": "chasing"}
STEP_2 = {**{f"mostlycareful{i}": "mostly_careful" for i in (1, 2, 3, 4)}, **{f"mostlychasing{i}": "mostly_chasing" for i in (1, 2)}}
ROUNDS = {**STEP_1, **STEP_2}
CAP_USD, MISSING_LIMIT = 3.0, 0.05
JUDGES = ("exam/mixed.py", "exam/prompts_mixed.py", "exam/score_mixed.py", "exam/prompts.py", "texts/mixed_profiles.json")


def freeze_nights(folder: Path, recent: Path) -> None:
    path = folder / "nights.json"
    if path.exists():
        raise SystemExit("already frozen")
    shown = list(data.shown_prompts().values())
    with gzip.open(recent, "rt") as fh:
        shown += [json.loads(p) for p in json.load(fh).values()]
    facts = {}
    for night, symbol in NIGHTS.items():
        mine = [p for p in shown if (p["market"]["date"], p["asset"]["symbol"]) == (night, symbol)]
        if len({json.dumps([p[k] for k in ("asset", "market", "sentiment")], sort_keys=True) for p in mine}) != 1:
            raise ValueError(f"{night}: no prompts, or people saw different markets")
        pages: dict[str, str] = {}
        for prompt in mine:
            for section, text in (prompt["my_pages"] or {}).items():
                pages[section] = max(pages.get(section, ""), text, key=len)          # the longest version is the full one
        facts[night] = {**{k: mine[0][k] for k in ("asset", "market", "sentiment")}, "my_pages": dict(sorted(pages.items()))}
    path.write_text(json.dumps(facts, indent=1, ensure_ascii=False))


def requests_for(folder: Path, name: str) -> dict[str, dict]:
    facts = json.loads((folder / "nights.json").read_text())
    return {f"{night}_{code}_{name}": prompts_mixed.request(facts[night], code, ROUNDS[name]) for night in NIGHTS for code in prompts_mixed.people()}


def content(folder: Path) -> dict:
    reserved = set(settings.check()["unused_nights"])
    if reserved & set(NIGHTS):
        raise ValueError("a reserved night")
    return {
        "story": "Shortcut #114", "approved": "by the owner on a decision card, 2026-12-29 12:36 UTC: run it, cap $3",
        "nights": NIGHTS, "people": {code: p["from"] for code, p in prompts_mixed.people().items()}, "rounds": ROUNDS,
        "judged_on": "BUY or not",
        "measures": {
            "poles": "chasing buys more often than careful", "second_side": "mostly_careful buys more often than careful",
            "main_side": "chasing buys more often than mostly_careful",
            "tied_to_the_night": "mostly_careful: answers of one person differ more between nights than on the same night; 0 for a coin",
            "weight": "mostly_chasing buys more often than mostly_careful"},
        "seen": "both 95% t intervals, over the 12 people and over the 10 nights, lie above 0; the wider one is printed",
        "reading": "score_mixed.verdict, first line that fits; step 2 is sent only when `poles` is seen",
        "missing": "no valid action: sent once more at the end of the step; more than 5% missing in one mix after that: no reading",
        "reported_without_rule": ["each person", "nights that rose and nights that fell", "lives that were careful and lives that chased", "SELL", "answer for tomorrow"],
        "cap_usd": CAP_USD, "cap_rule": "a round goes out only if spent + worst case of everything unread + worst case of the round <= cap",
        "judges": {name: hashlib.sha256((data.ROOT / name).read_bytes()).hexdigest() for name in JUDGES},
        "requests": {name: {k: settings.digest(v) for k, v in requests_for(folder, name).items()} for name in ROUNDS},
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
    for row in sorted(batch.results(folder), key=lambda r: r["round"].startswith("again")):
        if row["id"] not in found or action(found[row["id"]]) is None:
            found[row["id"]] = row
    return found


def outgoing(folder: Path, name: str) -> dict[str, dict]:
    if not name.startswith("again"):
        return requests_for(folder, name)
    step = STEP_1 if name == "again1" else STEP_2
    empty = {key for key, row in answers(folder).items() if action(row) is None}
    return {k: v for r in step for k, v in requests_for(folder, r).items() if k in empty}


def send(folder: Path, names: list[str]) -> None:
    check(folder)
    for name in names:
        sent = batch.ledger(folder)
        if name in sent:
            raise SystemExit(f"{name} was already sent")
        if name in STEP_2 and not summary(folder, STEP_1)["measures"]["poles"]["seen"]:
            raise SystemExit("step 1 did not separate the pure lives; step 2 is not sent")
        requests = outgoing(folder, name)
        if not requests:
            print(name, "nothing to send")
            continue
        unread = sum(worst(outgoing(folder, r)) for r in sent if not (folder / f"results-{r}.jsonl.gz").exists())
        total = batch.spent(folder) + unread + worst(requests)
        if total > CAP_USD:
            raise SystemExit(f"{name} not sent: the worst case ${total:.2f} passes ${CAP_USD}")
        made = batch.client().messages.batches.create(requests=[{"custom_id": k, "params": v} for k, v in requests.items()])
        batch.save(folder, {**sent, name: made.id})
        print("sent", name, len(requests), made.id, f"worst case ${total:.2f}")


def read(folder: Path) -> None:
    api = batch.client()
    for name, batch_id in batch.ledger(folder).items():
        path = folder / f"results-{name}.jsonl.gz"
        if path.exists():
            continue
        state = api.messages.batches.retrieve(batch_id)
        if state.processing_status != "ended":
            print(name, state.processing_status, state.request_counts.to_dict())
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
        print(name, len(rows), dict(Counter(action(r) for r in rows)))
    print(f"spent ${batch.spent(folder):.4f}")


def cubes(found: dict[str, dict], rounds: dict[str, str], what: str = "BUY") -> dict[str, np.ndarray]:
    """mix -> people x nights x repeats: 1 for `what`, 0 for another valid action, nan for nothing."""
    codes, nights = list(prompts_mixed.people()), list(NIGHTS)
    out = {mix: np.full((len(codes), len(nights), sum(m == mix for m in rounds.values())), np.nan) for mix in dict.fromkeys(rounds.values())}
    for key, row in found.items():
        night, code, name = key.split("_")
        if name in rounds and action(row):
            repeat = [r for r, m in rounds.items() if m == rounds[name]].index(name)
            out[rounds[name]][codes.index(code), nights.index(night), repeat] = action(row) == what
    return out


def summary(folder: Path, rounds: dict[str, str] = ROUNDS) -> dict:
    found = answers(folder)
    buy, sell = cubes(found, rounds), cubes(found, rounds, "SELL")
    missing = {mix: float(np.isnan(c).mean()) for mix, c in buy.items()}
    if max(missing.values()) > MISSING_LIMIT:
        raise ValueError(f"more than 5% missing: {missing}")
    d = score_mixed.difference
    measures = {"poles": d(buy["chasing"], buy["careful"])}
    if "mostly_careful" in buy:
        measures |= {"second_side": d(buy["mostly_careful"], buy["careful"]), "main_side": d(buy["chasing"], buy["mostly_careful"]),
                     "tied_to_the_night": score_mixed.tied_to_the_night(buy["mostly_careful"]), "weight": d(buy["mostly_chasing"], buy["mostly_careful"])}
    people, rose = prompts_mixed.people(), np.arange(len(NIGHTS)) < 5
    side = np.array([p["side"] == "careful" for p in people.values()])
    tomorrow = {mix: Counter(batch.said(r["answer"]) for k, r in found.items() if rounds.get(k.split("_")[2]) == mix) for mix in buy}
    result = {"measures": measures, "missing": missing, "cost_usd": batch.spent(folder), "answers": len(found),
              "buy": {m: float(np.nanmean(c)) for m, c in buy.items()}, "sell": {m: float(np.nanmean(c)) for m, c in sell.items()},
              "buy_nights_rose": {m: float(np.nanmean(c[:, rose])) for m, c in buy.items()}, "buy_nights_fell": {m: float(np.nanmean(c[:, ~rose])) for m, c in buy.items()},
              "buy_from_careful_lives": {m: float(np.nanmean(c[side])) for m, c in buy.items()}, "buy_from_chasing_lives": {m: float(np.nanmean(c[~side])) for m, c in buy.items()},
              "buy_by_person": {code: {m: float(np.nanmean(c[i])) for m, c in buy.items()} for i, code in enumerate(people)},
              "tomorrow": {m: {str(k): v for k, v in c.items()} for m, c in tomorrow.items()}}
    if len(measures) > 1:
        result["verdict"] = score_mixed.verdict({k: v["seen"] for k, v in measures.items()})
    return result


def main() -> None:
    command, folder = sys.argv[1], Path(sys.argv[2])
    if command == "nights":
        freeze_nights(folder, Path(sys.argv[3]))
    elif command == "lock":
        if LOCK.exists():
            raise SystemExit("already locked")
        LOCK.write_text(json.dumps(content(folder), indent=1, ensure_ascii=False) + "\n")
        print({name: round(worst(requests_for(folder, name)), 3) for name in ROUNDS})
    elif command == "send":
        send(folder, sys.argv[3:])
    elif command == "read":
        read(folder)
    elif command == "step1":
        print(json.dumps(summary(folder, STEP_1), indent=1))
    elif command == "result":
        check(folder)
        OUT.write_text(json.dumps(summary(folder), indent=1, ensure_ascii=False) + "\n")
        print(OUT.read_text())
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
