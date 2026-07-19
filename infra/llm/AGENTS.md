# Infra LLM Guide

## Scope
LLM provider adapters (OpenAI, Perplexity, xAI, Groq, OpenAI vector store). All implement `IChatCompletionModel` from `core/llm/interfaces.py`. These are thin I/O wrappers only.

## Rules
1. **Implement `IChatCompletionModel` for any new adapter** — `create_chat_completion(system, user, model, max_tokens, **kwargs) -> str`.
2. **The GPT-5-mini family forces `temperature=1.0`** inside `_resolve_chat_temperature` — do not pass a `temperature` kwarg for these models; it will be rejected.
3. **Search-tool helper methods default to `max_tool_calls=1`** to cap cost per call. Keep that default.
4. **Which model each service uses is defined in `AI_SETTINGS`, not here.** `XAIService`, `GroqService`, and `openai_vector_store_service` are *not* wired into `AI_SETTINGS` — wire them via a custom `LLMModelServiceConfig` if needed. Do not restate model names in this doc; read `ai/config/ai_settings.py`.
5. **No business logic in adapters** — no prompts, parsing, or retry policy. Keep them thin I/O wrappers.
6. **Result/response schemas here use Pydantic `BaseModel`**, not dataclasses.
