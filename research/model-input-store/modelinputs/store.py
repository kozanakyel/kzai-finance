"""Write recorded calls to the private database and read them back, checked against their hashes."""
from __future__ import annotations

import asyncio
import json
import zlib
from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any
from uuid import UUID

import asyncpg

from modelinputs.capture import Call, Exchange
from modelinputs.guard import find_secret, secret_values
from modelinputs.parts import sha256, split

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


async def _write(dsn: str, rows: list[dict], parts: dict[str, bytes]) -> None:
    conn = await asyncpg.connect(dsn, timeout=10)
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


async def save(dsn: str, calls: Iterable[Call], *, secrets: Mapping[str, bytes] | None = None,
               timeout_s: float = SAVE_TIMEOUT_S) -> list[str]:
    """Store the calls in one transaction. Never raises: returns the warnings the run should carry,
    an empty list when everything was kept. Runs after the last model call, so it delays no one."""
    calls = list(calls)
    warnings = [f"{c.persona_code}: {p}" for c in calls for p in c.problems]
    warnings += [f"{c.persona_code}: no request was recorded" for c in calls if not c.exchanges and not c.problems]
    try:
        known = secret_values() if secrets is None else secrets
        rows: list[dict] = []
        parts: dict[str, bytes] = {}
        for call in calls:
            r, p = _rows(call, known)
            rows += r
            parts.update(p)
        warnings += [f"{r['persona_code']}: input withheld, it {r['content_note']}" for r in rows if r["content"] == "withheld"]
        if rows:
            await asyncio.wait_for(_write(dsn, rows, parts), timeout_s)
    except Exception as exc:  # noqa: BLE001 - the calls are paid for and the day goes on
        warnings.append(f"MODEL INPUTS NOT STORED for {len(calls)} call(s): {type(exc).__name__}")
    return warnings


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


async def load(dsn: str, call_id: UUID) -> list[dict]:
    """The requests of one call in order, each with ``body`` and ``answer`` as the bytes on the wire."""
    conn = await asyncpg.connect(dsn, timeout=10)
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


async def delete_content(dsn: str, call_ids: list[UUID], note: str) -> int:
    """Remove the text of these calls. The rows and their hashes stay, so the gap explains itself; a part
    another call still uses stays too. Returns how many parts were removed."""
    conn = await asyncpg.connect(dsn, timeout=10)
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
