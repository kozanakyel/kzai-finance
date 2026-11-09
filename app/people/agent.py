"""One persona, one call, never raises.

The agent owns its own service instance so token usage is read per call rather
than off a client shared by many concurrent personas. It hashes the exact input it
sent, so a stored day can be re-run and diffed against what the model saw.

Two modes:
* **checklist**: the archetype system prompt from
  ``persona_prompts.py``, the seven-block user message, a named trigger back.
* **judgement**: the six-layer stack from the person's home folder
  plus the ``decide`` task, the ten-block user message, evidence + read + conviction
  back. The validator checks the evidence against the input; an ungrounded answer gets
  exactly one repair turn and is then recorded as a flagged HOLD with the reason.
"""
from __future__ import annotations

import hashlib
import time

from app.config.ai_settings import AI_SETTINGS
from app.config.pricing import usage_cost
from app.finance.models import OrderSide
from app.infra.services.tracing import trace
from app.people.checklist_prompts import (
    PERSONA_SYSTEM_PROMPTS,
    build_persona_user_prompt,
)
from app.people.checklist_service import PersonaDecisionService
from app.people.decide_prompt import build_decide_user_prompt
from app.people.decide_service import PersonaDecideService, UngroundedAnswer
from app.people.models import Persona, PersonaDecision
from app.people.stack import build_repair_prompt
from app.people.validator import ungrounded_hold
from app.shared.logger import get_logger

logger = get_logger("app.people.agent")


class PersonaCallResult:
    __slots__ = ("decision", "input_hash", "latency_s", "tokens_in", "tokens_out", "cost_usd", "n_turns")

    def __init__(
        self,
        decision: PersonaDecision,
        input_hash: str,
        latency_s: float,
        tokens_in: int,
        tokens_out: int,
        cost_usd: float,
        n_turns: int = 1,
    ) -> None:
        self.decision = decision
        self.input_hash = input_hash
        self.latency_s = latency_s
        self.tokens_in = tokens_in
        self.tokens_out = tokens_out
        self.cost_usd = cost_usd
        self.n_turns = n_turns


def _fallback(reason: str) -> PersonaDecision:
    return PersonaDecision(
        trigger="none", action=OrderSide.HOLD, size_pct=0.0, confidence=0.0, journal="",
        is_fallback=True, fallback_reason=reason[:200],
    )


class _NoService:
    """The service of a person whose model provider has no adapter: every call fails
    with the reason, so ``_run`` records the person as a flagged HOLD."""

    config = None

    def __init__(self, reason: str) -> None:
        self.reason = reason

    async def execute(self, prompt: str) -> PersonaDecision:
        raise ValueError(self.reason)

    def last_usage(self) -> dict:
        return {}


class PersonaAgent:
    def __init__(
        self,
        persona: Persona,
        service: PersonaDecisionService | PersonaDecideService | None = None,
        *,
        system_prompt: str | None = None,
        judgement: bool = False,
        tool_runner=None,
        tool_schemas: list[dict] | None = None,
    ) -> None:
        self.persona = persona
        self.judgement = judgement
        self.tool_runner = tool_runner
        if service is None:
            try:
                config = AI_SETTINGS.persona_config(persona.model_key)
            except ValueError as exc:
                # A row naming a provider that is gone (groq since 2026-10-08; crowd-v1 and
                # stored rows still say it): this person is a flagged HOLD, the day runs.
                service = _NoService(str(exc))
            else:
                if persona.reasoning_effort:
                    config = config.model_copy(update={"reasoning_effort": persona.reasoning_effort})
                if judgement:
                    if not system_prompt:
                        raise ValueError("a judgement agent needs the assembled system prompt")
                    service = PersonaDecideService(config, system_prompt, tool_runner=tool_runner,
                                                   tool_schemas=tool_schemas, model_key=persona.model_key)
                else:
                    service = PersonaDecisionService(config, PERSONA_SYSTEM_PROMPTS[persona.archetype])
        self._service = service

    async def run(self, payload: dict) -> PersonaCallResult:
        persona = self.persona
        async with trace(
            name=f"persona {persona.persona_code}",
            run_type="chain",
            tags=["persona", persona.archetype, persona.model_key, "judgement" if self.judgement else "checklist"],
            inputs={"persona": persona.persona_code, "archetype": persona.archetype, "model": persona.model_key},
            metadata={"persona": persona.persona_code, "archetype": persona.archetype, "model": persona.model_key,
                      "subtype": persona.subtype, "mode": "judgement" if self.judgement else "checklist"},
        ) as span:
            result = await self._run(payload)
            d = result.decision
            span.set(
                outputs={
                    "action": d.action.value,
                    "trigger": d.trigger,
                    "read": d.read,
                    "conviction": d.conviction,
                    "size_pct": d.size_pct,
                    "confidence": d.confidence,
                    "grounding_ok": d.grounding_ok,
                    "n_evidence": len(d.evidence),
                    "is_fallback": d.is_fallback,
                    "fallback_reason": d.fallback_reason,
                    "n_turns": result.n_turns,
                    "n_tool_calls": len(self.tool_runner.calls) if self.tool_runner is not None else 0,
                    "tokens_in": result.tokens_in,
                    "tokens_out": result.tokens_out,
                    "cost_usd": result.cost_usd,
                    "latency_s": result.latency_s,
                    "input_hash": result.input_hash,
                }
            )
            return result

    def _backup_answer(self) -> str:
        """The backup's "provider:model" when it answered the last call, else ""."""
        answered = getattr(self._service, "answered_model", "") or ""
        if answered.startswith("deepseek:"):
            return answered
        llm = getattr(getattr(self._service, "config", None), "service", None)
        return llm.answered_model if getattr(llm, "answered_by_backup", False) else ""

    def _usage(self) -> tuple[int, int]:
        usage = self._service.last_usage()
        return (
            int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0),
            int(usage.get("output_tokens") or usage.get("completion_tokens") or 0),
        )

    async def _run(self, payload: dict) -> PersonaCallResult:
        prompt = build_decide_user_prompt(payload) if self.judgement else build_persona_user_prompt(payload)
        input_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        started = time.monotonic()
        tokens_in = tokens_out = 0
        n_turns = 1
        answered_by = ""
        try:
            decision = await self._service.execute(prompt)
            answered_by = self._backup_answer()
            tokens_in, tokens_out = self._usage()
        except UngroundedAnswer as first:
            answered_by = self._backup_answer()
            tokens_in, tokens_out = self._usage()
            n_turns = 2
            logger.info({"message": "persona_repair_turn", "persona": self.persona.persona_code,
                         "errors": first.result.errors[:3]})
            try:
                decision = await self._service.execute(build_repair_prompt(prompt, first.raw, first.result.errors))
                answered_by = answered_by or self._backup_answer()
                t_in, t_out = self._usage()
                tokens_in, tokens_out = tokens_in + t_in, tokens_out + t_out
            except UngroundedAnswer as second:
                t_in, t_out = self._usage()
                tokens_in, tokens_out = tokens_in + t_in, tokens_out + t_out
                logger.warning({"message": "persona_ungrounded", "persona": self.persona.persona_code,
                                "model": self.persona.model_key, "errors": second.result.errors[:3]})
                decision = ungrounded_hold("; ".join(second.result.errors))
            except Exception as exc:  # noqa: BLE001 - a persona never sinks the crowd
                logger.warning({"message": "persona_call_failed", "persona": self.persona.persona_code,
                                "model": self.persona.model_key, "error": str(exc)[:300]})
                decision = _fallback(str(exc))
        except Exception as exc:  # noqa: BLE001 - a persona never sinks the crowd
            logger.warning(
                {
                    "message": "persona_call_failed",
                    "persona": self.persona.persona_code,
                    "model": self.persona.model_key,
                    "error": str(exc)[:300],
                }
            )
            decision = _fallback(str(exc))
        latency = time.monotonic() - started
        if decision.is_fallback and not decision.fallback_reason.startswith("ungrounded"):
            tokens_in = tokens_out = 0
        if answered_by and not decision.is_fallback:
            decision = decision.model_copy(update={"answered_by": answered_by})
        usage = self._service.last_usage() if tokens_in or tokens_out else {}
        cost = usage_cost(answered_by or self.persona.model_key, usage)
        return PersonaCallResult(decision, input_hash, round(latency, 3), tokens_in, tokens_out, cost, n_turns)

    async def aclose(self) -> None:
        llm = getattr(self._service.config, "service", None)
        client = getattr(llm, "client", None) or llm   # the Claude wrapper closes both its clients
        closer = getattr(client, "close", None) or getattr(client, "aclose", None)
        if callable(closer):
            try:
                result = closer()
                if hasattr(result, "__await__"):
                    await result
            except Exception:  # noqa: BLE001
                pass
