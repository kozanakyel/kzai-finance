"""Every knob of Kirke, read from the environment (.env locally)."""
from __future__ import annotations

from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # Which model each agent runs on, and with which settings, is config/models.yaml (by role); what each
    # agent is made of (instructions, skills, tools, limits) is agents/*/agent.yaml.

    # ANTHROPIC_API_KEY everywhere. A Claude Code cloud session does not take that name, so
    # there the same key goes in as KZAI_ANTHROPIC_API_KEY (KZAI reads the same pair).
    anthropic_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("ANTHROPIC_API_KEY", "KZAI_ANTHROPIC_API_KEY"),
    )
    deepseek_api_key: str = ""
    openai_api_key: str = ""

    # Spending caps of one run (each agent's own request and tool-call limits are in its agent.yaml).
    max_searches: int = 8                   # paid news and social searches per run, all desks together
    run_cost_cap_usd: float = 1.50          # model spend of one answer; past it, tools say "budget" and the lead wraps up
    weekly_cost_cap_usd: float = 2.50       # the same for a weekly issue
    chat_cost_cap_usd: float = 0.50         # one turn of the owner's chat (main.py chat / playground)

    # Kirke Studio (app/studio): the owner's web chat. One budget for the month, every Kirke model run counted
    # (studio turns, weekly issues, answers). Past eco_at of it the main agent moves to Haiku, past
    # deepseek_at to DeepSeek, at the budget Studio answers from memory only.
    studio_monthly_budget_usd: float = 20.0
    studio_eco_at: float = 0.70
    studio_deepseek_at: float = 0.95
    studio_turn_cap_usd: float = 1.50       # one Studio turn, sub-agents included
    studio_turn_timeout_s: float = 360.0    # one Studio turn's wall clock; past it the turn is stopped
    studio_research_cap_usd: float = 1.00   # one research task of the research sub-agent
    studio_compact_at_tokens: int = 60_000  # history past this (estimated) is summarised, the last turns kept
    studio_keep_turns: int = 6
    studio_auto_memory: bool = True         # after every turn a small model keeps what should outlive it (autosave.py)
    studio_port: int = 8200
    # Login: Cloudflare Access in front of studio.kirkeai.org. The app checks the Access JWT itself
    # (Cf-Access-Jwt-Assertion) against the team's keys, the application's AUD and the owner's email.
    studio_owner_email: str = ""
    studio_owner_name: str = "Ugur"         # shown in Studio's header; the login carries only the email
    cf_access_team_domain: str = ""         # e.g. kzai.cloudflareaccess.com
    cf_access_aud: str = ""
    studio_dev_no_auth: bool = False        # local development only: no login, bound to 127.0.0.1
    # Guests: people the owner approved from the waitlist on kirkeai.org/studio. Each gets a one-time trial
    # budget (in total, not monthly); at it their Studio stops and the owner gets one mail.
    studio_guest_budget_usd: float = 5.0
    studio_guest_turn_cap_usd: float = 0.50
    studio_guest_treg_cap_usd: float = 0.01  # the most one Treg call of a guest may cost
    studio_waitlist_per_day: int = 30        # new waitlist requests a day; past it the form says "full today"
    studio_public_url: str = "https://studio.kirkeai.org"
    # The scope gate (app/studio/scope.py): Jev reads each message first; one picked "outside the scope" with at
    # least this probability gets a fixed answer in the member's language, with no Kirke run. all | guests | off.
    studio_scope_guard: str = "all"
    studio_scope_reject_at: float = 0.80
    # Cloudflare Access in front of Studio lets in only the emails in one Zero Trust list (type EMAIL). Studio
    # adds a guest to it on approval and removes them on revoke. The token needs Zero Trust edit.
    cf_api_token: str = ""
    cf_account_id: str = ""
    cf_access_list_id: str = ""


    # The weekly issue: drafted by itself once a week, published only when the owner says so.
    weekly_auto: bool = True                # verified end to end on 2026-11-15 (trial run 1 on the server)
    weekly_weekday: int = 6                 # Monday is 0: Sunday
    weekly_hour_utc: int = 3
    weekly_first_end: str = "2026-11-21"    # issue 1 covered 8-14 Nov by hand; the agents start with the next week

    # The night mail: one short mail per closed UTC day, computed in code from KZAI's API (no model).
    # KZAI runs at 00:17 UTC (retry 01:17). One hour after the run (01:17 UTC, 04:17 Istanbul) each
    # worker round looks once for the day; still missing at the second hour, one mail says there is no
    # result. Same owner recipients as the digest. One mail per coin, in this order (Bitcoin first);
    # each coin is its own KZAI day, so one can be there while another is missing.
    daily_mail_auto: bool = True
    daily_mail_symbols: list[str] = ["BTCUSDT", "ETHUSDT", "STRKUSDT"]
    daily_mail_from_utc: str = "01:17"
    daily_mail_missing_utc: str = "02:30"

    # The guard at the door (agents/guard/, role guard) runs on Jev through OpenRouter.
    open_router_api_key: str = ""

    # Past the month's budget every Studio agent runs on the after-budget chain (config/models.yaml chains):
    # three free OpenRouter models, SubQ Savant (free, on Respan), then the cheapest paid ones. OpenRouter's free
    # models share one account limit (20 a minute, 1,000 a day); past skip_at of the day the chain starts at
    # Respan. A model that fails (429, 5xx, timeout, a broken tool call) is skipped at once and rests a while.
    respan_api_key: str = ""
    openrouter_free_per_day: int = 1000
    openrouter_free_skip_at: int = 950
    chain_timeout_s: float = 90.0           # one request of a chain model, before the next model is tried
    chain_rest_s: float = 60.0              # how long a model that failed is left out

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

    # KZAI, read-only, through its API only. Fetching uses kzai_api_base (the Docker
    # network on the server); citations a reader can open use kzai_public_site.
    kzai_api_base: str = "https://api.kzai.org"
    kzai_api_key: str = ""
    kzai_public_site: str = "https://kzai.org"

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
