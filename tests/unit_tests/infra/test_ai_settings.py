"""Verify AI_SETTINGS loads correctly and exposes expected configs."""
from pydantic import BaseModel


def test_ai_settings_loads():
    from app.config.ai_settings import AI_SETTINGS, AISettings
    assert isinstance(AI_SETTINGS, AISettings)


def test_llm_model_service_config_is_pydantic():
    from app.config.ai_settings import LLMModelServiceConfig
    assert issubclass(LLMModelServiceConfig, BaseModel)


def test_sentiment_service_config_has_json_format():
    from app.config.ai_settings import AI_SETTINGS
    cfg = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG
    assert cfg.response_format == {"type": "json_object"}
    assert cfg.system_prompt
    assert cfg.model


def test_crowd_analyst_config_has_json_format():
    from app.config.ai_settings import AI_SETTINGS

    cfg = AI_SETTINGS.CROWD_ANALYST_CONFIG
    assert cfg.response_format == {"type": "json_object"}
    assert cfg.system_prompt
    assert cfg.model
    assert cfg.reasoning_effort == "medium"


def test_legacy_chain_configs_are_gone():
    """The six-archetype configs must not quietly come back."""
    from app.config.ai_settings import AI_SETTINGS

    for name in ("REPORT_WRITER_CONFIG", "PERSONALITY_AGENT_CONFIG", "SCENARIO_GENERATOR_CONFIG",
                 "MARKET_MAKER_CONFIG", "GAME_THEORY_CONFIG", "CUSTOMER_NARRATIVE_CONFIG",
                 "WEEKLY_REVIEW_CONFIG"):
        assert not hasattr(AI_SETTINGS, name), name


def test_concurrency_limit_default():
    from app.config.ai_settings import AI_SETTINGS
    assert AI_SETTINGS.LLM_CONCURRENCY_LIMIT == 7


def test_every_daily_llm_call_is_on_claude() -> None:
    """2026-10-18: the newspaper, sentiment and onboarding calls moved off OpenAI
    after a 10-day replay scored twice. The OpenAI adapter stays in the repo."""
    from app.config.ai_settings import AI_SETTINGS
    from app.infra.llm.anthropic_service import AnthropicService
    from app.infra.llm.fallback_service import ClaudeWithBackup

    expected = {
        "NEWSPAPER_QUERY_CONFIG": ("claude-haiku-5-5", "low"),
        "NEWSPAPER_DIGEST_CONFIG": ("claude-haiku-5-5", "low"),
        "NEWSPAPER_WEB_SEARCH_CONFIG": ("claude-haiku-5-5", "low"),
        "SENTIMENT_SERVICE_CONFIG": ("claude-sonnet-5-5", "medium"),
        "PERSONA_ONBOARD_CONFIG": ("claude-sonnet-5-5", "medium"),
        "CROWD_ANALYST_CONFIG": ("claude-sonnet-5-5", "medium"),
    }
    for name, (model, effort) in expected.items():
        cfg = getattr(AI_SETTINGS, name)
        assert isinstance(cfg.service, ClaudeWithBackup) and isinstance(cfg.service.primary, AnthropicService), name
        assert (cfg.model, cfg.reasoning_effort) == (model, effort), name
        assert cfg.max_tokens <= 16_000, f"{name}: above the Anthropic SDK's non-streaming ceiling"
    # Haiku takes only the basic web search tool (the dynamic-filtering version errored).
    assert AI_SETTINGS.NEWSPAPER_WEB_SEARCH_TOOL == "web_search_20250305"
