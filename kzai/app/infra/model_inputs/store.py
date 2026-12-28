"""Make the private database, write recorded calls to it and read them back, checked against their hashes."""
from __future__ import annotations

import asyncio
import json
import zlib
from collections.abc import Iterable, Mapping
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID

import asyncpg

from app.infra.llm.recorder import Call, Exchange
from app.infra.model_inputs.guard import find_secret, secret_values
from app.infra.model_inputs.parts import sha256, split
from app.shared.logger import get_logger

logger = get_logger("app.infra.model_inputs")

SCHEMA = Path(__file__).with_name("schema.sql")
SAVE_TIMEOUT_S = 30.0
_TEXT_KEYS = ("system", "messages", "tools")


class DamagedRecord(ValueError):
    """The stored parts do not give the bytes that were hashed when they were sent."""


# ── reading a body ───────────────────────────────────────────────────────────

def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") for b in content or [] if isinstance(b, dict))


def system_text(body: Mapping[str, Any]) -> str:
    """The system prompt, as Anthropic (`system`) or an OpenAI-style API (a message) carries it."""
    if "system" in body:
        return _text(body["system"])
    return "".join(_text(m.get("content")) for m in body.get("messages", []) if m.get("role") in ("system", "developer"))


def first_user_text(body: Mapping[str, Any]) -> str:
    return next((_text(m.get("content")) for m in body.get("messages", []) if m.get("role") == "user"), "")


def _kind(body: Mapping[str, Any], exchange: Exchange, before: list[Exchange], input_hash: str) -> str:
    if before and before[-1].body == exchange.body and before[-1].host == exchange.host:
        return "retry"
    if before and before[0].host != exchange.host:
        return "backup"
    if any(m.get("role") == "assistant" for m in body.get("messages", [])):
        return "tool_turn"
    return "first" if sha256(first_user_text(body).encode()) == input_hash else "repair"


# ── rows ─────────────────────────────────────────────────────────────────────

def _rows(call: Call, secrets: Mapping[str, bytes]) -> tuple[list[dict], dict[str, bytes]]:
    rows, parts = [], {}
    for i, x in enumerate(call.exchanges):
        body, answer = json.loads(x.body), x.answer
        try:
            answered = json.loads(answer or b"{}").get("model")
        except (ValueError, AttributeError):
            answered = None
        found = find_secret(x.body, secrets) or find_secret(answer or b"", secrets)
        body_cut = [] if found else split(x.body)
        answer_cut = [] if found or answer is None else [answer]
        parts.update({sha256(p): p for p in (*body_cut, *answer_cut)})
        rows.append({
            "call_id": call.call_id, "seq": x.seq, "run_id": call.run_id, "experiment_id": call.experiment_id,
            "arm": call.arm, "population_id": call.population_id, "persona_code": call.persona_code,
            "symbol": call.symbol, "simulation_date": date.fromisoformat(call.simulation_date), "task": call.task,
            "prompt_version": call.prompt_version, "code_version": call.code_version, "input_hash": call.input_hash,
            "kind": _kind(body, x, call.exchanges[:i], call.input_hash), "host": x.host, "path": x.path,
            "model_asked": body.get("model"),
            "settings": None if found else json.dumps({k: v for k, v in body.items() if k not in _TEXT_KEYS}),
            "body_sha256": sha256(x.body), "body_bytes": len(x.body),
            "body_parts": None if found else [sha256(p) for p in body_cut],
            "system_sha256": sha256(system_text(body).encode()), "first_user_sha256": sha256(first_user_text(body).encode()),
            "status": x.status, "model_answered": answered, "provider_request_id": x.request_id,
            "answer_sha256": sha256(answer) if answer is not None else None,
            "answer_parts": [sha256(p) for p in answer_cut] or None,
            "sent_at": x.sent_at, "finished_at": x.finished_at,
            "content": "withheld" if found else "stored", "content_note": found or "",
        })
    return rows, parts


async def _write(address: str, rows: list[dict], parts: dict[str, bytes]) -> None:
    conn = await asyncpg.connect(address, timeout=10)
    try:
        async with conn.transaction():
            await conn.executemany(
                "INSERT INTO text_part (sha256, n_bytes, data) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING",
                [(k, len(v), zlib.compress(v, 9)) for k, v in sorted(parts.items())])
            names = list(rows[0])
            marks = ", ".join(f"${i}" for i in range(1, len(names) + 1))
            await conn.executemany(f"INSERT INTO model_request ({', '.join(names)}) VALUES ({marks})",
                                   [tuple(r.values()) for r in rows])
    finally:
        await conn.close(timeout=5)


async def save(address: str, calls: Iterable[Call], *, secrets: Mapping[str, bytes] | None = None,
               timeout_s: float = SAVE_TIMEOUT_S) -> list[str]:
    """Store the calls in one transaction, after the last model call. Never raises. Returns the warnings the
    run should carry, which are public: they say how many decisions have no kept input, and the log says why."""
    calls = list(calls)
    kept: set[UUID] = set()
    try:
        known = secret_values() if secrets is None else secrets
        rows: list[dict] = []
        parts: dict[str, bytes] = {}
        for call in calls:
            mine, cut = _rows(call, known)
            rows += mine
            parts.update(cut)
            if notes := {r["content_note"] for r in mine if r["content"] == "withheld"}:
                logger.warning({"message": "model_input_withheld", "persona": call.persona_code, "why": sorted(notes)})
            elif mine and not call.problems:
                kept.add(call.call_id)
            else:
                logger.warning({"message": "model_input_not_recorded", "persona": call.persona_code, "why": call.problems})
        if rows:
            await asyncio.wait_for(_write(address, rows, parts), timeout_s)
            logger.info({"message": "model_inputs_stored", "decisions": len(kept), "requests": len(rows)})
    except asyncpg.InvalidCatalogNameError:
        # The release is live before the database is made: recording has not started yet.
        logger.info({"message": "model_inputs_off", "why": "the database has not been created"})
        return []
    except Exception as exc:  # noqa: BLE001 - the calls are paid for and the day goes on
        logger.warning({"message": "model_inputs_store_failed", "error": f"{type(exc).__name__}: {exc}"[:300]})
        kept = set()
    missing = len(calls) - len(kept)
    return [f"The full model input of {missing} of {len(calls)} decision(s) was not kept"] if missing else []


# ── reading back ─────────────────────────────────────────────────────────────

async def _join(conn: asyncpg.Connection, hashes: list[str], expected: str) -> bytes:
    found = {r["sha256"]: zlib.decompress(r["data"]) for r in
             await conn.fetch("SELECT sha256, data FROM text_part WHERE sha256 = ANY($1)", list(set(hashes)))}
    if missing := set(hashes) - set(found):
        raise DamagedRecord(f"{len(missing)} part(s) missing")
    data = b"".join(found[h] for h in hashes)
    if sha256(data) != expected:
        raise DamagedRecord("the stored text does not match its hash")
    return data


async def load(address: str, call_id: UUID) -> list[dict]:
    """The requests of one call in order, each with ``body`` and ``answer`` as the bytes on the wire."""
    conn = await asyncpg.connect(address, timeout=10)
    try:
        out = []
        for r in await conn.fetch("SELECT * FROM model_request WHERE call_id = $1 ORDER BY seq", call_id):
            row = dict(r)
            row["body"] = await _join(conn, r["body_parts"], r["body_sha256"]) if r["body_parts"] else None
            row["answer"] = await _join(conn, r["answer_parts"], r["answer_sha256"]) if r["answer_parts"] else None
            out.append(row)
        return out
    finally:
        await conn.close()


async def delete_content(address: str, call_ids: list[UUID], note: str) -> int:
    """Remove the text of these calls. The rows and their hashes stay, so the gap explains itself; a part
    another call still uses stays too. Returns how many parts were removed."""
    conn = await asyncpg.connect(address, timeout=10)
    try:
        async with conn.transaction():
            await conn.execute("LOCK TABLE model_request IN SHARE ROW EXCLUSIVE MODE")
            await conn.execute("UPDATE model_request SET content = 'deleted', content_note = $2, settings = NULL, "
                               "body_parts = NULL, answer_parts = NULL WHERE call_id = ANY($1)", call_ids, note)
            gone = await conn.fetch(
                "DELETE FROM text_part p WHERE NOT EXISTS (SELECT 1 FROM model_request m "
                "WHERE p.sha256 = ANY(m.body_parts) OR p.sha256 = ANY(m.answer_parts)) RETURNING 1")
            return len(gone)
    finally:
        await conn.close()


async def find(address: str, day: date, symbol: str | None = None, persona_code: str | None = None) -> list[dict]:
    """The stored decisions of a day: who, which run, how many requests."""
    conn = await asyncpg.connect(address, timeout=10)
    try:
        return [dict(r) for r in await conn.fetch(
            "SELECT call_id, run_id, experiment_id, arm, symbol, persona_code, input_hash, count(*) AS requests "
            "FROM model_request WHERE simulation_date = $1 AND ($2::text IS NULL OR symbol = $2) "
            "AND ($3::text IS NULL OR persona_code = $3) "
            "GROUP BY 1, 2, 3, 4, 5, 6, 7 ORDER BY symbol, persona_code, min(sent_at)", day, symbol, persona_code)]
    finally:
        await conn.close()


# ── the database itself ──────────────────────────────────────────────────────

async def create_database(address: str) -> None:
    """Make the database if it is missing, close it to every role but its owner, and apply schema.sql.
    Safe to run again. ``address`` is the inputs database; the server's ``postgres`` database is used to make it."""
    url = urlsplit(address)
    name = url.path.lstrip("/")
    if not name.endswith("_inputs"):
        raise ValueError(f"refusing to touch {name!r}: the inputs database is named <something>_inputs")
    admin = await asyncpg.connect(urlunsplit(url._replace(path="/postgres")), timeout=10)
    try:
        if not await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", name):
            await admin.execute(f'CREATE DATABASE "{name}"')
        await admin.execute(f'REVOKE CONNECT, TEMPORARY ON DATABASE "{name}" FROM PUBLIC')
    finally:
        await admin.close()
    conn = await asyncpg.connect(address, timeout=10)
    try:
        await conn.execute(SCHEMA.read_text(encoding="utf-8"))
    finally:
        await conn.close()


async def database_status(address: str) -> dict:
    """How much is stored, and which roles besides superusers may open the database (should be none)."""
    conn = await asyncpg.connect(address, timeout=10)
    try:
        others = [r[0] for r in await conn.fetch(
            "SELECT rolname FROM pg_roles WHERE rolcanlogin AND NOT rolsuper "
            "AND has_database_privilege(oid, current_database(), 'CONNECT') ORDER BY 1")]
        row = await conn.fetchrow("SELECT count(DISTINCT call_id) AS decisions, count(*) AS requests, "
                                  "min(simulation_date) AS first_day, max(simulation_date) AS last_day, "
                                  "pg_database_size(current_database()) AS bytes FROM model_request")
        return {**dict(row), "others_who_can_open_it": others}
    finally:
        await conn.close()
