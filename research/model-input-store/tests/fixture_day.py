"""The fixed example: one invented day for CAUT-04, asked through the real decide agent.

The person, the life story and the task are the ones in the repo; the prices, the paper and the posts are
invented. The provider is ``FakeProvider``, so nothing is paid and nothing leaves the machine."""
from __future__ import annotations

import json
from datetime import date

import httpx2
from app.config.ai_settings import AI_SETTINGS
from app.crowd.population import home_to_persona, load_home, load_judgement_stack
from app.people.agent import PersonaAgent
from app.people.decide_service import PersonaDecideService, UngroundedAnswer
from app.people.models import JUDGEMENT_VERSION
from app.people.tools import ToolRunner, ToolSnapshot, tool_schemas
from app.people.validator import ValidationResult
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.models.fallback import FallbackModel
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.anthropic import AnthropicProvider
from pydantic_ai.providers.deepseek import DeepSeekProvider

from modelinputs.capture import Call, attach, recording

POPULATION, DAY = "crowd-v3", date(2026, 12, 1)
FAKE_KEY = "fixture-key-that-only-travels-in-a-header"
STACK = load_judgement_stack(POPULATION)
PAPER = {
    "regulatory_political": "Invented page. A regulator files suit against an exchange; a hearing is set for 14 October. " * 12,
    "macro_economic": "Uydurma sayfa: enflasyon %3,1 geldi, “beklenen” %3,2 idi. Faiz kararı çarşamba — ₿ bekliyor. 📉\n\n---\n\nIkinci bölüm. " * 12,
}
PAYLOAD = {
    "me": {"code": "CAUT-04", "sizes": {"buy": {"light": 3, "normal": 6, "heavy": 9}, "sell": {"light": 6, "normal": 12, "heavy": 20}}},
    "asset": {"symbol": "BTCUSDT", "name": "Bitcoin", "unit": "BTC"},
    "market": {"close": 112345.67, "price_change_24h_pct": -2.4, "rsi": 61.23, "volatility": 3.1},
    "sentiment": {"overall": 0.07, "fed": -0.7},
    "my_pages": PAPER,
    "feed": [{"from": "FOMO-03", "text": "+3.1% and the timeline is green again 🚀 \\ \"adding\"\t</script>\u2028"}],
    "wallet": {"cash_usd": 74421.21, "units": 0.4, "unrealized_pnl_pct": 1.8},
    "my_journal": ["Düşüşü bekliyorum, acelem yok."],
}


def answer(**over) -> str:
    return json.dumps({"evidence": [{"source": "market.rsi", "value": 61.23}], "read": "bearish", "read_note": "A filing is concrete.",
                       "action": "SELL", "conviction": "normal", "journal": "I trim and keep the rest.", **over})


class CheckingService(PersonaDecideService):
    """Today's service checks nothing, so the agent's correction turn never runs in the live crowd. The turn is
    still in ``PersonaAgent`` and an experiment may switch it on; this service does, for one marked answer."""

    async def execute(self, prompt: str):
        decision = await super().execute(prompt)
        if decision.journal == "WRONG":
            raise UngroundedAnswer(answer(journal="WRONG"), ValidationResult(decision=decision, errors=["market.rsi is not 99"]))
        return decision


def models(url: str, timeout: float = 5.0):
    """The live pair, Claude then DeepSeek, on one recording client and pointed at the fake provider."""
    client = attach(httpx2.AsyncClient(timeout=timeout))
    return FallbackModel(
        AnthropicModel("claude-haiku-5-5", provider=AnthropicProvider(api_key=FAKE_KEY, base_url=url, http_client=client)),
        OpenAIChatModel("deepseek-flash", provider=DeepSeekProvider(api_key=FAKE_KEY, base_url=url.replace("127.0.0.1", "localhost"), http_client=client)),
    )


async def decide(model, code: str = "CAUT-04", payload: dict = PAYLOAD, **who) -> tuple[Call, object, str]:
    """One person's decision through the real agent. Returns the recorded call, the result and the system prompt."""
    persona = home_to_persona(load_home(POPULATION, code))
    system = STACK.system_prompt(persona, weeks=["Pazar notum: “sabır”."])
    runner = ToolRunner(ToolSnapshot(day=DAY, digest=PAPER, prices=[], my_days=[], feed=payload.get("feed"), tools=None, live=False), code)
    service = CheckingService(AI_SETTINGS.persona_config("anthropic:claude-haiku-5-5"), system, tool_runner=runner,
                              tool_schemas=tool_schemas(None, True, list(PAPER)), model_key="anthropic:claude-haiku-5-5", model=model)
    call = Call(population_id=POPULATION, persona_code=code, symbol="BTCUSDT", simulation_date=DAY.isoformat(), task="decide",
                prompt_version=JUDGEMENT_VERSION, code_version="fixture", **who)
    with recording(call):
        result = await PersonaAgent(persona, service=service, judgement=True, tool_runner=runner).run(payload)
    call.input_hash = result.input_hash
    return call, result, system
