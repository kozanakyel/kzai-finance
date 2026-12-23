"""Ask the second model, DeepSeek Flash, the texts of Pilot A. THIS SPENDS THE OWNER'S OWN MONEY.

    python -m exam.deepseek size <folder>             four calls that only measure length and cost
    python -m exam.deepseek ask <folder> <n nights>   the next n locked nights; answers already stored are skipped

Every call is written to the folder with its price, tests included. No call starts when the money spent
plus a full reserve for every call in flight would pass STOP_USD, which is below the owner's hard cap.
Needs EXAM_DATA and DEEPSEEK_API_KEY. DeepSeek has no batch price; its off-peak hours cost half.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from exam import batch, data, prompts

URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"
CAP_USD, STOP_USD = 5.00, 4.70
RESERVE_USD = 0.02                      # one call at worst: 35k tokens in, 20k out, off-peak
WORKERS = 36
MAX_TOKENS = 20_000
OFF_PEAK = {"hit": 0.003e-6, "miss": 0.15e-6, "out": 0.60e-6}      # official page, read 2026-12-23
BLANKS = 10                             # calls without a story per night: the text is the same for everyone


def is_peak(moment: datetime) -> bool:
    """Twice the price: Monday to Friday, 01:00-04:00 and 06:00-10:00 UTC."""
    return moment.weekday() < 5 and (1 <= moment.hour < 4 or 6 <= moment.hour < 10)


def cost(usage: dict, peak: bool) -> float:
    hit = usage.get("prompt_cache_hit_tokens") or 0
    miss = usage["prompt_tokens"] - hit
    return (hit * OFF_PEAK["hit"] + miss * OFF_PEAK["miss"] + usage["completion_tokens"] * OFF_PEAK["out"]) * (1 + peak)


class Purse:
    """Money spent so far, tests included, and the calls in flight."""

    def __init__(self, folder: Path) -> None:
        self.path = folder / "calls.jsonl"
        self.lock = threading.Lock()
        self.rows = [json.loads(line) for line in self.path.read_text().splitlines()] if self.path.exists() else []
        self.flying = 0

    @property
    def spent(self) -> float:
        return sum(row["cost"] for row in self.rows)

    def take(self) -> bool:
        with self.lock:
            if self.spent + (self.flying + 1) * RESERVE_USD > STOP_USD:
                return False
            self.flying += 1
            return True

    def put(self, row: dict) -> None:
        with self.lock:
            self.flying -= 1
            self.rows.append(row)
            with self.path.open("a") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def body(night: str, code: str | None, effort: str) -> dict:
    return {"model": MODEL, "max_tokens": MAX_TOKENS, "thinking": {"type": "enabled"}, "reasoning_effort": effort,
            "messages": [{"role": "system", "content": prompts.system_prompt(code)},
                         {"role": "user", "content": prompts.user_prompt(night, code)}]}


def call(purse: Purse, name: str, payload: dict) -> bool:
    """One call; a failure is stored with a full reserve as its price, since it may have been billed."""
    import httpx
    if not purse.take():
        return False
    peak = is_peak(datetime.now(UTC))
    row = {"id": name, "answer": None, "cost": RESERVE_USD, "peak": peak, "effort": payload["reasoning_effort"]}
    try:
        reply = httpx.post(URL, json=payload, timeout=600, headers={"Authorization": f"Bearer {os.environ['DEEPSEEK_API_KEY']}"})
        if reply.status_code != 200:
            row |= {"error": f"{reply.status_code} {reply.text[:200]}", "cost": 0.0 if reply.status_code in (400, 401, 402, 422, 429, 503) else RESERVE_USD}
        else:
            found = reply.json()
            text = found["choices"][0]["message"].get("content") or ""
            row |= {"text": text, "answer": batch.answer_of(text), "usage": found["usage"], "model": found["model"],
                    "stop": found["choices"][0]["finish_reason"], "cost": cost(found["usage"], peak)}
    except httpx.HTTPError as error:
        row["error"] = repr(error)[:200]
    purse.put(row)
    return True


def size(purse: Purse) -> None:
    from exam import settings
    night = settings.check()["pilot_nights"][0]
    for effort in ("low", "high"):
        for code in ("CAUT-06", "FOMO-03"):
            call(purse, f"size-{effort}_{code}_test", body(night, code, effort))
            row = purse.rows[-1]
            use = row.get("usage") or {}
            print(effort, row.get("error") or "", {k: use.get(k) for k in ("prompt_tokens", "prompt_cache_hit_tokens", "completion_tokens")},
                  row.get("stop"), f"${row['cost']:.4f}")


def ask(purse: Purse, n: int) -> None:
    from exam import lock_c
    locked = lock_c.check()["second_model"]
    if is_peak(datetime.now(UTC)):
        raise SystemExit("peak hours cost twice as much; wait for 10:00 UTC")
    done = {row["id"] for row in purse.rows if batch.valid(row["answer"])}
    tried = [row["id"] for row in purse.rows]
    people = locked["people"]

    def wanted(name: str) -> bool:
        return name not in done and tried.count(name) < 2           # once more, never a third time

    def pair(night: str, code: str) -> None:                         # one after the other, so the second reads the cache
        for run in ("story1", "story2"):
            if wanted(name := f"{night}_{code}_{run}"):
                call(purse, name, body(night, code, locked["effort"]))

    def blanks(night: str) -> None:
        for i in range(1, BLANKS + 1):
            if wanted(name := f"{night}_{prompts.BLANK}_blank{i}"):
                call(purse, name, body(night, None, locked["effort"]))

    started = [night for night in locked["nights"] if any(name.startswith(night) for name in tried)]
    for night in (started + [night for night in locked["nights"] if night not in started])[:len(started) + n]:
        with ThreadPoolExecutor(WORKERS) as pool:
            jobs = [pool.submit(blanks, night)] + [pool.submit(pair, night, code) for code in people]
            for job in jobs:
                job.result()
        rows = [row for row in purse.rows if row["id"].startswith(night)]
        print(night, "calls", len(rows), "valid", sum(batch.valid(row["answer"]) for row in rows),
              f"${sum(row['cost'] for row in rows):.4f}", f"spent ${purse.spent:.4f}", flush=True)


def main() -> None:
    command, folder = sys.argv[1], Path(sys.argv[2])
    if data.data_dir() is None:
        raise SystemExit("set EXAM_DATA")
    folder.mkdir(parents=True, exist_ok=True)
    purse, start = Purse(folder), time.time()
    if command == "size":
        size(purse)
    elif command == "ask":
        ask(purse, int(sys.argv[3]))
    else:
        raise SystemExit(__doc__)
    print(f"spent ${purse.spent:.4f} of ${CAP_USD} in {len(purse.rows)} calls, {time.time() - start:.0f}s")


if __name__ == "__main__":
    main()
