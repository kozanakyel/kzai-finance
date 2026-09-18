"""One persona, one call, never raises (plan 015).

The agent owns its own service instance so token usage is read per call rather
than off a client shared by 36 concurrent personas. It hashes the exact input it
sent, so a stored day can be re-run and diffed against what the model saw.
"""
from __future__ import annotations

import hashlib
import time

from ai.config.ai_settings import AI_SETTINGS
from ai.config.crowd_config import estimate_cost_usd
from ai.prompts.simulation.persona_prompts import (
    PERSONA_SYSTEM_PROMPTS,
    build_persona_user_prompt,
)
from ai.services.simulation.persona_decision_service import PersonaDecisionService
from core.domain.crowd import OrderSide, Persona, PersonaDecision
from infra.libs.logger import get_logger
from infra.libs.tracing import trace

logger = get_logger("ai.agents.simulation.persona")


class PersonaCallResult:
    __slots__ = ("decision", "input_hash", "latency_s", "tokens_in", "tokens_out", "cost_usd")

    def __init__(
        self,
        decision: PersonaDecision,
        input_hash: str,
        latency_s: float,
        tokens_in: int,
        tokens_out: int,
        cost_usd: float,
    ) -> None:
        self.decision = decision
        self.input_hash = input_hash
        self.latency_s = latency_s
        self.tokens_in = tokens_in
        self.tokens_out = tokens_out
        self.cost_usd = cost_usd


class PersonaAgent:
    def __init__(self, persona: Persona, service: PersonaDecisionService | None = None) -> None:
        self.persona = persona
        system_prompt = PERSONA_SYSTEM_PROMPTS[persona.archetype]
        if service is None:
            config = AI_SETTINGS.persona_config(persona.model_key)
            if persona.reasoning_effort:
                config = config.model_copy(update={"reasoning_effort": persona.reasoning_effort})
            service = PersonaDecisionService(config, system_prompt)
        self._service = service

    async def run(self, payload: dict) -> PersonaCallResult:
        persona = self.persona
        async with trace(
            name=f"persona {persona.persona_code}",
            run_type="chain",
            tags=["persona", persona.archetype, persona.model_key],
            inputs={"persona": persona.persona_code, "archetype": persona.archetype, "model": persona.model_key},
            metadata={"persona": persona.persona_code, "archetype": persona.archetype, "model": persona.model_key},
        ) as span:
            result = await self._run(payload)
            span.set(
                outputs={
                    "action": result.decision.action.value,
                    "trigger": result.decision.trigger,
                    "size_pct": result.decision.size_pct,
                    "confidence": result.decision.confidence,
                    "is_fallback": result.decision.is_fallback,
                    "fallback_reason": result.decision.fallback_reason,
                    "tokens_in": result.tokens_in,
                    "tokens_out": result.tokens_out,
                    "cost_usd": result.cost_usd,
                    "latency_s": result.latency_s,
                    "input_hash": result.input_hash,
                }
            )
            return result

    async def _run(self, payload: dict) -> PersonaCallResult:
        prompt = build_persona_user_prompt(payload)
        input_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        started = time.monotonic()
        try:
            decision = await self._service.execute(prompt)
        except Exception as exc:  # noqa: BLE001 - a persona never sinks the crowd
            logger.warning(
                {
                    "message": "persona_call_failed",
                    "persona": self.persona.persona_code,
                    "model": self.persona.model_key,
                    "error": str(exc)[:300],
                }
            )
            decision = PersonaDecision(
                trigger="none",
                action=OrderSide.HOLD,
                size_pct=0.0,
                confidence=0.0,
                journal="",
                is_fallback=True,
                fallback_reason=str(exc)[:200],
            )
        latency = time.monotonic() - started
        usage = self._service.last_usage() if not decision.is_fallback else {}
        tokens_in = int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0)
        tokens_out = int(usage.get("output_tokens") or usage.get("completion_tokens") or 0)
        cost = estimate_cost_usd(self.persona.model_key, tokens_in, tokens_out)
        return PersonaCallResult(decision, input_hash, round(latency, 3), tokens_in, tokens_out, cost)

    async def aclose(self) -> None:
        client = getattr(self._service.config.service, "client", None)
        closer = getattr(client, "close", None) or getattr(client, "aclose", None)
        if callable(closer):
            try:
                result = closer()
                if hasattr(result, "__await__"):
                    await result
            except Exception:  # noqa: BLE001
                pass
