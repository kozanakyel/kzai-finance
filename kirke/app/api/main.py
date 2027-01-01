"""kirke-api: the small HTTP face of the desk. Only the site's Worker calls it.

    uvicorn app.api.main:app --host 0.0.0.0 --port 8100

    GET  /health      liveness, no database, no key
    POST /requests    store a question left on the site                          (bearer key)
    POST /unsubscribe the link under every mail                                  (bearer key)
    POST /studio/waitlist  a request for a seat at Kirke Studio (stored; the worker mails the owner) (bearer key)

One shared bearer key (``KIRKE_API_KEY``) guards everything but ``/health``; with no key set
the API is closed. Taking requests is a switch (``INTAKE_OPEN``): while it is off, ``POST
/requests`` answers 503 ``coming_soon`` and writes nothing. No endpoint here runs a model, sends
a mail or writes a report: a question is stored and waits; the worker reads it with the guard,
acknowledges it and lists it for the owner (``app/intake/questions.py``).
"""
from __future__ import annotations

import os
import hmac
import secrets
from contextlib import asynccontextmanager
from datetime import date, datetime

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.config.settings import settings
from app.infra.db import session as db
from app.intake import questions
from app.shared.errors import QueueRuleError
from app.shared.clock import utcnow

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


class SeatRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    note: str | None = Field(default=None, max_length=600)


@app.post("/studio/waitlist", dependencies=[Depends(require_key)])
async def studio_waitlist(body: SeatRequest) -> dict[str, str]:
    """A request for a seat at Kirke Studio (kirkeai.org/studio). Only stored: the worker mails the owner, the
    owner decides in Studio. A request already rejected reads as received, so the form never tells who was refused."""
    from app.studio import members

    try:
        outcome = await members.request_access(body.email, body.note)
    except QueueRuleError as exc:
        raise HTTPException(422, "invalid_email") from exc
    if outcome == "full_today":
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "full_today")
    return {"status": {"closed": "received"}.get(outcome, outcome)}


@app.post("/unsubscribe", dependencies=[Depends(require_key)])
async def unsubscribe(body: Unsubscribe) -> dict[str, str]:
    if not await questions.unsubscribe(body.token):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown_token")
    return {"status": "unsubscribed"}


class FieldNote(BaseModel):
    headline: str
    dek: str
    story_type: str
    sections: dict[str, int]
    run_id: str | None
    population: str | None


async def require_field_key(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> None:
    # The KZAI Worker must not receive the desk's write-capable bearer.
    if not settings.kirke_api_key:
        raise HTTPException(503, "Edition unavailable")
    key = hmac.digest(settings.kirke_api_key.encode(), b"kzai.org/field-notes/read/v1", "sha256").hex()
    if not credentials or not secrets.compare_digest(credentials.credentials.encode(), key.encode()):
        raise HTTPException(401, "Missing or invalid token")


@app.get("/field-notes/{symbol}/{day}", dependencies=[Depends(require_field_key)])
async def field_note(symbol: str, day: date):
    """Read a frozen UTC close, including while mail delivery is pending."""
    from sqlalchemy import select
    from app.infra.db.models import Run

    if not symbol.endswith("USDT") or not symbol.isalnum() or not symbol.isupper():
        raise HTTPException(404, "Edition unavailable")
    page = Run.output["field_notes"][symbol.removesuffix("USDT")]
    async with db.session() as session:
        row = (await session.execute(select(page, Run.prompt_version).where(
            Run.kind == "daily", Run.window_end == day, Run.status.in_(("pending", "sent")),
            page.is_not(None)).order_by(Run.id.desc()).limit(1))).first()
    if not row or not row[0]:
        raise HTTPException(404, "Edition unavailable")
    return dict(symbol=symbol, date=day, version=row[1], **FieldNote.model_validate(row[0]).model_dump())
