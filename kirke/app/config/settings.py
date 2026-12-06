"""Every knob of Kirke, read from the environment (.env locally)."""
from __future__ import annotations

from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # Models, as "provider:model". Change one line to move a role to another model.
    # The main agent decides, briefs, reads and edits; it writes only the short parts.
    lead_model: str = "anthropic:claude-sonnet-5-5"
    lead_effort: str = "medium"
    # The seven desks, the section writers and the editor all run on Haiku.
    desk_model: str = "anthropic:claude-haiku-5-5"
    writer_model: str = "anthropic:claude-haiku-5-5"
    editor_model: str = "anthropic:claude-haiku-5-5"
    # Every agent on Claude falls back to this one model when Claude cannot answer
    # (rate limit, overload, outage). Empty, or no DEEPSEEK_API_KEY, means no fallback.
    fallback_model: str = "deepseek:deepseek-flash"
    # ANTHROPIC_API_KEY everywhere. A Claude Code cloud session does not take that name, so
    # there the same key goes in as KZAI_ANTHROPIC_API_KEY (KZAI reads the same pair).
    anthropic_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("ANTHROPIC_API_KEY", "KZAI_ANTHROPIC_API_KEY"),
    )
    deepseek_api_key: str = ""
    openai_api_key: str = ""

    # Limits of one run (PydanticAI UsageLimits) and its spending cap.
    lead_request_limit: int = 40
    lead_tool_calls_limit: int = 80
    desk_request_limit: int = 14
    writer_request_limit: int = 8
    editor_request_limit: int = 4
    max_searches: int = 8                   # paid news and social searches per run, all desks together
    run_cost_cap_usd: float = 1.50          # model spend of one answer; past it, tools say "budget" and the lead wraps up
    weekly_cost_cap_usd: float = 2.50       # the same for a weekly issue

    # The weekly issue: drafted by itself once a week, published only when the owner says so.
    weekly_auto: bool = True                # verified end to end on 2026-11-15 (trial run 1 on the server)
    weekly_weekday: int = 6                 # Monday is 0: Sunday
    weekly_hour_utc: int = 3
    weekly_first_end: str = "2026-11-21"    # issue 1 covered 8-14 Nov by hand; the agents start with the next week

    # The night mail: one short mail per closed UTC day, computed in code from KZAI's API (no model).
    # KZAI runs at 00:17 UTC (retry 01:17). One hour after the run (01:17 UTC, 04:17 Istanbul) each
    # worker round looks once for the day; still missing at the second hour, one mail says there is no
    # result. Same owner recipients as the digest.
    daily_mail_auto: bool = True
    daily_mail_from_utc: str = "01:17"
    daily_mail_missing_utc: str = "02:30"

    # The guard at the door: Jev, TypeSafe's decision model, through OpenRouter (typed picks with probabilities).
    guard_model: str = "typesafe/jev-1.14"
    open_router_api_key: str = ""

    # Questions left on the site. Nothing is answered by itself: the asker gets an acknowledgement and the
    # owner gets one mail a day, when there is something new, at or after this hour (UTC).
    questions_per_day: int = 5
    digest_hour_utc: int = 6
    digest_to: str = ""              # where the owner's mails go; empty = every subscriber with the owner role

    intake_open: bool = False        # the site may take questions
    kirke_api_key: str = ""          # the bearer key the site Worker sends to the API; empty = the API is closed
    worker_every_seconds: int = 300  # how often the worker looks for work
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
    # Every GET to an outside site goes through the Web Unlocker (app/infra/http.py), so no per-IP
    # limit lands on Kirke's address; keyed services stay direct. The exit country avoids regions
    # that exchanges refuse (Binance futures answers 451 to US addresses).
    fetch_via_unlocker: bool = True
    brightdata_country: str = "de"

    # Data APIs
    coingecko_api_key: str = ""
    fred_api_key: str = ""
    etherscan_api_key: str = ""
    # Public market data is cached across runs for this long (decision 4 of the plan); per run every
    # call is made once and reused, so a chart draws the same numbers its desk read.
    source_cache_enabled: bool = True

    # Mail
    resend_api_key: str = ""
    mail_from: str = "Kirke <kirke@kzai.org>"

    # Every file Kirke writes goes straight to the R2 bucket over the S3 API, with the account's R2 key
    # (the same lines KZAI's backup reads; the key is scoped to kzai-backups and kirke-reports). The
    # site's Worker only reads the bucket. There is no local folder; tests use a memory store.
    r2_endpoint: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    report_bucket: str = "kirke-reports"
    public_base_url: str = "https://kirkeai.org"

    # Langfuse tracing (no keys = no tracing). KZAI and Kirke trace to two projects; the shared
    # .env names Kirke's keys KIRKE_LANGFUSE_*.
    langfuse_public_key: str = Field(default="", validation_alias=AliasChoices("KIRKE_LANGFUSE_PUBLIC_KEY", "LANGFUSE_PUBLIC_KEY"))
    langfuse_secret_key: str = Field(default="", validation_alias=AliasChoices("KIRKE_LANGFUSE_SECRET_KEY", "LANGFUSE_SECRET_KEY"))
    langfuse_base_url: str = Field(default="https://cloud.langfuse.com",
                                   validation_alias=AliasChoices("LANGFUSE_BASE_URL", "LANGFUSE_HOST"))
    langfuse_tracing_enabled: bool = True

    @property
    def database_url(self) -> str:
        url = self.kirke_database_url
        return url if url.startswith("postgresql+asyncpg://") else url.replace("postgresql://", "postgresql+asyncpg://", 1)

    model_config = SettingsConfigDict(env_file=str(REPO_ROOT.parent / ".env"), env_file_encoding="utf-8",
                                      case_sensitive=False, extra="ignore")


settings = Settings()
