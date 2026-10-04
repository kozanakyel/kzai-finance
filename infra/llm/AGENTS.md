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
7. **`max_tokens` becomes `max_completion_tokens`, which on a reasoning model budgets INTERNAL REASONING AND VISIBLE OUTPUT TOGETHER.** A budget sized for the expected JSON starves the reasoning: the model thinks until the allowance is gone, emits nothing, and the caller's `json.loads` reports `Expecting value: line 1 column 1 (char 0)` — a message about the symptom that hides the cause. Budgets live in `ai/config/ai_settings.py` behind `MIN_COMPLETION_TOKENS`; never set one below that floor. An unused allowance costs nothing (reasoning is billed on use), a too-small one is a silent intermittent failure.
8. **`create_chat_completion` raises on an empty completion rather than returning `""`.** The error names `finish_reason`, the budget, and the reasoning-token count, so a truncation explains itself. Do not soften this back into a bare `return content` — an empty string is a failure, not a result.
9. **`create_tool_turn(messages, tools, ...) -> ToolTurn` (plan 019 stage 4)** is the one tool-loop primitive: one chat-completions turn over a full transcript with function schemas, returning the text, the parsed tool calls (`[{"id", "name", "arguments"}]`) and the raw assistant message to append. OpenAI and Groq implement it; the interface default raises `NotImplementedError` so a fake that cannot call tools says so. Groq sends `response_format` only when no tools are offered (JSON mode and tools do not combine on every model); gpt-oss-20b occasionally emits a tool call with no tools offered ("Tool choice is none, but model called a tool"), which `PersonaDecideService` retries once.
