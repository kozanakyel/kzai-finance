"""No-write trial: the stored newspaper queries through Treg's search providers.

For every stored paper in the range, each news section's stored query is run on TinyFish
(free, article text attached; given a seven-word short form of the query, because it
finds nothing for the long stored keyword lists), Keenable (long snippets) and Exa (highlights). The three
sections Tavily serves today are also rerun on Tavily (our key through Treg), so each
provider is measured under the same conditions: queried today for a past window.
social_pulse is replaced by an X search (TikHub and AnyAPI, ranked Top). The stored
source pages and digest of that day are the reference.

Per (day, section, provider) it records status, latency, Treg charge, results, results
dated inside the section window, results with article text, text volume, URL overlap
with the stored page, and the share of the stored digest's numbers that appear in the
answer.

Reads the database once (read-only), closes it, then calls Treg. Writes only to --out.
Measured 2026-10-18; the prices and limits live in ``infra/services/treg_service.py``.

    python scripts/treg_source_trial.py --start 2026-10-08 --end 2026-10-17 --out <dir>
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from typing import Any
from urllib.parse import urlparse

os.environ.setdefault("LANGSMITH_TRACING", "false")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from infra.db.store import DataStore  # noqa: E402
from infra.services.treg_service import TregItem, TregSearch, TregService  # noqa: E402

NEWS_SECTIONS = ["macro_economic", "regulatory_political", "technical_trading", "geopolitical_global", "market_analysis"]
TAVILY_SECTIONS = {"macro_economic", "regulatory_political", "technical_trading"}
WINDOW_DAYS = {"regulatory_political": 7}          # days back from the paper date, inclusive; default 2
NEWS_PROVIDERS = ["tinyfish", "keenable", "exa"]
X_QUERY = "(bitcoin OR btc OR #bitcoin) lang:en min_faves:100 -giveaway"
X_PROVIDERS = ["tikhub", "anyapi"]
PRICE_USD = {"tinyfish": 0.0, "keenable": 0.004, "exa": 0.007, "tavily": 0.0, "tikhub": 0.001, "anyapi": 0.00075}
FULL_TEXT_MIN = 1000

SHORT_QUERY_WORDS = 7                               # TinyFish returns nothing for the long stored queries
_MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september",
           "october", "november", "december"}
_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
_URL = re.compile(r"https?://[^\s)\]>\"']+")


def short_query(query: str, n_words: int = SHORT_QUERY_WORDS) -> str:
    """The stored query without its date words, cut to ``n_words``. TinyFish answers 200 with
    zero results for a 25-word keyword list, with or without its date filter (2026-10-18)."""
    words = [w for w in query.split() if w.lower().strip(",.") not in _MONTHS and not w.strip(",.").isdigit()]
    return " ".join(words[:n_words])


def digest_numbers(text: str | None) -> set[str]:
    """Numbers a reader would check: no years, no day-of-month, no single digits."""
    out = set()
    for raw in _NUM.findall(text or ""):
        token = raw.replace(",", "").rstrip(".")
        if token.endswith(".0"):
            token = token[:-2]
        if len(token.replace(".", "")) < 2 or re.fullmatch(r"20[2-3]\d", token):
            continue
        if re.fullmatch(r"\d{1,2}", token) and int(token) <= 31:
            continue
        out.add(token)
    return out


def coverage(numbers: set[str], corpus: str) -> float | None:
    if not numbers:
        return None
    flat = corpus.replace(",", "")
    return sum(1 for n in numbers if n in flat) / len(numbers)


def domain(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def corpus_of(items: list[TregItem]) -> str:
    return "\n".join(f"{i.title}\n{i.snippet}\n{i.text or ''}" for i in items)


def measure(found: TregSearch, start: date, end: date, numbers: set[str], stored_urls: set[str]) -> dict[str, Any]:
    items = found.items
    in_window = found.in_window(start, end)
    return {
        "status": found.call.status_code,
        "error": (found.call.error or "")[:160] or None,
        "latency_s": round(found.call.latency_s, 2),
        "cost_usd": found.call.cost_usd,
        "n": len(items),
        "n_in_window": len(in_window),
        "n_undated": sum(1 for i in items if i.published_at is None),
        "n_full_text": sum(1 for i in items if len(i.text or i.snippet) >= FULL_TEXT_MIN),
        "chars": sum(len(i.text or i.snippet) for i in items),
        "domains": len({domain(i.url) for i in items if i.url}),
        "url_overlap": len({i.url.rstrip("/") for i in items} & stored_urls),
        "digest_coverage": coverage(numbers, corpus_of(items)),
        "digest_coverage_in_window": coverage(numbers, corpus_of(in_window)),
    }


async def load_papers(start: date, end: date) -> list[dict]:
    store = DataStore()
    rows = await store.fetch_newspapers("BTCUSDT", start, end)
    return [r.model_dump(mode="json") for r in rows]


def stored_reference(paper: dict, section: str) -> dict[str, Any]:
    results = [s for s in paper["payload"].get("source_results", []) if s.get("query_category") == section]
    content = "\n".join(s.get("content") or "" for s in results)
    numbers = digest_numbers((paper.get("digest") or {}).get(section))
    return {
        "source": ",".join(s.get("source_name") or "" for s in results),
        "chars": len(content),
        "urls": {u.rstrip("/") for u in _URL.findall(content)},
        "numbers": numbers,
        "digest_coverage": coverage(numbers, content),
    }


async def run_day(treg: TregService, paper: dict, sem: asyncio.Semaphore, raw_dir: Path) -> list[dict]:
    day = date.fromisoformat(paper["date"])
    rows: list[dict] = []

    async def one(section: str, provider: str, start: date, end: date, ref: dict, coro_factory) -> None:
        async with sem:
            found: TregSearch = await coro_factory()
        (raw_dir / f"{day}_{section}_{provider}.json").write_text(
            json.dumps(found.model_dump(mode="json"), ensure_ascii=False), encoding="utf-8")
        rows.append({"day": day.isoformat(), "section": section, "provider": provider,
                     **measure(found, start, end, ref["numbers"], ref["urls"])})

    tasks = []
    for section in NEWS_SECTIONS:
        query = (paper.get("queries") or {}).get(section)
        if not query:
            continue
        ref = stored_reference(paper, section)
        rows.append({"day": day.isoformat(), "section": section, "provider": f"stored:{ref['source']}",
                     "chars": ref["chars"], "n_numbers": len(ref["numbers"]), "digest_coverage": ref["digest_coverage"]})
        start = day - timedelta(days=WINDOW_DAYS.get(section, 2) - 1)
        providers = NEWS_PROVIDERS + (["tavily"] if section in TAVILY_SECTIONS else [])
        for provider in providers:
            q = short_query(query) if provider == "tinyfish" else query
            tasks.append(one(section, provider, start, day, ref,
                             lambda p=provider, q=q, s=start: treg.news_search(p, q, s, day)))

    ref = stored_reference(paper, "social_pulse")
    rows.append({"day": day.isoformat(), "section": "social_pulse", "provider": f"stored:{ref['source']}",
                 "chars": ref["chars"], "n_numbers": len(ref["numbers"]), "digest_coverage": ref["digest_coverage"]})
    for provider in X_PROVIDERS:
        tasks.append(one("social_pulse", provider, day, day, ref,
                         lambda p=provider: treg.x_search(X_QUERY, day, day + timedelta(days=1), provider=p, ranking="Top")))
    await asyncio.gather(*tasks)
    return rows


def summarize(rows: list[dict]) -> list[dict]:
    """One line per (section, provider): medians and sums over the days."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        key = (r["section"], "stored" if r["provider"].startswith("stored:") else r["provider"])
        groups.setdefault(key, []).append(r)
    out = []
    for (section, provider), rs in sorted(groups.items()):
        cov = [r["digest_coverage"] for r in rs if r.get("digest_coverage") is not None]
        line = {"section": section, "provider": provider, "days": len(rs),
                "digest_coverage_mean": round(sum(cov) / len(cov), 3) if cov else None,
                "chars_median": int(median(r.get("chars", 0) for r in rs))}
        if provider != "stored":
            ok = [r for r in rs if 200 <= r["status"] < 300]
            cov_w = [r["digest_coverage_in_window"] for r in rs if r.get("digest_coverage_in_window") is not None]
            line.update({
                "ok_days": len(ok),
                "n_mean": round(sum(r["n"] for r in rs) / len(rs), 1),
                "in_window_mean": round(sum(r["n_in_window"] for r in rs) / len(rs), 1),
                "undated_mean": round(sum(r["n_undated"] for r in rs) / len(rs), 1),
                "full_text_mean": round(sum(r["n_full_text"] for r in rs) / len(rs), 1),
                "url_overlap_mean": round(sum(r["url_overlap"] for r in rs) / len(rs), 1),
                "digest_coverage_in_window_mean": round(sum(cov_w) / len(cov_w), 3) if cov_w else None,
                "latency_median_s": round(median(r["latency_s"] for r in rs), 1),
                "cost_usd": round(sum(r["cost_usd"] for r in rs), 5),
                "errors": sorted({r["error"] for r in rs if r.get("error")})[:3],
            })
        out.append(line)
    return out


def estimate_usd(n_days: int) -> float:
    news = sum(PRICE_USD[p] for p in NEWS_PROVIDERS) * len(NEWS_SECTIONS)
    return round(n_days * (news + sum(PRICE_USD[p] for p in X_PROVIDERS)), 4)


async def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--start", type=date.fromisoformat, default=date(2026, 10, 8))
    ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 10, 17))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--max-usd", type=float, default=1.0, help="refuse to start above this estimate")
    ap.add_argument("--concurrency", type=int, default=6)
    args = ap.parse_args()

    papers = await load_papers(args.start, args.end)          # the DB is closed before any search
    estimate = estimate_usd(len(papers))
    print(f"papers {len(papers)}  estimated Treg spend ${estimate}  (Tavily runs on our key: credits, not balance)")
    if estimate > args.max_usd:
        print(f"refusing: estimate above --max-usd {args.max_usd}")
        return 2
    treg = TregService()
    if not treg.configured:
        print("TREG_API_KEY is not set")
        return 2
    raw_dir = args.out / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    before = await treg.balance_usd()
    sem = asyncio.Semaphore(args.concurrency)
    rows: list[dict] = []
    for paper in papers:
        day_rows = await run_day(treg, paper, sem, raw_dir)
        rows.extend(day_rows)
        print(f"  {paper['date']}: {sum(1 for r in day_rows if 'status' in r)} calls")
    after = await treg.balance_usd()
    summary = summarize(rows)
    spent = round(before - after, 5) if before is not None and after is not None else None
    (args.out / "rows.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    (args.out / "summary.json").write_text(json.dumps({"balance_before": before, "balance_after": after,
                                                       "spent_usd": spent, "summary": summary},
                                                      ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"balance {before} -> {after}  spent ${spent}")
    for line in summary:
        print(json.dumps(line, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
