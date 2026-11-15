"""Every knob of the report desk, read from the environment (.env locally)."""
from __future__ import annotations

from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # Models, as "provider:model". Change one line to move an agent to another model.
    classifier_model: str = "anthropic:claude-haiku-5-5"
    kirke_model: str = "anthropic:claude-sonnet-5-5"
    researcher_model: str = "anthropic:claude-haiku-5-5"
    crowd_analyst_model: str = "anthropic:claude-haiku-5-5"
    # Every agent on Claude falls back to this one model when Claude cannot answer
    # (rate limit, overload, outage). Empty, or no DEEPSEEK_API_KEY, means no fallback.
    fallback_model: str = "deepseek:deepseek-flash"
    anthropic_api_key: str = ""
    deepseek_api_key: str = ""
    openai_api_key: str = ""

    # Limits of one report run (PydanticAI UsageLimits and the search budget).
    kirke_request_limit: int = 30
    kirke_tool_calls_limit: int = 60
    subagent_request_limit: int = 12
    max_searches: int = 8
    output_retries: int = 3

    # The guard at the door: Jev, TypeSafe's decision model, through OpenRouter (typed picks with probabilities).
    guard_model: str = "typesafe/jev-1.14"
    open_router_api_key: str = ""

    # Questions left on the site. Nothing is answered by itself: the asker gets an acknowledgement and the
    # owner gets one mail a day, when there is something new, at or after this hour (UTC).
    questions_per_day: int = 5
    digest_hour_utc: int = 6
    digest_to: str = ""              # where the daily list goes; empty = every subscriber with the owner role

    # The desk
    reports_per_day: int = 5
    intake_open: bool = False        # the site may take questions; off until the intake flow is built
    kirke_api_key: str = ""          # the bearer key the site Worker sends; empty = the API is closed
    worker_every_seconds: int = 300  # how often the worker looks at the queue
    manual_approval_first: int = 20
    symbol: str = "BTCUSDT"

    # Kirke's own database
    kirke_database_url: str = "postgresql://kirke:kirke@127.0.0.1:5443/kirke"

    # KZAI, read-only, through its API only
    kzai_api_base: str = "https://api.kzai.org"
    kzai_api_key: str = ""

    # Search and page fetch
    treg_api_key: str = ""
    treg_base_url: str = "https://treg.to"
    web_unlocker_brightdata_api_key: str = ""
    brightdata_zone: str = ""

    # Data APIs
    coingecko_api_key: str = ""
    fred_api_key: str = ""

    # Mail
    resend_api_key: str = ""
    mail_from: str = "Kirke <kirke@kzai.org>"

    # Report files. With REPORT_STORE_URL set (the site, https://kirkeai.org) they go to the R2 bucket
    # through the site Worker; empty keeps them in the local folder, which mirrors the bucket layout.
    report_store_url: str = ""
    storage_dir: Path = REPO_ROOT / "storage"
    public_base_url: str = "https://kirkeai.org"

    # Langfuse tracing (no keys = no tracing)
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_base_url: str = Field(default="https://cloud.langfuse.com",
                                   validation_alias=AliasChoices("LANGFUSE_BASE_URL", "LANGFUSE_HOST"))
    langfuse_tracing_enabled: bool = True

    @property
    def database_url(self) -> str:
        url = self.kirke_database_url
        return url if url.startswith("postgresql+asyncpg://") else url.replace("postgresql://", "postgresql+asyncpg://", 1)

    model_config = SettingsConfigDict(env_file=str(REPO_ROOT / ".env"), env_file_encoding="utf-8",
                                      case_sensitive=False, extra="ignore")


settings = Settings()
