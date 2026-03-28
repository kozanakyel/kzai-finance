# Infra LLM Guide

## Scope
LLM provider adapters. All implement `IChatCompletionModel` from `core/llm/interfaces.py`.

## Files
- `openai_service.py` - `OpenAIService`; `create_chat_completion()` (standard) + `create_web_search_response()` (Responses API with search tool); returns `OpenAIResponseResult` with text, citations, tool_calls, usage; has reasoning-model streaming fallback (`text_emitted` flag)
- `perplexity_service.py` - `PerplexityService`; OpenAI-compatible client pointed at Perplexity base URL; used for news summaries and macro research
- `xai_service.py` - `XAIService`; OpenAI-compatible async client pointed at `https://api.x.ai/v1`; supports plain chat, generic Responses API calls, `web_search`, `x_search`, and streaming; returns `XAIResponseResult`
- `groq_service.py` - `GroqService`; Groq LPU inference (llama-3.3-70b); not wired into `AI_SETTINGS` - available for fast inference experiments
- `openai_vector_store_service.py` - OpenAI Files + vector store management; separate from pgvector

## Default Assignments (from `AI_SETTINGS`)
| Use Case | Service | Model |
|---|---|---|
| News fetch | PerplexityService | `sonar` |
| Sentiment scoring | OpenAIService | `gpt-4o-mini` |
| Report writing | OpenAIService | `gpt-4o-mini` |
| Macro research | PerplexityService | `sonar` |

## Rules
1. Implement `IChatCompletionModel` for any new adapter - `create_chat_completion(system, user, model, max_tokens, **kwargs) -> str`.
2. GPT-5-mini family forces `temperature=1.0` inside `_resolve_chat_temperature` - do not add a `temperature` kwarg for these models.
3. For search-tool helper methods, pass `max_tool_calls=1` by default to cap cost per call.
4. `XAIService`, `GroqService`, and `openai_vector_store_service` are not in `AI_SETTINGS`; wire via custom `LLMModelServiceConfig` if needed.
5. Never put business logic (prompts, parsing, retry) in these adapters - keep them as thin I/O wrappers.
6. Response/result schemas in this folder should use Pydantic `BaseModel`, not dataclasses.
