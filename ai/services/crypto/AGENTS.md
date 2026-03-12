# AI Crypto Services Guide

## Scope
LLM-backed services for the analysis pipeline. Thin wrappers that call a configured LLM and parse the response.

## Files

### `news_llm_service.py` — NewsLLMService
- Constructor: `NewsLLMService(config: LLMModelServiceConfig = AI_SETTINGS.NEWS_SERVICE_CONFIG)`
- `fetch_for_date(target_date, asset)` → `str` (daily news summary)
- Calls Perplexity Sonar with `NEWS_SYSTEM_PROMPT` + date/asset user prompt
- Raises `ExternalAPIError` on LLM failure — caller (NewsAgent) must catch and fall back

### `sentiment_llm_service.py` — SentimentLLMService
- Constructor: `SentimentLLMService(config: LLMModelServiceConfig = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG)`
- `analyze(news_text)` → `SentimentResponse`
- Calls OpenAI GPT-5-mini in JSON mode with `SENTIMENT_SYSTEM_PROMPT`
- Parses JSON response into `SentimentResponse` (5 float fields + explanation)
- Raises `ExternalAPIError` on LLM failure or JSON parse failure

## Rules
1. Both services take a `LLMModelServiceConfig` at construction — swap config for testing without subclassing.
2. `response_format={"type": "json_object"}` is set in `SENTIMENT_SERVICE_CONFIG`, not in the service call — do not add it inline.
3. Both raise `ExternalAPIError` on failure; agents are responsible for catching and returning fallback values.
4. No business logic in these files — prompts live in `ai/prompts/crypto/`, schemas in `ai/schemas/crypto/`.
5. Use `AI_SETTINGS.*_CONFIG` as defaults; never hardcode model strings here.
