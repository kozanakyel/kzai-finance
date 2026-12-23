"""Send a pilot through the Message Batches API and read it back. THIS SPENDS MONEY.

    python -m exam.batch send <pilot> <folder> <n nights>     the next n unsent nights, one batch each
    python -m exam.batch read <pilot> <folder>                store finished batches, print the cost so far

<pilot> is a, b, c, d or e. Needs EXAM_DATA and EXAM_ANTHROPIC_KEY. Refuses to send when the prompts no longer
match the pilot's file, or when the cost so far plus the estimate for the next nights would pass its
spending stop.
"""
from __future__ import annotations

import gzip
import importlib
import json
import os
import sys
from pathlib import Path

from exam import data, noise, prompts

RUNS = ("story1", "story2", "blank1", "blank2")
PILOTS = {"a": "exam.settings", "b": "exam.lock_b", "c": "exam.lock_c", "d": "exam.lock_d", "e": "exam.lock_e"}
PRICE = {"input_tokens": 0.05e-6, "cache_creation_input_tokens": 0.0625e-6,
         "cache_read_input_tokens": 0.005e-6, "output_tokens": 0.25e-6}


def client():
    import anthropic
    return anthropic.Anthropic(api_key=os.environ["EXAM_ANTHROPIC_KEY"], base_url="https://api.anthropic.com")


def requests_for(night: str, codes: list[str]) -> list[dict]:
    """Pilot A: 38 people x 4 runs. The people of the blank runs are only places: their text is the same."""
    blank = prompts.request(night, None)
    rows = []
    for code in codes:
        story = prompts.request(night, code)
        for run in RUNS:
            rows.append({"custom_id": f"{night}_{code}_{run}", "params": story if run.startswith("story") else blank})
    return rows


def cost(usage: dict) -> float:
    return sum((usage.get(key) or 0) * price for key, price in PRICE.items())


def answer_of(text: str) -> dict | None:
    from app.people.grounding import extract_json_object
    try:
        parsed = json.loads(extract_json_object(text))
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def said(answer: dict | None) -> str | None:
    outlook = (answer or {}).get("outlook")
    tomorrow = outlook.get("tomorrow") if isinstance(outlook, dict) else None
    return tomorrow if isinstance(tomorrow, str) else None


def valid(answer: dict | None) -> bool:
    return said(answer) in noise.CODES


def ledger(folder: Path) -> dict:
    path = folder / "batches.json"
    return json.loads(path.read_text()) if path.exists() else {}


def save(folder: Path, sent: dict) -> None:
    (folder / "batches.json").write_text(json.dumps(sent, indent=1) + "\n")


def results(folder: Path) -> list[dict]:
    rows = []
    for path in sorted(folder.glob("results-*.jsonl.gz")):
        with gzip.open(path, "rt") as fh:
            rows += [json.loads(line) for line in fh]
    return rows


def spent(folder: Path) -> float:
    return sum(cost(row["usage"]) for row in results(folder))


def send(folder: Path, n: int, pilot: str = "a") -> None:
    module = importlib.import_module(PILOTS[pilot])
    stored = module.check()
    sent = ledger(folder)
    unread = [night for night in sent if not (folder / f"results-{night}.jsonl.gz").exists()]
    nights = [night for night in stored["pilot_nights"] if night not in sent][:n]
    expected = spent(folder) + module.NIGHT_ESTIMATE * (len(unread) + len(nights))
    if expected > stored["spending_stop_usd"]:
        raise SystemExit(f"stop: ${expected:.2f} would pass the ${stored['spending_stop_usd']} spending stop")
    api = client()
    for night in nights:
        batch = api.messages.batches.create(requests=module.requests_for(night, stored))
        sent[night] = batch.id
        save(folder, sent)
        print(night, batch.id, batch.processing_status)


def read(folder: Path) -> None:
    api = client()
    for night, batch_id in ledger(folder).items():
        path = folder / f"results-{night}.jsonl.gz"
        if path.exists():
            continue
        batch = api.messages.batches.retrieve(batch_id)
        if batch.processing_status != "ended":
            print(night, batch.processing_status, batch.request_counts.to_dict())
            continue
        rows = []
        for item in api.messages.batches.results(batch_id):
            row = {"id": item.custom_id, "type": item.result.type, "usage": {}, "answer": None, "stop": None}
            if item.result.type == "succeeded":
                message = item.result.message
                text = "".join(block.text for block in message.content if block.type == "text")
                row |= {"usage": message.usage.to_dict(), "stop": message.stop_reason, "model": message.model,
                        "text": text, "answer": answer_of(text)}
            rows.append(row)
        with gzip.open(path, "wt") as fh:
            fh.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in sorted(rows, key=lambda r: r["id"]))
        print(night, "stored", len(rows), "answered", sum(said(r["answer"]) is not None for r in rows),
              f"${sum(cost(r['usage']) for r in rows):.4f}")
    print(f"spent so far ${spent(folder):.4f}")


def main() -> None:
    command, pilot, folder = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    if data.data_dir() is None:
        raise SystemExit("set EXAM_DATA")
    folder.mkdir(parents=True, exist_ok=True)
    if command == "send":
        send(folder, int(sys.argv[4]), pilot)
    elif command == "read":
        read(folder)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
