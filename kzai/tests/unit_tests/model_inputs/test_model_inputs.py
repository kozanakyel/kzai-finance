"""Shortcut #71 on a fixed example: what is stored is what was sent. No paid call, no live system."""
from __future__ import annotations

import asyncio
import json
import socket
import uuid
import zlib

import asyncpg
import pytest

from app.infra.llm import recorder
from app.infra.model_inputs.guard import find_secret, secret_values
from app.infra.model_inputs.parts import sha256, split
from app.infra.model_inputs.store import (
    DamagedRecord,
    create_database,
    database_status,
    delete_content,
    find,
    first_user_text,
    load,
    save,
    system_text,
)
from app.people.decide_prompt import build_decide_user_prompt
from tests.unit_tests.model_inputs.fake_provider import (
    OVERLOADED,
    FakeProvider,
    claude,
    deepseek,
    text,
    tool_use,
)
from tests.unit_tests.model_inputs.fixture_day import (
    DAY,
    FAKE_KEY,
    PAPER,
    PAYLOAD,
    answer,
    decide,
    models,
)

pytestmark = pytest.mark.free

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


async def test_every_request_comes_back_byte_for_byte(provider, address) -> None:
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
    assert await save(address, [call], secrets={}) == []

    rows = await load(address, call.call_id)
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


async def test_the_backup_model_gets_its_own_record(provider, address) -> None:
    server = provider(lambda path, body: OVERLOADED if path.endswith("/messages") else deepseek(answer()))
    call, result, system = await decide(models(server.url))
    assert result.decision.answered_by == "deepseek:deepseek-flash"
    assert await save(address, [call], secrets={}) == []
    rows = await load(address, call.call_id)
    assert [r["body"] for r in rows] == server.bodies
    assert [r["kind"] for r in rows] == ["first", "retry", "retry", "backup"]
    assert rows[-1]["model_asked"] == rows[-1]["model_answered"] == "deepseek-flash"
    assert system_text(json.loads(rows[-1]["body"])) == system
    assert rows[-1]["first_user_sha256"] == result.input_hash


async def test_38_people_at_once_do_not_mix(provider, address) -> None:
    server = provider(lambda path, body: claude(text(answer())))
    model = models(server.url)
    codes = [f"CAUT-{i:02d}" for i in range(1, 12)] + [f"FOMO-{i:02d}" for i in range(1, 10)]
    people = [(c, {**PAYLOAD, "asset": {"symbol": s}}) for c in codes for s in ("BTCUSDT", "ETHUSDT")][:38]
    done = await asyncio.gather(*(decide(model, code, payload) for code, payload in people))
    assert await save(address, [call for call, _, _ in done], secrets={}) == []
    for (code, _), (call, result, system) in zip(people, done):
        (row,) = await load(address, call.call_id)
        assert row["persona_code"] == code and row["first_user_sha256"] == result.input_hash
        assert system_text(json.loads(row["body"])) == system
    conn = await asyncpg.connect(address)
    whole, kept = await conn.fetchrow("SELECT (SELECT sum(body_bytes) FROM model_request), (SELECT sum(n_bytes) FROM text_part)")
    await conn.close()
    assert kept < whole / 2, "shared rules, lives and pages are stored once"


async def test_a_failed_store_costs_a_warning_and_not_the_decision(provider, address, monkeypatch) -> None:
    lost = ["The full model input of 1 of 1 decision(s) was not kept"]
    server = provider(lambda path, body: claude(text(answer())))
    call, result, _ = await decide(models(server.url))
    assert result.decision.action.value == "SELL"

    with socket.socket() as s:                       # nobody listens here
        s.bind(("127.0.0.1", 0))
        assert await save(f"postgresql://kzai@127.0.0.1:{s.getsockname()[1]}/kzai_inputs", [call], secrets={}) == lost
    with socket.socket() as s:                       # answers the phone and says nothing
        s.bind(("127.0.0.1", 0))
        s.listen()
        silent = f"postgresql://kzai@127.0.0.1:{s.getsockname()[1]}/kzai_inputs"
        assert await asyncio.wait_for(save(silent, [call], secrets={}, timeout_s=0.5), 5) == lost

    def broken(*args, **kwargs):
        raise RuntimeError("recorder is broken")

    monkeypatch.setattr(recorder, "Exchange", broken)
    call, result, _ = await decide(models(server.url))
    assert result.decision.action.value == "SELL" and not result.decision.is_fallback
    assert await save(address, [call], secrets={}) == lost


async def test_before_the_database_exists_nothing_is_kept_and_nothing_is_said(provider, cluster, address) -> None:
    """The release may be live before the owner has the database made."""
    server = provider(lambda path, body: claude(text(answer())))
    call, _, _ = await decide(models(server.url))
    assert await save(cluster("kzai", "not_made_inputs"), [call], secrets={}) == []


async def test_a_call_that_never_got_an_answer_is_still_on_record(address) -> None:
    async def hang_up(reader, writer) -> None:
        writer.close()

    server = await asyncio.start_server(hang_up, "127.0.0.1", 0)
    call, result, _ = await decide(models(f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}"))
    server.close()
    assert result.decision.is_fallback
    assert await save(address, [call], secrets={}) == []
    rows = await load(address, call.call_id)
    assert rows and all(r["status"] is None and r["answer"] is None and r["body"] for r in rows)


def test_the_hook_survives_a_new_event_loop(provider) -> None:
    """PydanticAI gives a provider a new HTTP client on a new loop; the new one records as well."""
    server = provider(lambda path, body: claude(text(answer())))
    model = models(server.url)
    calls = [asyncio.run(decide(model))[0] for _ in range(2)]
    assert [[x.body for x in c.exchanges] for c in calls] == [[b] for b in server.bodies]


def test_the_live_models_carry_the_hook(monkeypatch) -> None:
    from app.infra.llm import persona_agent

    monkeypatch.setattr(persona_agent, "_MODELS", {})
    for name in ("anthropic_api_key", "deepseek_api_key", "openai_api_key"):
        monkeypatch.setattr(persona_agent.settings, name, "test-key")
    pair = persona_agent.persona_model("anthropic:claude-haiku-5-5").models
    for model in (*pair, persona_agent.persona_model("openai:gpt-5-mini"), persona_agent.persona_model("deepseek:deepseek-flash")):
        client = model.client._client
        assert recorder._on_request in client.event_hooks["request"] and recorder._on_response in client.event_hooks["response"]


async def test_nothing_is_recorded_outside_a_recording(provider) -> None:
    from app.infra.llm.persona_agent import run_agent

    server = provider(lambda path, body: claude(text("ok")))
    assert (await run_agent(models(server.url), "s", "u", max_tokens=100)).text == "ok"
    assert recorder._CURRENT.get() is None


async def test_keys_never_reach_the_store(provider, address) -> None:
    server = provider(lambda path, body: claude(text(answer())))
    call, _, _ = await decide(models(server.url))
    assert any(FAKE_KEY in str(headers) for _, _, headers in server.received), "the key did travel, in a header"
    # The same key inside a text: the content is withheld, the hash and the reason are kept.
    leaky = {**PAYLOAD, "feed": [{"from": "X", "text": f"look: {FAKE_KEY}"}]}
    leaked, result, _ = await decide(models(server.url), payload=leaky)
    warnings = await save(address, [call, leaked], secrets={"DEMO_API_KEY": FAKE_KEY.encode()})
    assert warnings == ["The full model input of 1 of 2 decision(s) was not kept"], "public: it does not say why"
    (row,) = await load(address, leaked.call_id)
    assert row["content_note"] == "holds the value of DEMO_API_KEY"
    assert row["content"] == "withheld" and row["body"] is None and row["first_user_sha256"] == result.input_hash
    conn = await asyncpg.connect(address)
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


async def test_only_the_owner_can_read(cluster, address) -> None:
    for role in ("api_role", "readonly_role"):
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await asyncpg.connect(cluster(role, "kzai_inputs"))
        # Why a database of its own: the same table inside `kzai` would be open to both.
        conn = await asyncpg.connect(cluster(role, "kzai"))
        assert await conn.fetchval("SELECT count(*) FROM model_request") == 0
        await conn.close()


async def test_making_the_database_again_changes_nothing_and_closes_it_again(cluster, provider, address) -> None:
    server = provider(lambda path, body: claude(text(answer())))
    call, _, _ = await decide(models(server.url), run_id=RUN)
    await save(address, [call], secrets={})
    conn = await asyncpg.connect(address)
    await conn.execute("GRANT CONNECT ON DATABASE kzai_inputs TO PUBLIC")
    assert (await database_status(address))["others_who_can_open_it"] == ["api_role", "readonly_role"]
    await conn.close()
    await create_database(address)
    status = await database_status(address)
    assert status["others_who_can_open_it"] == [] and status["decisions"] == 1
    (row,) = await find(address, DAY, "BTCUSDT", "CAUT-04")
    assert (row["run_id"], row["call_id"], row["requests"]) == (RUN, call.call_id, 1)
    with pytest.raises(ValueError, match="refusing"):
        await create_database(cluster("kzai", "kzai"))


async def test_a_changed_or_missing_part_is_noticed(provider, address) -> None:
    server = provider(lambda path, body: claude(text(answer())))
    call, _, _ = await decide(models(server.url))
    await save(address, [call], secrets={})
    conn = await asyncpg.connect(address)
    sha = await conn.fetchval("SELECT body_parts[1] FROM model_request")
    good = await conn.fetchval("SELECT data FROM text_part WHERE sha256 = $1", sha)
    await conn.execute("UPDATE text_part SET data = $2 WHERE sha256 = $1", sha, zlib.compress(zlib.decompress(good) + b" "))
    with pytest.raises(DamagedRecord, match="does not match"):
        await load(address, call.call_id)
    await conn.execute("DELETE FROM text_part WHERE sha256 = $1", sha)
    with pytest.raises(DamagedRecord, match="missing"):
        await load(address, call.call_id)
    await conn.close()


async def test_deleting_one_call_keeps_the_others_whole(provider, address) -> None:
    server = provider(lambda path, body: claude(text(answer())))
    model = models(server.url)
    (gone, _, _), (kept, _, _) = [await decide(model, code) for code in ("CAUT-04", "FOMO-03")]
    await save(address, [gone, kept], secrets={})
    assert await delete_content(address, [gone.call_id], "asked for by the owner") > 0
    (row,) = await load(address, gone.call_id)
    assert row["content"] == "deleted" and row["body"] is None and row["body_sha256"] == sha256(server.bodies[0])
    assert (await load(address, kept.call_id))[0]["body"] == server.bodies[1]


@pytest.mark.parametrize("body", [
    b"", b"not json", b'{"a": 1}', b"\xff\xfe", json.dumps({"system": PAPER["macro_economic"] * 3}).encode(),
    json.dumps({"system": "x" * 5000, "messages": ["x" * 5000, "\n\n---\n\n" * 400]}, ensure_ascii=False).encode(),
])
def test_cutting_never_changes_a_byte(body) -> None:
    assert b"".join(split(body)) == body
