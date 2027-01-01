"""The stored record as a small read-only SQL database, for finding what a week is about.

The desks' tools answer questions someone thought of in advance. The weekly letter starts from what is
unusual this week, so its agent asks its own questions, in SQL, over every stored day up to the week's end:
what each simulated person read, chose and wrote, whom they named, what their standing orders did, and the
real market beside it. Every answer is filed as evidence; a chart or a sentence can only use filed rows.

The database lives in memory for one run. Nothing after the week's last day is in it, so an old week is
studied with what was known then. ``person`` is a code for joining rows; it never reaches a reader.
"""
from __future__ import annotations

import re
import sqlite3
import threading
import time
from datetime import date, timedelta
from typing import Any

from app.kzai.coins import COINS
from app.kzai.days import day_row
from app.kzai.temperaments import PERSONA_CODE, temperament_of

MAX_ROWS = 400            # rows one query may return
QUERY_SECONDS = 4.0

TABLES: dict[str, tuple[str, str]] = {
    "days": (
        "coin, date, week_start, mode, close, change_24h_pct, change_7d_pct, rsi, verdict, read_bearish, read_bullish, "
        "buyers, sellers, holders, asleep, n_people, buy_usd, sell_usd, net_flow_usd, chosen_buy_usd, chosen_sell_usd, "
        "order_buy_usd, order_sell_usd, crowd_equity_usd, cash_share",
        "one row per coin and day: what the crowd said and did. chosen_* are decisions, order_* are standing orders "
        "(stop-loss, profit target, rebalancing). close is the close the crowd saw. cash_share is 0 to 1."),
    "people": (
        "coin, date, week_start, mode, person, temperament, asleep, read, outlook_tomorrow, outlook_week, conviction, mood, "
        "action, source, order_usd, executed_pct, pnl_pct, equity_usd, n_named, journal, read_note, plan",
        "one row per coin, day and simulated person. read is bullish, bearish or neutral (null when asleep); action is BUY, "
        "SELL or HOLD; source is 'chosen' or 'standing_order', null if asleep or unknown; order_usd is the trade's size, always positive; pnl_pct is against the person's average cost; n_named counts "
        "the other members the journal names; journal, read_note and plan are the person's own words."),
    "names": (
        "coin, date, week_start, person, temperament, named, named_temperament, read, action, source, order_usd",
        "one row per other member a journal names. Naming is not following: read the journal before you say so."),
    "messages": (
        "coin, date, week_start, round, kind, person, temperament, to_person, text",
        "what people posted or sent to each other. Round A is written before the decisions, round B after reading A."),
    "fills": (
        "coin, date, week_start, person, temperament, rule, side, usd",
        "every standing order that fired."),
    "cited": (
        "coin, date, week_start, person, temperament, source, quote, value",
        "what each person gave as evidence for the decision. source 'my_pages.*' is a page cited by the person, "
        "'feed[*]' another member's post, 'market.*', 'sentiment.*' and 'wallet.*' a number. quote is what they quoted."),
    "paper": (
        "date, section, headline, deck, text",
        "the BTC newspaper available on each day of this week, page by page: real news, rewritten. Not everyone opens it, "
        "and each person gets some pages. Use substr(text, ...) or LIKE; the pages are long."),
    "press": (
        "date, time, outlet, title, on_story, url",
        "the wider press's Bitcoin headlines of this week (UTC). on_story is 1 when the title is on the week's largest theme."),
    "market": (
        "date, week_start, close, change_pct, etf_net_usd_million, coinbase_premium_pct, funding_pct, open_interest_usd_bn, "
        "longs_liquidated_usd_million, shorts_liquidated_usd_million, fear_greed",
        "the real Bitcoin market, one row per UTC day, null where a source has no value for the day. close is Binance's."),
    "price_hours": ("time, date, close", "Binance's hourly Bitcoin close (UTC), about the last month before the week's end."),
}
CROWD_TABLES = ("days", "people", "names", "messages", "fills", "cited", "paper")
MARKET_TABLES = ("market", "price_hours")
_READ = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)


def week_start(day: str) -> str:
    """The Sunday the day's week starts on."""
    d = date.fromisoformat(day[:10])
    return str(d - timedelta(days=(d.weekday() + 1) % 7))


def schema() -> str:
    """The tables as the agent reads them."""
    return ("- returns_after_sale(coin, week_start, person, sale_date, buy_date, buy_usd, sale_close, buy_close): "
            "each chosen purchase after the same person's latest automatic sale that week in that coin. "
            "Count all sellers separately in people. Closes are benchmarks.\n"
            "- reasons(coin, date, week_start, person, temperament, read, action, source, order_usd, words): one row per awake person, coin and "
            "day; words is everything the person gave that day (journal, read_note, plan and the quotes cited) in one text. Use it to count who "
            "gave a subject as a reason: count(DISTINCT person) ... WHERE words LIKE '%quantum%' OR words LIKE '%encrypt%'.\n"
            "- verified_quotes: cited columns plus section, BTC only, exact substring in the same day and section (ASCII case insensitive). No readership inference.\n"
            + "\n".join(f"- {name}({columns}): {note}" for name, (columns, note) in TABLES.items()))


def _named(person: dict[str, Any]) -> list[str]:
    own = str(person.get("code") or "").upper()
    found = (m.group(0).upper() for m in PERSONA_CODE.finditer(person.get("journal") or ""))
    return [c for c in dict.fromkeys(found) if c != own]


class Record:
    """The run's SQL database: filled once, then closed to writing."""

    def __init__(self, days: dict[str, list[dict[str, Any]]], market: dict[str, dict[str, Any]] | None = None,
                 hours: list[tuple[str, float]] | None = None, *, end: date,
                 press: list[dict[str, Any]] | None = None, papers: dict[str, dict[str, Any]] | None = None) -> None:
        self.end = str(end)
        self._one = threading.Lock()       # one query at a time: SQLite's own lock and Python's can wait on each other
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        for name, (columns, _) in TABLES.items():
            self.db.execute(f"CREATE TABLE {name} ({columns})")
        for coin, stored in days.items():
            for raw in stored:
                if raw["run"]["simulation_date"] <= self.end:
                    self._day(COINS[coin][2], raw)
        for day, row in sorted((market or {}).items()):
            if day <= self.end:
                self._insert("market", {"date": day, "week_start": week_start(day), **row})
        for stamp, close in hours or []:
            if stamp[:10] <= self.end:
                self._insert("price_hours", {"time": stamp[:16], "date": stamp[:10], "close": close})
        for i in press or []:
            if i["published_at"][:10] <= self.end:
                self._insert("press", {**i, "date": i["published_at"][:10], "time": i["published_at"][:16]})
        for day, paper in sorted((papers or {}).items()):
            for section, text in (paper.get("digest") or {}).items() if day <= self.end else ():
                self._insert("paper", {"date": day, "section": section, "text": text, **((paper.get("headlines") or {}).get(section) or {})})
        self.db.execute("""
            CREATE VIEW verified_quotes AS
            SELECT c.*, p.section FROM cited c JOIN paper p
              ON c.date=p.date AND c.source='my_pages.' || p.section
            WHERE c.coin='BTC' AND length(trim(c.quote))>0
              AND instr(lower(p.text),lower(trim(c.quote)))>0
        """)
        self.db.execute("CREATE INDEX cited_by ON cited (coin, date, person)")
        self.db.execute("""
            CREATE VIEW reasons AS
            SELECT p.coin, p.date, p.week_start, p.person, p.temperament, p.read, p.action, p.source, p.order_usd,
                   ' ' || coalesce(p.journal,'') || ' ' || coalesce(p.read_note,'') || ' ' || coalesce(p.plan,'') || ' ' ||
                   coalesce((SELECT group_concat(c.quote, ' ') FROM cited c
                             WHERE c.coin=p.coin AND c.date=p.date AND c.person=p.person), '') || ' ' words
            FROM people p WHERE p.asleep=0
        """)
        self.db.execute("""
            CREATE VIEW returns_after_sale AS
            WITH events AS (
                SELECT coin, week_start, person, date, action, source, order_usd,
                       max(CASE WHEN source='standing_order' AND action='SELL' THEN date END)
                       OVER (PARTITION BY coin, week_start, person ORDER BY date
                             ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) sale_date
                FROM people WHERE person IS NOT NULL AND asleep=0
            )
            SELECT e.coin, e.week_start, e.person, e.sale_date, e.date buy_date,
                   e.order_usd buy_usd, s.close sale_close, b.close buy_close
            FROM events e JOIN days s ON s.coin=e.coin AND s.date=e.sale_date
                          JOIN days b ON b.coin=e.coin AND b.date=e.date
            WHERE e.source='chosen' AND e.action='BUY'
        """)
        self.db.commit()
        self.db.set_authorizer(self._allow)

    @staticmethod
    def _allow(action: int, *_: Any) -> int:
        allowed = (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE)
        return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY

    def _insert(self, table: str, row: dict[str, Any]) -> None:
        columns = [c.strip() for c in TABLES[table][0].split(",")]
        self.db.execute(f"INSERT INTO {table} VALUES ({','.join('?' * len(columns))})", [row.get(c) for c in columns])

    def _day(self, coin: str, raw: dict[str, Any]) -> None:
        row = day_row(raw)
        day = row["date"]
        split = raw.get("flow_split") or {}
        own, automatic = split.get("own") or {}, split.get("automatic") or {}
        common = {"coin": coin, "date": day, "week_start": week_start(day)}
        self._insert("days", {**row, **common, "chosen_buy_usd": own.get("buy_usd"), "chosen_sell_usd": own.get("sell_usd"),
                              "order_buy_usd": automatic.get("buy_usd"), "order_sell_usd": automatic.get("sell_usd")})
        for p in raw.get("people") or []:
            named = _named(p)
            line = {**common, "mode": row["mode"], "person": p.get("code"), "temperament": p.get("archetype"),
                    "asleep": int(bool(p.get("asleep"))), "read": None if p.get("asleep") else p.get("read"),
                    "outlook_tomorrow": p.get("outlook_tomorrow"), "outlook_week": p.get("outlook_week"),
                    "conviction": p.get("conviction"), "mood": p.get("mood"), "action": p.get("action"),
                    "source": None if p.get("asleep") else {
                        "decision": "chosen", "schedule": "standing_order", "reflex": "standing_order"
                    }.get(p.get("order_source")),
                    "executed_pct": p.get("executed_pct"), "order_usd": abs(p.get("order_usd") or 0), "pnl_pct": p.get("pnl_pct"), "equity_usd": p.get("equity_usd"),
                    "n_named": len(named), "journal": p.get("journal"), "read_note": p.get("read_note"), "plan": p.get("plan")}
            self._insert("people", line)
            for e in p.get("evidence") or []:
                self._insert("cited", {**line, **{k: e.get(k) for k in ("source", "quote", "value")}})
            for other in named:
                self._insert("names", {**line, "named": other, "named_temperament": temperament_of(other)})
        payload = raw["run"].get("payload") or {}
        for fill in payload.get("reflex_fills") or []:
            self._insert("fills", {**common, "person": fill.get("code"), "temperament": temperament_of(fill.get("code")),
                                   "rule": fill.get("name"), "side": fill.get("side"), "usd": abs(fill.get("usd") or 0)})
        for m in raw.get("messages") or []:
            self._insert("messages", {**common, "round": m.get("round"), "kind": m.get("kind"), "person": m.get("from"),
                                      "temperament": temperament_of(m.get("from")), "to_person": m.get("to"), "text": m.get("text")})

    def query(self, sql: str, limit: int = MAX_ROWS, *, tables: set[str] | None = None) -> tuple[list[str], list[dict[str, Any]], bool]:
        """Columns, rows and whether rows were cut. Only one SELECT, within a few seconds."""
        if not _READ.match(sql):
            raise ValueError("only a SELECT (or WITH ... SELECT) is allowed")
        with self._one:
            def track(action, table, *args):
                if action == sqlite3.SQLITE_READ and tables is not None:
                    tables.add(table)
                return self._allow(action, table, *args)

            if tables is not None:
                self.db.set_authorizer(track)
            deadline = time.monotonic() + QUERY_SECONDS
            self.db.set_progress_handler(lambda: int(time.monotonic() > deadline), 10_000)
            try:
                cursor = self.db.execute(sql)
                columns = [c[0] for c in cursor.description or []]
                rows = cursor.fetchmany(limit + 1)
            except (sqlite3.Error, sqlite3.Warning) as exc:
                raise ValueError("the query took too long; narrow it" if "interrupt" in str(exc) else str(exc)) from exc
            finally:
                self.db.set_progress_handler(None, 0)
                if tables is not None:
                    self.db.set_authorizer(self._allow)
        if len(set(columns)) < len(columns):
            raise ValueError("two columns have the same name; give each its own with AS")
        return columns, [_rounded(dict(zip(columns, r))) for r in rows[:limit]], len(rows) > limit


def _rounded(row: dict[str, Any]) -> dict[str, Any]:
    return {k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()}
