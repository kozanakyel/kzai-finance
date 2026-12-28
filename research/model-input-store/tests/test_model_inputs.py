"""Shortcut #71 on a fixed example: what is stored is what was sent. No paid call, no live system."""
from __future__ import annotations

import asyncio
import json
import socket
import uuid
import zlib

import asyncpg
import pytest
from app.people.decide_prompt import build_decide_user_prompt
from fake_provider import OVERLOADED, FakeProvider, claude, deepseek, text, tool_use
from fixture_day import FAKE_KEY, PAPER, PAYLOAD, answer, decide, models

from modelinputs import capture
from modelinputs.guard import find_secret, secret_values
from modelinputs.parts import sha256, split
from modelinputs.store import (
    DamagedRecord,
    delete_content,
    first_user_text,
    load,
    save,
    system_text,
)

RUN = uuid.UUID("00000000-0000-0000-0000-000000000071")


@pytest.fixture
def provider():
    open_servers = []

    def start(reply) -> FakeProvider:
        open_servers.append(FakeProvider(reply))
        return open_servers[-1]

    yield start
    for server in open_servers:
        server.close()


async def test_every_request_comes_back_byte_for_byte(provider, dsn) -> None:
    """An overloaded first try, a tool call, a wrong answer and its correction: four requests, one decision."""
    server = provider([
        OVERLOADED,
        claude({"type": "thinking", "thinking": "Let me open the page.", "signature": "c2ln"},
               tool_use("read_section", {"name": "macro_economic"}), stop="tool_use"),
        claude(text(answer(journal="WRONG"))),
        claude(text(answer())),
    ])
    call, result, system = await decide(models(server.url), run_id=RUN, experiment_id="fixture-71", arm="a")
    assert result.n_turns == 2 and not result.decision.is_fallback, result.decision.fallback_reason
    assert await save(dsn, [call], secrets={}) == []

    rows = await load(dsn, call.call_id)
    assert [r["body"] for r in rows] == server.bodies, "the store gives back the bytes the provider received"
    assert [r["kind"] for r in rows] == ["first", "retry", "tool_turn", "repair"]
    assert [r["status"] for r in rows] == [529, 200, 200, 200]

    first = json.loads(rows[0]["body"])
    assert system_text(first) == system, "the system prompt, which no record holds today"
    assert first_user_text(first) == build_decide_user_prompt(PAYLOAD)
    # The hash in persona_days still names this text, and the row can be found by it.
    assert result.input_hash == sha256(first_user_text(first).encode()) == rows[0]["first_user_sha256"] == rows[0]["input_hash"]

    settings = json.loads(rows[0]["settings"])
    assert settings["max_tokens"] == 20_000 and settings["output_config"] == {"effort": "medium"}
    assert rows[0]["model_asked"] == "claude-haiku-5-5" and rows[1]["model_answered"] == "claude-haiku-5-5-20261001"
    assert {t["name"] for t in first["tools"]} == {"read_section", "open_notebook"}

    tool_turn = json.dumps(json.loads(rows[2]["body"])["messages"], ensure_ascii=False)
    assert "toolu_fixture_1" in tool_turn and "Ikinci bölüm" in tool_turn, "the tool call and what it returned"
    repair = json.loads(first_user_text(json.loads(rows[3]["body"])))
    assert repair["what_could_not_be_checked"] == ["market.rsi is not 99"]
    assert repair["input"] == json.loads(build_decide_user_prompt(PAYLOAD))
    assert {(r["run_id"], r["experiment_id"], r["arm"], r["persona_code"]) for r in rows} == {(RUN, "fixture-71", "a", "CAUT-04")}


async def test_the_backup_model_gets_its_own_record(provider, dsn) -> None:
    server = provider(lambda path, body: OVERLOADED if path.endswith("/messages") else deepseek(answer()))
    call, result, system = await decide(models(server.url))
    assert result.decision.answered_by == "deepseek:deepseek-flash"
    assert await save(dsn, [call], secrets={}) == []
    rows = await load(dsn, call.call_id)
    assert [r["body"] for r in rows] == server.bodies
    assert [r["kind"] for r in rows] == ["first", "retry", "retry", "backup"]
    assert rows[-1]["model_asked"] == rows[-1]["model_answered"] == "deepseek-flash"
    assert system_text(json.loads(rows[-1]["body"])) == system
    assert rows[-1]["first_user_sha256"] == result.input_hash


async def test_38_people_at_once_do_not_mix(provider, dsn) -> None:
    server = provider(lambda path, body: claude(text(answer())))
    model = models(server.url)
    codes = [f"CAUT-{i:02d}" for i in range(1, 12)] + [f"FOMO-{i:02d}" for i in range(1, 10)]
    people = [(c, {**PAYLOAD, "asset": {"symbol": s}}) for c in codes for s in ("BTCUSDT", "ETHUSDT")][:38]
    done = await asyncio.gather(*(decide(model, code, payload) for code, payload in people))
    assert await save(dsn, [call for call, _, _ in done], secrets={}) == []
    for (code, _), (call, result, system) in zip(people, done):
        (row,) = await load(dsn, call.call_id)
        assert row["persona_code"] == code and row["first_user_sha256"] == result.input_hash
        assert system_text(json.loads(row["body"])) == system
    conn = await asyncpg.connect(dsn)
    whole, kept = await conn.fetchrow("SELECT (SELECT sum(body_bytes) FROM model_request), (SELECT sum(n_bytes) FROM text_part)")
    await conn.close()
    assert kept < whole / 2, "shared rules, lives and pages are stored once"


async def test_a_failed_store_costs_a_warning_and_not_the_decision(provider, dsn, monkeypatch) -> None:
    server = provider(lambda path, body: claude(text(answer())))
    call, result, _ = await decide(models(server.url))
    assert result.decision.action.value == "SELL"

    with socket.socket() as s:                       # nobody listens here
        s.bind(("127.0.0.1", 0))
        nobody = f"postgresql://kzai@127.0.0.1:{s.getsockname()[1]}/kzai_inputs"
        assert "NOT STORED for 1 call(s)" in (await save(nobody, [call], secrets={}))[0]

    with socket.socket() as s:                       # answers the phone and says nothing
        s.bind(("127.0.0.1", 0))
        s.listen()
        silent = f"postgresql://kzai@127.0.0.1:{s.getsockname()[1]}/kzai_inputs"
        warnings = await asyncio.wait_for(save(silent, [call], secrets={}, timeout_s=0.5), 5)
        assert "TimeoutError" in warnings[0]

    def broken(*args, **kwargs):
        raise RuntimeError("recorder is broken")

    monkeypatch.setattr(capture, "Exchange", broken)
    call, result, _ = await decide(models(server.url))
    assert result.decision.action.value == "SELL" and not result.decision.is_fallback
    assert await save(dsn, [call], secrets={}) == ["CAUT-04: request not recorded: RuntimeError"]


async def test_a_call_that_never_got_an_answer_is_still_on_record(dsn) -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        call, result, _ = await decide(models(f"http://127.0.0.1:{s.getsockname()[1]}", timeout=0.2))
    assert result.decision.is_fallback
    assert await save(dsn, [call], secrets={}) == []
    rows = await load(dsn, call.call_id)
    assert rows and all(r["status"] is None and r["answer"] is None and r["body"] for r in rows)


async def test_keys_never_reach_the_store(provider, dsn) -> None:
    server = provider(lambda path, body: claude(text(answer())))
    call, _, _ = await decide(models(server.url))
    assert any(FAKE_KEY in str(headers) for _, _, headers in server.received), "the key did travel, in a header"
    # The same key inside a text: the content is withheld, the hash and the reason are kept.
    leaky = {**PAYLOAD, "feed": [{"from": "X", "text": f"look: {FAKE_KEY}"}]}
    leaked, result, _ = await decide(models(server.url), payload=leaky)
    warnings = await save(dsn, [call, leaked], secrets={"DEMO_API_KEY": FAKE_KEY.encode()})
    assert warnings == ["CAUT-04: input withheld, it holds the value of DEMO_API_KEY"]
    (row,) = await load(dsn, leaked.call_id)
    assert row["content"] == "withheld" and row["body"] is None and row["first_user_sha256"] == result.input_hash
    conn = await asyncpg.connect(dsn)
    everything = str(await conn.fetch("SELECT * FROM model_request"))
    parts = [r["data"] for r in await conn.fetch("SELECT data FROM text_part")]
    await conn.close()
    assert FAKE_KEY not in everything and not any(FAKE_KEY.encode() in zlib.decompress(p) for p in parts)


def test_the_guard_knows_our_secrets_and_the_common_shapes() -> None:
    env = {"R2_SECRET_ACCESS_KEY": "a-long-enough-value", "DATABASE_URL": "postgresql://kzai:pw-of-the-db@h/kzai",
           "SHORT_KEY": "abc", "KZAI_ENV": "server-environment"}
    assert set(secret_values(env)) == {"R2_SECRET_ACCESS_KEY", "DATABASE_URL"}
    assert find_secret(b"x pw-of-the-db x", secret_values(env)) == "holds the value of DATABASE_URL"
    assert "Anthropic" in find_secret(b"sk-ant-" + b"a" * 30, {})
    assert find_secret(json.dumps(PAYLOAD).encode(), secret_values(env)) is None


async def test_only_the_owner_can_read(cluster, dsn) -> None:
    for role in ("api_role", "readonly_role"):
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await asyncpg.connect(cluster(role, "kzai_inputs"))
        # Why a database of its own: the same table inside `kzai` would be open to both.
        conn = await asyncpg.connect(cluster(role, "kzai"))
        assert await conn.fetchval("SELECT count(*) FROM model_request") == 0
        await conn.close()


async def test_a_changed_or_missing_part_is_noticed(provider, dsn) -> None:
    server = provider(lambda path, body: claude(text(answer())))
    call, _, _ = await decide(models(server.url))
    await save(dsn, [call], secrets={})
    conn = await asyncpg.connect(dsn)
    sha = await conn.fetchval("SELECT body_parts[1] FROM model_request")
    good = await conn.fetchval("SELECT data FROM text_part WHERE sha256 = $1", sha)
    await conn.execute("UPDATE text_part SET data = $2 WHERE sha256 = $1", sha, zlib.compress(zlib.decompress(good) + b" "))
    with pytest.raises(DamagedRecord, match="does not match"):
        await load(dsn, call.call_id)
    await conn.execute("DELETE FROM text_part WHERE sha256 = $1", sha)
    with pytest.raises(DamagedRecord, match="missing"):
        await load(dsn, call.call_id)
    await conn.close()


async def test_deleting_one_call_keeps_the_others_whole(provider, dsn) -> None:
    server = provider(lambda path, body: claude(text(answer())))
    model = models(server.url)
    (gone, _, _), (kept, _, _) = [await decide(model, code) for code in ("CAUT-04", "FOMO-03")]
    await save(dsn, [gone, kept], secrets={})
    assert await delete_content(dsn, [gone.call_id], "asked for by the owner") > 0
    (row,) = await load(dsn, gone.call_id)
    assert row["content"] == "deleted" and row["body"] is None and row["body_sha256"] == sha256(server.bodies[0])
    assert (await load(dsn, kept.call_id))[0]["body"] == server.bodies[1]


@pytest.mark.parametrize("body", [
    b"", b"not json", b'{"a": 1}', b"\xff\xfe", json.dumps({"system": PAPER["macro_economic"] * 3}).encode(),
    json.dumps({"system": "x" * 5000, "messages": ["x" * 5000, "\n\n---\n\n" * 400]}, ensure_ascii=False).encode(),
])
def test_cutting_never_changes_a_byte(body) -> None:
    assert b"".join(split(body)) == body
