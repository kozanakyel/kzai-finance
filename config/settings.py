"""
Configuration management using pydantic-settings.
Loads environment variables from .env file.
"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # API Keys (loaded from .env)
    openai_api_key: str
    perplexity_api_key: str
    binance_api_key: str
    binance_secret_key: str

    # Model settings
    perplexity_model: str = "sonar"
    openai_model: str = "gpt-4o-mini"

    # Data settings
    fetch_days: int = 30
    default_symbol: str = "BTCUSDT"
    crypto_news_base_url: str = "https://cryptocurrency.cv"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
