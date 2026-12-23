"""Frozen exports of the live record. Read-only: nothing here opens a database."""
from __future__ import annotations

import gzip
import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "manifest.json"
POPULATION = "crowd-v3"
SYMBOL = "BTCUSDT"
FIRST_NIGHT, LAST_NIGHT = "2026-11-08", "2026-12-22"
N_PEOPLE = 38


def data_dir() -> Path | None:
    value = os.environ.get("EXAM_DATA")
    return Path(value) if value else None


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_rows(name: str) -> list[dict]:
    """Rows of one export; raises when the file is not the frozen one."""
    folder = data_dir()
    if folder is None:
        raise RuntimeError("Set EXAM_DATA to the folder with the frozen exports.")
    path = folder / name
    expected = json.loads(MANIFEST.read_text())[name]
    actual = sha256(path)
    if actual != expected:
        raise ValueError(f"{name} is not the frozen export: {actual} != {expected}")
    with gzip.open(path, "rt") as fh:
        return [json.loads(line) for line in fh]


@lru_cache(maxsize=1)
def runs() -> pd.DataFrame:
    """One row per live night, with the day's close-to-close move in percent."""
    prices = pd.DataFrame(read_rows("prices.jsonl.gz"))
    prices = prices[prices.symbol == SYMBOL].sort_values("date")
    move = pd.Series(prices.close.pct_change().to_numpy() * 100, index=pd.to_datetime(prices.date))
    frame = pd.DataFrame(read_rows("crowd_runs.jsonl.gz"))
    frame = frame[(frame.population_id == POPULATION) & (frame.symbol == SYMBOL) & (frame["mode"] == "live")].copy()
    frame["night"] = pd.to_datetime(frame.simulation_date)
    frame = frame[frame.night.between(FIRST_NIGHT, LAST_NIGHT)].sort_values("night").reset_index(drop=True)
    frame["move_pct"] = frame.night.map(move)
    return frame


@lru_cache(maxsize=1)
def person_nights() -> pd.DataFrame:
    """One row per person and live night, with the wallet the person woke up with."""
    frame = pd.DataFrame(read_rows("persona_days.jsonl.gz"))
    frame = frame[frame.run_id.isin(set(runs().run_id))].copy()
    frame["night"] = pd.to_datetime(frame.simulation_date)
    frame = frame.merge(runs()[["run_id", "move_pct", "close"]], on="run_id")
    before, after = frame.state_before, frame.state_after
    frame["cash_before"] = before.map(lambda s: s["cash_usd"]).astype(float)
    frame["units_before"] = before.map(lambda s: s["units"]).astype(float)
    frame["pnl_before"] = before.map(lambda s: s.get("unrealized_pnl_pct")).astype(float)
    frame["units_end"] = after.map(lambda s: s["units"]).astype(float)
    frame["fill_usd"] = frame.order_detail.map(lambda o: o["usd"]).astype(float)
    frame["fill_units"] = frame.order_detail.map(lambda o: o["units"]).astype(float)
    frame["fee_usd"] = frame.order_detail.map(lambda o: o["fee_usd"]).astype(float)
    for key in ("journal", "plan", "chance_up_week"):
        frame[key] = frame.decision.map(lambda d, key=key: d.get(key))
    frame["chance_up_week"] = pd.to_numeric(frame.chance_up_week)
    frame["outlook_tomorrow"] = frame.outlook_tomorrow.replace({np.nan: None})
    return frame.sort_values(["night", "persona_code"]).reset_index(drop=True)


@lru_cache(maxsize=1)
def shown_prompts() -> dict[tuple[str, str], dict]:
    """What each person was shown before a live Bitcoin decision: (code, night) -> prompt."""
    shown = {}
    for row in read_rows("decide-prompts-2026-11-23_12-22.jsonl.gz"):
        if row["environment"] != "server":
            continue
        payload = json.loads(row["input"]) if isinstance(row["input"], str) else row["input"]
        prompt = json.loads(payload["prompt"])
        if prompt["asset"]["symbol"] == SYMBOL:
            shown[(prompt["me"]["code"], prompt["market"]["date"])] = prompt
    return shown


@lru_cache(maxsize=1)
def memories() -> dict[str, list[dict]]:
    """The week and month notes each person wrote inside the Bitcoin crowd, oldest first."""
    notes: dict[str, list[dict]] = {}
    for row in read_rows("person_memories.jsonl.gz"):
        notes.setdefault(row["persona_code"], []).append(row)
    return notes
