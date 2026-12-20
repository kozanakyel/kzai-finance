"""The scope gate: before a member's message reaches Kirke, Jev reads it and picks whether it is Kirke's
kind of question (markets, crowd behaviour, KZAI, the research around them) and the language it is in.

Jev is TypeSafe's decision model through OpenRouter (role ``guard`` in config/models.yaml, the same model
as the site's door guard). It writes no text: it returns a pick per field with a probability. A message
picked "no" with at least ``settings.studio_scope_reject_at`` gets a fixed answer in the member's
language (``REFUSALS``), streamed like a turn and kept in the chat, with no Kirke run and no other model
cost. A message Jev could not read goes to Kirke (the gate fails open); Kirke's own instructions carry
the same scope rule.

    check(text, previous)   Jev's reading of one message: {"ok", "in_scope", "p_out", "language", "cost_usd", "reject"}
    refusal(language)        the fixed answer in that language (English when there is none)
    gated(member)            whether this member's messages pass the gate (settings.studio_scope_guard)
"""
from __future__ import annotations

import os
from typing import Any, Literal

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from pydantic import BaseModel, Field  # noqa: E402

from app.config.settings import settings  # noqa: E402
from app.infra.tracing import trace  # noqa: E402

JEV_INPUT_USD_PER_M = 0.042       # OpenRouter's listed input price for Jev; output tokens are free
MAX_CHARS = 4_000                 # Jev reads the start of a long message; the scope shows in it

Language = Literal["en", "tr", "de", "fr", "es", "it", "pt", "nl", "ru", "ar", "zh", "ja", "ko", "other"]


class Scope(BaseModel):
    in_scope: Literal["yes", "no"] = Field(description=(
        "yes when the message belongs in a chat about markets and crowd behaviour (Bitcoin, crypto, other markets, "
        "the economy that moves them, behavioural finance, KZAI's simulated crowd, research on these, small analysis "
        "code for market data, greetings and follow-ups, questions about Studio); no for homework, general programming, "
        "essays, translations and other unrelated topics"))
    language: Language = Field(description="the language the message is written in (ISO 639-1 code); other for any language not listed")


REFUSALS: dict[str, str] = {
    "en": "I'm Kirke: I work on markets and crowd behaviour, so this is outside my scope. What would you like to ask about the market?",
    "tr": "Ben Kirke: piyasalar ve kalabalık davranışı üzerine çalışıyorum, bu konu kapsamımın dışında. Piyasayla ilgili ne sormak istersin?",
    "de": "Ich bin Kirke: Ich arbeite zu Märkten und Herdenverhalten, das liegt außerhalb meines Bereichs. Was möchtest du über den Markt wissen?",
    "fr": "Je suis Kirke : je travaille sur les marchés et le comportement des foules, cette demande sort de mon domaine. Que voulez-vous savoir sur le marché ?",
    "es": "Soy Kirke: trabajo sobre mercados y comportamiento de masas, así que esto queda fuera de mi ámbito. ¿Qué te gustaría preguntar sobre el mercado?",
    "it": "Sono Kirke: lavoro sui mercati e sul comportamento delle folle, quindi questo è fuori dal mio ambito. Cosa vorresti chiedere sul mercato?",
    "pt": "Sou a Kirke: trabalho com mercados e comportamento de multidões, por isso isto está fora do meu âmbito. O que gostaria de perguntar sobre o mercado?",
    "nl": "Ik ben Kirke: ik werk aan markten en kuddegedrag, dit valt buiten mijn terrein. Wat wil je over de markt vragen?",
    "ru": "Я Kirke: я работаю с рынками и поведением толпы, поэтому это вне моей темы. Что вы хотели бы спросить о рынке?",
    "ar": "أنا Kirke: أعمل على الأسواق وسلوك الحشود، لذا هذا خارج نطاقي. ماذا تودّ أن تسأل عن السوق؟",
    "zh": "我是 Kirke：我研究市场和群体行为，这个问题不在我的范围内。关于市场，你想问些什么？",
    "ja": "私は Kirke です。市場と群衆の行動を研究しているため、これは私の対象外です。市場について何を聞きたいですか？",
    "ko": "저는 Kirke입니다. 시장과 군중 행동을 연구하기 때문에 이 질문은 제 범위 밖입니다. 시장에 대해 무엇을 묻고 싶으신가요?",
}


def refusal(language: str | None) -> str:
    return REFUSALS.get(language or "en", REFUSALS["en"])


def gated(member: Any) -> bool:
    """``all``: every member's messages pass the gate; ``guests``: only guests'; ``off``: none."""
    mode = settings.studio_scope_guard
    if mode == "off":
        return False
    if mode == "guests":
        return getattr(member, "role", "owner") == "guest"
    return True


def scope_agent():
    """agents/scope/: its instructions and its model (role ``guard``, Jev)."""
    from app.agents.registry import build_agent

    return build_agent("scope")


def scope_model() -> str:
    """The gate's model as a turn's bill records it, e.g. ``openrouter:typesafe/jev-1.14``."""
    from app.agents.registry import model_key

    return model_key("scope")


def _prompt(text: str, previous: str | None) -> str:
    out = ""
    if previous:
        out += f"The previous message of the chat (context only):\n\"{previous[:600]}\"\n\n"
    return out + f"The message:\n\"{text[:MAX_CHARS]}\""


async def check(text: str, previous: str | None = None) -> dict[str, Any]:
    """Jev's reading of one message. Never raises: a gate that could not read the message lets it through."""
    async with trace("scope check", run_type="llm", inputs={"message": text[:MAX_CHARS], "previous": previous}) as span:
        try:
            result = await scope_agent().run(_prompt(text, previous))
        except Exception as exc:  # noqa: BLE001 - the member's question matters more than the gate
            reading = {"ok": False, "reject": False, "error": f"{type(exc).__name__}: {exc}"[:300]}
            span.set(outputs=reading)
            return reading
        details = result.response.provider_details or {}
        dists = details.get("probabilities") if isinstance(details, dict) else None
        dists = dists if isinstance(dists, dict) else {}
        usage = result.usage
        cost = float(getattr(usage, "cost", None) or 0.0) or int(usage.input_tokens or 0) * JEV_INPUT_USD_PER_M / 1_000_000
        picked = result.output
        scope_dist = dists.get("in_scope") if isinstance(dists.get("in_scope"), dict) else {}
        # Without a distribution the pick itself is all there is; it counts as sure.
        p_out = float(scope_dist.get("no", 1.0 if picked.in_scope == "no" else 0.0))
        reading = {"ok": True, "in_scope": picked.in_scope, "p_out": round(p_out, 3), "language": picked.language,
                   "cost_usd": round(cost, 6),
                   "reject": picked.in_scope == "no" and p_out >= settings.studio_scope_reject_at}
        span.set(outputs=reading)
        return reading


__all__ = ["REFUSALS", "Scope", "check", "gated", "refusal", "scope_model"]
