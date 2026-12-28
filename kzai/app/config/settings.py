"""Application settings shared across layers."""
from __future__ import annotations

from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


# The one .env of the repo sits at its root, beside kzai/, kirke/ and the sites. Inside the  # pragma: allowlist secret
# server image there is no such file: the container gets its values from the environment.
REPO_ROOT = Path(__file__).resolve().parents[3]  # pragma: allowlist secret


class Settings(BaseSettings):
    # API keys
    openai_api_key: str = ""
    perplexity_api_key: str = ""
    xai_api_key: str = ""
    tavily_api_key: str = ""
    coingecko_api_key: str = ""     # optional free demo key, only for `assets-register`
    # Treg (treg.to): one gateway token for search, news, X and page-fetch providers.
    # Keys registered as Treg connections (Tavily, Perplexity, BrightData) are used first
    # and never metered; the rest bill the team's prepaid Treg balance.
    treg_api_key: str = ""
    # ANTHROPIC_API_KEY everywhere. A Claude Code cloud session does not pass that
    # name through to the container, so there the same key goes in as KZAI_ANTHROPIC_API_KEY.
    anthropic_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("ANTHROPIC_API_KEY", "KZAI_ANTHROPIC_API_KEY"),
    )
    # DeepSeek Flash answers when Claude cannot (rate limit, overload, outage).
    deepseek_api_key: str = ""
    # Jev (TypeSafe's decision model) decides wake-ups, served by OpenRouter's System One API.
    open_router_api_key: str = Field(default="", validation_alias=AliasChoices("OPEN_ROUTER_API_KEY", "OPENROUTER_API_KEY"))
    # Respan gateway (OpenAI-compatible). Not used by any pipeline yet; see app/infra/llm/respan_service.py.
    respan_api_key: str = ""
    # Langfuse tracing (since 2026-11-09, replaced LangSmith). No keys = no tracing.
    # KZAI and Kirke trace to two projects; the shared .env names KZAI's keys KZAI_LANGFUSE_*.
    langfuse_public_key: str = Field(default="", validation_alias=AliasChoices("KZAI_LANGFUSE_PUBLIC_KEY", "LANGFUSE_PUBLIC_KEY"))
    langfuse_secret_key: str = Field(default="", validation_alias=AliasChoices("KZAI_LANGFUSE_SECRET_KEY", "LANGFUSE_SECRET_KEY"))
    langfuse_base_url: str = Field(default="https://cloud.langfuse.com",
                                   validation_alias=AliasChoices("LANGFUSE_BASE_URL", "LANGFUSE_HOST"))
    langfuse_tracing_enabled: bool = True

    # Read-only API. One bearer key; empty = the API is closed.
    kzai_api_key: str = ""
    api_cors_origins: list[str] = ["https://kzai.org", "https://www.kzai.org", "http://localhost:5173"]
    api_cache_seconds: int = 300
    # /docs, /redoc and /openapi.json. Off in production; turn on locally when needed.
    api_docs_enabled: bool = False  # pragma: allowlist secret

    # Model defaults
    perplexity_model: str = "sonar"
    openai_model: str = "gpt-5-mini"
    xai_model: str = "grok-4.20-reasoning"
    respan_model: str = "subquadratic/subq-savant-1.4"

    # Pipeline defaults
    fetch_days: int = 7
    default_symbol: str = "BTCUSDT"
    # The coins the daily run simulates, each isolated from the others (CROWD_SYMBOLS overrides).
    crowd_symbols: list[str] = ["BTCUSDT"]

    # Price data provider order (first that succeeds wins; PRICE_PROVIDER_ORDER overrides).
    # Supported values: "yfinance", "treg_tiingo", "treg_twelvedata", "ccxt", "ccxt_kraken".
    # yfinance leads: it needs no API key, and the stylized facts it yields match
    # Binance to ~1.7%. The Treg rungs (PR 43) run on the one Treg token: Tiingo
    # (OHLCV with volume), then Twelve Data (OHLC only). An empty treg_api_key drops
    # them with one warning and Yahoo runs alone.
    # Five rungs, Yahoo last (owner, 2026-11-22): its hourly feed is often hours late at 00:17 UTC.
    price_provider_order: list[str] = ["treg_tiingo", "coingecko", "binance", "treg_twelvedata", "yfinance"]

    # Database. On the server this is kzai-pg on the internal network; on a laptop it is the
    # local copy (scripts/refresh_local_db.sh). The old name is still read, DATABASE_URL wins.
    database_connection_string: str = Field(
        default="postgresql://postgres:postgres@localhost:5432/postgres",
        validation_alias=AliasChoices("DATABASE_URL", "SUPABASE_CONNECTION_STRING"),
    )

    # Where the full model inputs of the live decisions go (docs/model-inputs.md): a second database in
    # kzai-pg that only its owner may open. Empty = nothing is recorded; only kzai-jobs has it.
    inputs_database_url: str = Field(default="", validation_alias="KZAI_INPUTS_DATABASE_URL")

    # SealRegistry sidecar (Starknet). All empty = the ``anchor starknet`` job is a no-op so
    # existing deployments without Starknet keep working unchanged.
    starknet_rpc_url: str = ""
    starknet_contract_address: str = ""
    starknet_account_address: str = ""
    starknet_private_key: str = ""
    starknet_network: str = "sepolia"  # sepolia | mainnet

    @property
    def database_url(self) -> str:
        if self.database_connection_string.startswith("postgresql+asyncpg://"):
            return self.database_connection_string
        return self.database_connection_string.replace(
            "postgresql://",
            "postgresql+asyncpg://",
            1,
        )

    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),  # pragma: allowlist secret
        env_file_encoding="utf-8",
        case_sensitive=False,  # pragma: allowlist secret
        extra="ignore",
    )


settings = Settings()
