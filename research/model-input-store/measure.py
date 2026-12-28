"""How much space would the real nights take? Replays an archive of real decisions into a throwaway store.

    INPUT_ARCHIVE=<folder of the Shortcut #62 archive> PYTHONPATH=.:tests:../../kzai python measure.py

The user prompts, tool results and answers are the recorded ones. The system prompts were never recorded, so
they are rebuilt here from the repo and the stored memories: good for their size, not proof of their text.
The thinking the provider sends back was not recorded either; it is filled with text of the billed length.
No paid call: the provider is the local fake one. The archive is private; only sizes are printed."""
from __future__ import annotations

import asyncio
import gzip
import json
import os
import time
import zlib
from collections import defaultdict
from datetime import date
from pathlib import Path
from uuid import uuid4

import asyncpg
import httpx2
from app.config.ai_settings import AI_SETTINGS
from app.crowd.population import home_to_persona, load_home, load_judgement_stack
from app.infra.services.tracing import tracing_disabled
from app.people.decide_service import PersonaDecideService
from app.people.memory import memory_layers
from app.people.models import PersonMemory
from app.people.tools import tool_schemas
from fake_provider import FakeProvider, claude, text, tool_use
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.providers.anthropic import AnthropicProvider
from temp_postgres import temp_postgres

from modelinputs.capture import Call, attach, recording
from modelinputs.store import load, save

ARCHIVE = Path(os.environ["INPUT_ARCHIVE"])
STACK = load_judgement_stack("crowd-v3")


def rows(name: str) -> list[dict]:
    with gzip.open(ARCHIVE / name, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


class Recorded:
    """Stands in for ToolRunner: gives back what the tool returned on the night."""

    def __init__(self, outputs: list[str]) -> None:
        self.outputs = list(outputs)

    async def call(self, name: str, arguments: dict) -> str:
        return self.outputs.pop(0)


async def replay(model, d: dict, memories: list[PersonMemory]) -> Call:
    persona = home_to_persona(load_home("crowd-v3", d["persona_code"]))
    weeks, months = memory_layers(memories)
    system = STACK.system_prompt(persona, weeks=weeks or None, months=months or None)
    tools = tool_schemas(None, True, [k for k in (json.loads(d["user_prompt"])["my_pages"] or {})])
    names = {t["function"]["name"] for t in tools}
    used = {t["tool"] for t in d["tool_calls"]}
    tools += [{"function": {"name": name, "description": ""}} for name in sorted(used - names)]
    service = PersonaDecideService(AI_SETTINGS.persona_config("anthropic:claude-haiku-5-5"), system,
                                   tool_runner=Recorded([t["output"] for t in d["tool_calls"]]), tool_schemas=tools,
                                   model_key="anthropic:claude-haiku-5-5", model=model)
    call = Call("crowd-v3", d["persona_code"], d["symbol"], d["market_day"], "decide", "020",
                input_hash=d["db_input_hash"], code_version="measure")
    with recording(call):
        await service.execute(d["user_prompt"])
    return call


async def main() -> None:
    decisions = rows("decide-calls.jsonl.gz")
    by_hash = {d["user_prompt"]: d for d in decisions}
    memories = defaultdict(list)
    for m in rows("raw/db-memories-and-beliefs.jsonl.gz"):
        if m["src"] == "person_memories" and date.fromisoformat(m["period_end"]) < date(2026, 12, 23):
            memories[m["persona_code"], m["symbol"]].append(PersonMemory(**{k: v for k, v in m.items() if k != "src"}))

    def reply(path: str, body: dict):
        first = body["messages"][0]["content"]
        prompt = first if isinstance(first, str) else first[0]["text"]
        d = by_hash[prompt]
        step = sum(m["role"] == "assistant" for m in body["messages"])
        if step < len(d["tool_calls"]):
            t = d["tool_calls"][step]
            return claude(tool_use(t["tool"], json.loads(t["input"])) | {"id": f"toolu_{step}"}, stop="tool_use")
        thought = max(0, d["usage"]["output"] * 4 - len(d["answer"]))
        return claude({"type": "thinking", "thinking": prompt[2000:2000 + thought], "signature": "x"}, text(d["answer"]))

    server = FakeProvider(reply)
    client = attach(httpx2.AsyncClient(timeout=30))
    model = AnthropicModel("claude-haiku-5-5", provider=AnthropicProvider(api_key="none", base_url=server.url, http_client=client))
    with temp_postgres() as address:
        dsn = address("kzai", "kzai_inputs")
        admin = await asyncpg.connect(address("kzai", "postgres"))
        await admin.execute("CREATE DATABASE kzai_inputs")
        await admin.close()
        conn = await asyncpg.connect(dsn)
        await conn.execute((Path(__file__).parent / "schema.sql").read_text())
        size = "SELECT pg_total_relation_size('text_part') + pg_total_relation_size('model_request')"
        empty = await conn.fetchval(size)
        bodies: list[bytes] = []
        for night in sorted({d["market_day"] for d in decisions}):
            tonight = [d for d in decisions if d["market_day"] == night]
            calls = []
            for i in range(0, len(tonight), 10):              # ten at once, as in the live run
                calls += await asyncio.gather(*(replay(model, d, memories[d["persona_code"], d["symbol"]]) for d in tonight[i:i + 10]))
            run = uuid4()
            for c in calls:
                c.run_id = run
            started = time.perf_counter()
            problems = await save(dsn, calls, secrets={})
            took = time.perf_counter() - started
            await conn.execute("VACUUM ANALYZE")
            sent = [x.body for c in calls for x in c.exchanges]
            bodies += sent
            same = 0
            for c in calls:
                back = await load(dsn, c.call_id)
                same += [r["body"] for r in back] == [x.body for x in c.exchanges] and back[0]["first_user_sha256"] == c.input_hash
            total = await conn.fetchval(size) - empty
            print(json.dumps({"night": night, "decisions": len(calls), "requests": len(sent), "problems": problems,
                              "read_back_identical_and_hash_matches": same, "save_seconds": round(took, 2),
                              "sent_mb": round(sum(map(len, sent)) / 1e6, 2),
                              "each_body_zipped_mb": round(sum(len(zlib.compress(b, 9)) for b in sent) / 1e6, 2),
                              "table_total_mb_so_far": round(total / 1e6, 2)}))
        kinds = await conn.fetch("SELECT kind, count(*) FROM model_request GROUP BY 1")
        answers = await conn.fetchval("SELECT sum(length(data)) FROM text_part WHERE sha256 IN (SELECT unnest(answer_parts) FROM model_request)")
        print({r["kind"]: r["count"] for r in kinds}, "answers_mb", round(answers / 1e6, 2),
              "received_equals_recorded", sorted(server.bodies) == sorted(bodies))
        await conn.close()
    server.close()


if __name__ == "__main__":
    with tracing_disabled():
        asyncio.run(main())
