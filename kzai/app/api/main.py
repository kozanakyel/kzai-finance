"""Read-only HTTP API over the stored record.

    uvicorn app.api.main:app --host 0.0.0.0 --port 8000

Every endpoint is ``async``, awaits one process-wide ``DataStore`` on the pooled
asyncpg engine, and serves the shapes built in ``app/api/queries.py``. No endpoint
calls a model or writes a row: the API is $0 to call and cannot spend. One bearer
key (``KZAI_API_KEY``) guards everything but ``/health``; responses carry
``Cache-Control: private, max-age=<seconds>`` and a per-process TTL cache absorbs
repeated reads between daily runs.

Endpoints
---------
GET /health                    liveness: the process answers, no DB read    (no key)
GET /crowd/latest/{symbol}              newest run of that coin with its note and verdict line
GET /crowd/days/{symbol}/{date}         one run, its people, payoff matrix, note
GET /crowd/record/{symbol}              track record, credibility and equity series
GET /crowd/scorecard/{symbol}           every crowd: directional calls by sign, neutral days, money, day by day
GET /crowd/people/{symbol}              people with their wallets for that coin, beliefs, recent words
GET /crowd/messages/{symbol}/{date}     the day's posts, DMs and group messages
GET /crowd/beliefs/{symbol}             current beliefs per person, or a date range
GET /crowd/tool-calls/{symbol}/{date}   who looked what up behind the day's run, without the result text
GET /crowd/story/{symbol}/{date}        the day's patterns: chased candles, round trips, who copied whom
GET /newspaper/{symbol}/{date}          digest sections, sources_ok, warnings (no raw payload)
GET /anchors/{symbol}                   the tamper-evidence chain: each day's hashes, manifest, root, proof status,
                                       Bitcoin block and the time it was mined
GET /anchors/{symbol}/{date}/proof      that day's OpenTimestamps proof, the raw .ots file

``symbol`` is a registered Binance-style pair (``BTCUSDT``); an unknown one is a 404.
``population`` is an optional query parameter on the crowd and anchor endpoints.
The schema pages are off unless ``API_DOCS_ENABLED`` is set.
"""
from __future__ import annotations

import os
import subprocess
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
from typing import Any, Awaitable, Callable

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Path,
    Query,
    Request,
    Response,
    status,
)
from fastapi.middleware.cors import CORSMiddleware

from app.api.deps import TTLCache, get_cache, get_store, require_key
from app.api.queries import (
    DEFAULT_POPULATION,
    belief_line,
    is_credible,
    load_anchor_proof,
    load_anchors,
    load_beliefs,
    load_crowd_day,
    load_day_story,
    load_latest,
    load_messages,
    load_newspaper,
    load_people,
    load_record,
    load_scorecard,
    load_tool_calls,
    messages_view,
    persona_rows,
    resolve_population,
    rule_check_view,
    verdict_line,
)
from app.api.schemas import (
    AnchorsOut,
    BeliefsOut,
    CrowdDayOut,
    CrowdLatest,
    CrowdRecordOut,
    DayStoryOut,
    EquitySeriesOut,
    Health,
    MessagesOut,
    NewspaperOut,
    PeopleOut,
    ScorecardOut,
    ToolCallsOut,
)
from app.config.settings import settings
from app.evaluation.crowd_record import run_flow_split
from app.evaluation.models import MIN_CREDIBLE_SAMPLE
from app.market.assets import is_registered
from app.shared.logger import get_logger

logger = get_logger("api")



def known_symbol(symbol: str = Path(description="Binance-style symbol, e.g. BTCUSDT")) -> str:
    """The coin a path names, normalised; a coin the registry does not know is a 404."""
    key = symbol.strip().upper()
    if not is_registered(key):
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"unknown symbol {key}")
    return key


PopulationQ = Query(default=None, description=f"Crowd population id (default: {DEFAULT_POPULATION}, or the newest "
                    "population with stored runs while the default has none)")


def _git_sha() -> str | None:
    sha = os.getenv("GIT_SHA")
    if sha:
        return sha[:12]
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=3)
        return out.stdout.strip() or None
    except Exception:  # noqa: BLE001 - not a git checkout in the container
        return None


def create_app(store_factory: Callable[[], Awaitable[Any]] | None = None) -> FastAPI:
    """Build the app. ``store_factory`` lets tests inject a fake store; the default
    opens one ``DataStore`` on the pooled engine for the life of the process."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if store_factory is not None:
            app.state.store = await store_factory()
            engine = None
        else:
            from app.infra.db.session import engine as _engine
            from app.infra.db.store import DataStore

            store = DataStore(db_engine=_engine)
            # The API never makes a table: on the server it connects as kzai_api, which can
            # only SELECT. The jobs (and the migrations) own the schema.
            await store.initialize(create_tables=False)
            app.state.store = store
            engine = _engine
        app.state.cache = TTLCache(settings.api_cache_seconds)
        app.state.version = _git_sha()
        logger.info("api_start version=%s cors=%s cache=%ss key=%s",
                    app.state.version, settings.api_cors_origins, settings.api_cache_seconds,
                    "set" if settings.kzai_api_key else "MISSING")
        try:
            yield
        finally:
            if engine is not None:
                await engine.dispose()

    app = FastAPI(
        title="KZAI Finance — read-only API",
        version="0.1.0",
        description="Stored crowd days, the scored record, the people and the daily paper. Reads only; never spends.",
        lifespan=lifespan,
        docs_url="/docs" if settings.api_docs_enabled else None,
        redoc_url="/redoc" if settings.api_docs_enabled else None,
        openapi_url="/openapi.json" if settings.api_docs_enabled else None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.api_cors_origins),
        allow_methods=["GET"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=600,
    )

    @app.middleware("http")
    async def cache_control(request: Request, call_next):
        response: Response = await call_next(request)
        if request.method == "GET" and response.status_code == 200 and request.url.path != "/health":
            response.headers.setdefault("Cache-Control", f"private, max-age={settings.api_cache_seconds}")
        return response

    async def _population(store, cache: TTLCache, symbol: str, population: str | None) -> str:
        """An explicit population is taken as given; none means the
        default, or the newest population with runs while the default is still empty."""
        if population:
            return population
        return await cache.get_or_compute(f"population:{symbol}", lambda: resolve_population(store, symbol))

    # ── health (open) ─────────────────────────────────────────────────────────
    @app.get("/health", response_model=Health, tags=["ops"])
    async def health(request: Request) -> Health:
        """Liveness only: the process answers. It never touches the database — the
        Docker healthcheck calls it every minute, and the read it used to make (every
        stored run, payload included) was most of the project's Supabase egress."""
        return Health(status="ok", version=getattr(request.app.state, "version", None),
                      server_time=datetime.now(timezone.utc))

    # ── crowd ─────────────────────────────────────────────────────────────────
    @app.get("/crowd/latest/{symbol}", response_model=CrowdLatest, dependencies=[Depends(require_key)], tags=["crowd"])
    async def crowd_latest(symbol: str = Depends(known_symbol), population: str | None = PopulationQ,
                           store=Depends(get_store), cache: TTLCache = Depends(get_cache)) -> CrowdLatest:
        population = await _population(store, cache, symbol, population)
        run, n_days = await cache.get_or_compute(
            f"latest:{population}:{symbol}", lambda: load_latest(store, population, symbol)
        )
        if run is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"no crowd run stored for {symbol}/{population}")
        return CrowdLatest(run=run, verdict_line=verdict_line(run), n_days_stored=n_days)

    @app.get("/crowd/days/{symbol}/{day}", response_model=CrowdDayOut, dependencies=[Depends(require_key)], tags=["crowd"])
    async def crowd_day(day: date, symbol: str = Depends(known_symbol), population: str | None = PopulationQ,
                        store=Depends(get_store), cache: TTLCache = Depends(get_cache)) -> CrowdDayOut:
        population = await _population(store, cache, symbol, population)
        view = await cache.get_or_compute(
            f"day:{population}:{symbol}:{day}", lambda: load_crowd_day(store, population, symbol, day)
        )
        if view is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"no crowd run stored for {symbol}/{population} on {day}")
        return CrowdDayOut(
            run=view.run, n_runs_stored=view.n_runs_stored, market=view.market, sentiment=view.sentiment,
            sections_present=view.sections_present,
            people=persona_rows(view.persona_days, view.audit),
            rule_check=rule_check_view(view.audit), belief_line=belief_line(view.run),
            messages=messages_view(view.messages),
            flow_split=run_flow_split(view.run, view.persona_days),
        )

    @app.get("/crowd/record/{symbol}", response_model=CrowdRecordOut, dependencies=[Depends(require_key)], tags=["crowd"])
    async def crowd_record(symbol: str = Depends(known_symbol), population: str | None = PopulationQ,
                           store=Depends(get_store), cache: TTLCache = Depends(get_cache)) -> CrowdRecordOut:
        population = await _population(store, cache, symbol, population)
        loaded = await cache.get_or_compute(
            f"record:{population}:{symbol}", lambda: load_record(store, population, symbol)
        )
        if loaded is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"no crowd runs stored for {symbol}/{population}")
        report, series = loaded
        return CrowdRecordOut(
            record=report, is_credible=is_credible(report), min_credible_sample=MIN_CREDIBLE_SAMPLE,
            equity=EquitySeriesOut(**{**series.as_dict(), "dates": series.dates}),
        )

    @app.get("/crowd/scorecard/{symbol}", response_model=ScorecardOut, dependencies=[Depends(require_key)], tags=["crowd"])
    async def crowd_scorecard(symbol: str = Depends(known_symbol),
                              store=Depends(get_store), cache: TTLCache = Depends(get_cache)) -> ScorecardOut:
        live = await _population(store, cache, symbol, None)
        populations = await cache.get_or_compute(f"populations:{symbol}", lambda: store.list_populations(symbol))
        crowds = []
        for pop in populations:
            loaded = await cache.get_or_compute(f"record:{pop}:{symbol}", lambda pop=pop: load_record(store, pop, symbol))
            if loaded is None:
                continue
            card = await cache.get_or_compute(
                f"scorecard:{pop}:{symbol}", lambda pop=pop, rec=loaded[0]: load_scorecard(store, pop, symbol, rec)
            )
            if card is not None and card.days_scored:
                crowds.append(card)
        if not crowds:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"no scored crowd days stored for {symbol}")
        crowds.sort(key=lambda c: (c.first_day, c.population_id))
        return ScorecardOut(symbol=symbol, live_population=live, crowds=crowds)

    @app.get("/crowd/people/{symbol}", response_model=PeopleOut, dependencies=[Depends(require_key)], tags=["crowd"])
    async def crowd_people(symbol: str = Depends(known_symbol), population: str | None = PopulationQ,
                           store=Depends(get_store), cache: TTLCache = Depends(get_cache)) -> PeopleOut:
        population = await _population(store, cache, symbol, population)
        rows = await cache.get_or_compute(
            f"people:{population}:{symbol}", lambda: load_people(store, population, symbol)
        )
        if not rows:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"no personas stored for {population}")
        as_of = max((r["as_of"] for r in rows if r["as_of"]), default=None)
        return PeopleOut(population=population, symbol=symbol, as_of=as_of, people=rows)

    @app.get("/crowd/messages/{symbol}/{day}", response_model=MessagesOut, dependencies=[Depends(require_key)], tags=["crowd"])
    async def crowd_messages(day: date, symbol: str = Depends(known_symbol), population: str | None = PopulationQ,
                             store=Depends(get_store), cache: TTLCache = Depends(get_cache)) -> MessagesOut:
        population = await _population(store, cache, symbol, population)
        rows = await cache.get_or_compute(
            f"messages:{population}:{symbol}:{day}", lambda: load_messages(store, population, symbol, day)
        )
        return MessagesOut(population=population, symbol=symbol, date=day, messages=rows)

    @app.get("/crowd/beliefs/{symbol}", response_model=BeliefsOut, dependencies=[Depends(require_key)], tags=["crowd"])
    async def crowd_beliefs(symbol: str = Depends(known_symbol), population: str | None = PopulationQ,
                            start: date | None = Query(default=None), end: date | None = Query(default=None),
                            store=Depends(get_store), cache: TTLCache = Depends(get_cache)) -> BeliefsOut:
        population = await _population(store, cache, symbol, population)
        rows = await cache.get_or_compute(
            f"beliefs:{population}:{symbol}:{start}:{end}", lambda: load_beliefs(store, population, symbol, start, end)
        )
        return BeliefsOut(population=population, symbol=symbol, start=start, end=end, beliefs=rows)

    @app.get("/crowd/tool-calls/{symbol}/{day}", response_model=ToolCallsOut, dependencies=[Depends(require_key)], tags=["crowd"])
    async def crowd_tool_calls(day: date, symbol: str = Depends(known_symbol), population: str | None = PopulationQ,
                               store=Depends(get_store), cache: TTLCache = Depends(get_cache)) -> ToolCallsOut:
        population = await _population(store, cache, symbol, population)
        rows = await cache.get_or_compute(
            f"tool-calls:{population}:{symbol}:{day}", lambda: load_tool_calls(store, population, symbol, day)
        )
        if rows is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"no crowd run stored for {symbol}/{population} on {day}")
        return ToolCallsOut(population=population, symbol=symbol, date=day, tool_calls=rows)

    @app.get("/crowd/story/{symbol}/{day}", response_model=DayStoryOut, dependencies=[Depends(require_key)], tags=["crowd"])
    async def crowd_story(day: date, symbol: str = Depends(known_symbol), population: str | None = PopulationQ,
                          store=Depends(get_store), cache: TTLCache = Depends(get_cache)) -> DayStoryOut:
        population = await _population(store, cache, symbol, population)
        story = await cache.get_or_compute(
            f"story:{population}:{symbol}:{day}", lambda: load_day_story(store, population, symbol, day)
        )
        if story is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"no crowd run stored for {symbol}/{population} on {day}")
        return DayStoryOut(population=population, symbol=symbol, date=day, story=story)

    # ── newspaper ─────────────────────────────────────────────────────────────
    @app.get("/newspaper/{symbol}/{day}", response_model=NewspaperOut, dependencies=[Depends(require_key)], tags=["newspaper"])
    async def newspaper(day: date, symbol: str = Depends(known_symbol),
                        store=Depends(get_store), cache: TTLCache = Depends(get_cache)) -> NewspaperOut:
        view = await cache.get_or_compute(f"paper:{symbol}:{day}", lambda: load_newspaper(store, symbol, day))
        if view is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"no newspaper stored for {symbol} on {day}")
        return NewspaperOut(**view)

    # ── anchors ───────────────────────────────────────────────────────────────
    @app.get("/anchors/{symbol}", response_model=AnchorsOut, dependencies=[Depends(require_key)], tags=["anchors"])
    async def anchors(symbol: str = Depends(known_symbol), population: str | None = PopulationQ,
                      store=Depends(get_store), cache: TTLCache = Depends(get_cache)) -> AnchorsOut:
        population = await _population(store, cache, symbol, population)
        rows = await cache.get_or_compute(
            f"anchors:{population}:{symbol}", lambda: load_anchors(store, population, symbol)
        )
        return AnchorsOut(population=population, symbol=symbol, anchors=rows)

    @app.get("/anchors/{symbol}/{day}/proof", dependencies=[Depends(require_key)], tags=["anchors"],
             response_class=Response, responses={200: {"content": {"application/octet-stream": {}}}})
    async def anchor_proof(day: date, symbol: str = Depends(known_symbol), population: str | None = PopulationQ,
                           store=Depends(get_store), cache: TTLCache = Depends(get_cache)) -> Response:
        population = await _population(store, cache, symbol, population)
        proof = await cache.get_or_compute(
            f"anchor-proof:{population}:{symbol}:{day}", lambda: load_anchor_proof(store, population, symbol, day)
        )
        if proof is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"no proof stored for {symbol}/{population} on {day}")
        return Response(content=proof, media_type="application/octet-stream")

    return app


app = create_app()
