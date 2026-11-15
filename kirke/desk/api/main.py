"""kirke-api: the small HTTP face of the desk. Only the site's Worker calls it.

    uvicorn desk.api.main:app --host 0.0.0.0 --port 8100

    GET  /health      liveness, no database, no key
    GET  /capacity    today's capacity and whether requests are being taken     (bearer key)
    POST /requests    store a question left on the site                          (bearer key)
    POST /unsubscribe the link under every mail                                  (bearer key)

One shared bearer key (``KIRKE_API_KEY``) guards everything but ``/health``; with no key set
the API is closed. Taking requests is a switch (``INTAKE_OPEN``): while it is off, ``POST
/requests`` answers 503 ``coming_soon`` and writes nothing. No endpoint here runs a model, sends
a mail or writes a report: a question is stored and waits; the worker reads it with the guard,
acknowledges it and lists it for the owner (``desk/intake/questions.py``).
"""
from __future__ import annotations

import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from desk.config.settings import settings
from desk.infra.db import session as db
from desk.intake import questions
from desk.intake import service as intake
from desk.shared.errors import QueueRuleError
from desk.shared.clock import utcnow

_bearer = HTTPBearer(auto_error=False)


async def require_key(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> None:
    if not settings.kirke_api_key:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "API key is not configured on the server")
    if credentials is None or credentials.scheme.lower() != "bearer" \
            or not secrets.compare_digest(credentials.credentials, settings.kirke_api_key):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing or invalid token", headers={"WWW-Authenticate": "Bearer"})


class Health(BaseModel):
    status: str
    version: str | None = None      # the commit the running image was built from
    server_time: datetime
    intake_open: bool


class Capacity(BaseModel):
    intake_open: bool
    per_day: int
    taken_today: int
    next_free_day: str


class Ask(BaseModel):
    question: str = Field(min_length=10, max_length=600)
    email: str = Field(min_length=5, max_length=320)
    lang: str = Field(pattern="^(tr|en)$")
    weekly_opt_in: bool = False
    consent: bool


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await db.dispose()


app = FastAPI(title="Kirke desk API", version="0.1.0", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health", response_model=Health)
async def health() -> Health:
    return Health(status="ok", version=(os.getenv("GIT_SHA") or "")[:12] or None, server_time=utcnow(),
                  intake_open=settings.intake_open)


@app.get("/capacity", response_model=Capacity, dependencies=[Depends(require_key)])
async def capacity() -> Capacity:
    return Capacity(intake_open=settings.intake_open, **await intake.capacity())


class Unsubscribe(BaseModel):
    token: str = Field(min_length=16, max_length=128)


@app.post("/requests", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_key)])
async def take_request(ask: Ask) -> dict[str, str]:
    """Store a question and its email. Nothing is answered here, or later by itself."""
    if not settings.intake_open:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "coming_soon")
    if not ask.consent:
        raise HTTPException(422, "consent_required")
    try:
        await questions.receive(ask.email, ask.question, ask.lang, weekly_opt_in=ask.weekly_opt_in)
    except QueueRuleError as exc:
        reason = str(exc)
        if "open question" in reason:
            raise HTTPException(status.HTTP_409_CONFLICT, "open_question") from exc
        if "for today" in reason:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "full_today") from exc
        raise HTTPException(422, "invalid_question") from exc
    return {"status": "received"}


@app.post("/unsubscribe", dependencies=[Depends(require_key)])
async def unsubscribe(body: Unsubscribe) -> dict[str, str]:
    if not await questions.unsubscribe(body.token):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown_token")
    return {"status": "unsubscribed"}
