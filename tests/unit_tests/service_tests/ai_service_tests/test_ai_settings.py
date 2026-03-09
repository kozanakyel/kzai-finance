"""Verify AI_SETTINGS loads correctly and exposes expected configs."""
import pytest
from pydantic import BaseModel


def test_ai_settings_loads():
    from ai.config.ai_settings import AI_SETTINGS, AISettings, LLMModelServiceConfig
    assert isinstance(AI_SETTINGS, AISettings)


def test_llm_model_service_config_is_pydantic():
    from ai.config.ai_settings import LLMModelServiceConfig
    assert issubclass(LLMModelServiceConfig, BaseModel)


def test_news_service_config_has_required_fields():
    from ai.config.ai_settings import AI_SETTINGS
    cfg = AI_SETTINGS.NEWS_SERVICE_CONFIG
    assert cfg.system_prompt
    assert cfg.model
    assert cfg.max_tokens > 0
    assert cfg.service is not None


def test_sentiment_service_config_has_json_format():
    from ai.config.ai_settings import AI_SETTINGS
    cfg = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG
    assert cfg.response_format == {"type": "json_object"}
    assert cfg.system_prompt
    assert cfg.model


def test_report_writer_config_has_json_format():
    from ai.config.ai_settings import AI_SETTINGS

    cfg = AI_SETTINGS.REPORT_WRITER_CONFIG
    assert cfg.response_format == {"type": "json_object"}
    assert cfg.system_prompt
    assert cfg.model


def test_concurrency_limit_default():
    from ai.config.ai_settings import AI_SETTINGS
    assert AI_SETTINGS.LLM_CONCURRENCY_LIMIT == 10
