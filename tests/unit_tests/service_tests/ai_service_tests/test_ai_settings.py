"""Verify AI_SETTINGS loads correctly and exposes expected configs."""
import pytest
from pydantic import BaseModel


def test_ai_settings_loads():
    from ai.config.ai_settings import AI_SETTINGS, AISettings, LLMModelServiceConfig
    assert isinstance(AI_SETTINGS, AISettings)


def test_llm_model_service_config_is_pydantic():
    from ai.config.ai_settings import LLMModelServiceConfig
    assert issubclass(LLMModelServiceConfig, BaseModel)


def test_sentiment_service_config_has_json_format():
    from ai.config.ai_settings import AI_SETTINGS
    cfg = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG
    assert cfg.response_format == {"type": "json_object"}
    assert cfg.system_prompt
    assert cfg.model


def test_crowd_analyst_config_has_json_format():
    from ai.config.ai_settings import AI_SETTINGS

    cfg = AI_SETTINGS.CROWD_ANALYST_CONFIG
    assert cfg.response_format == {"type": "json_object"}
    assert cfg.system_prompt
    assert cfg.model
    assert cfg.reasoning_effort == "medium"


def test_legacy_chain_configs_are_gone():
    """Plan 016 stage 2: the six-archetype configs must not quietly come back."""
    from ai.config.ai_settings import AI_SETTINGS

    for name in ("REPORT_WRITER_CONFIG", "PERSONALITY_AGENT_CONFIG", "SCENARIO_GENERATOR_CONFIG",
                 "MARKET_MAKER_CONFIG", "GAME_THEORY_CONFIG", "CUSTOMER_NARRATIVE_CONFIG",
                 "WEEKLY_REVIEW_CONFIG"):
        assert not hasattr(AI_SETTINGS, name), name


def test_concurrency_limit_default():
    from ai.config.ai_settings import AI_SETTINGS
    assert AI_SETTINGS.LLM_CONCURRENCY_LIMIT == 7
