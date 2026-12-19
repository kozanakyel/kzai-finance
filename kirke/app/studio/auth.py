"""Who may use Studio: the owner and active guests, signed in through Cloudflare Access.

Cloudflare Access sits in front of studio.kirkeai.org: only emails in its list get past its login (a
one-time code to the inbox, or Google); app/studio/access.py keeps that list in step with the active rows
of ``studio_members``. Access then sends every request with a signed JWT in ``Cf-Access-Jwt-Assertion``.
Studio does not trust the network: it checks that JWT itself against the team's public keys and the
application's AUD tag, then looks the email up in ``studio_members`` on every request, so a request that
reaches the server some other way (straight to the IP, a forged header) is refused, and a revoked guest
is out at once even if Access still lets them through.

``settings.studio_dev_no_auth`` turns the check off for local development; Studio then binds to
127.0.0.1 only (main.py studio).
"""
from __future__ import annotations

import time
from typing import Any

import httpx
import jwt
from fastapi import HTTPException, Request, status

from app.config.settings import settings
from app.studio import members
from app.studio.members import Member

_KEYS: dict[str, Any] = {"at": 0.0, "keys": {}}
KEYS_TTL_S = 3600


async def _public_keys() -> dict[str, Any]:
    if time.monotonic() - _KEYS["at"] < KEYS_TTL_S and _KEYS["keys"]:
        return _KEYS["keys"]
    url = f"https://{settings.cf_access_team_domain}/cdn-cgi/access/certs"
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(url)
        resp.raise_for_status()
    keys = {k["kid"]: jwt.algorithms.RSAAlgorithm.from_jwk(k) for k in resp.json().get("keys", [])}
    _KEYS.update(at=time.monotonic(), keys=keys)
    return keys


async def verify_token(token: str) -> str:
    """The email in a valid Access token for this application; raises ``PermissionError`` otherwise."""
    if not (settings.cf_access_team_domain and settings.cf_access_aud and settings.studio_owner_email):
        raise PermissionError("Studio's login is not configured (CF_ACCESS_TEAM_DOMAIN, CF_ACCESS_AUD, STUDIO_OWNER_EMAIL)")
    try:
        kid = jwt.get_unverified_header(token).get("kid")
    except jwt.PyJWTError as exc:
        raise PermissionError(f"unreadable token: {exc}") from exc
    keys = await _public_keys()
    if kid not in keys:
        _KEYS["at"] = 0.0
        keys = await _public_keys()
    if kid not in keys:
        raise PermissionError("the token was not signed by this Access team")
    try:
        claims = jwt.decode(token, keys[kid], algorithms=["RS256"], audience=settings.cf_access_aud,
                            issuer=f"https://{settings.cf_access_team_domain}")
    except jwt.PyJWTError as exc:
        raise PermissionError(f"invalid token: {exc}") from exc
    email = str(claims.get("email") or "").strip().lower()
    if not email:
        raise PermissionError("the token carries no email")
    return email


async def require_member(request: Request) -> Member:
    """FastAPI dependency: the signed-in member (the owner or an active guest), or 401/403."""
    if settings.studio_dev_no_auth:
        member = await members.ensure_owner()
        assert member is not None
        return member
    token = request.headers.get("cf-access-jwt-assertion") or request.cookies.get("CF_Authorization")
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "sign in through Cloudflare Access")
    try:
        email = await verify_token(token)
    except PermissionError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(exc)) from exc
    member = await members.by_email(email)
    if member is None or not member.active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "this account has no seat at Kirke Studio yet: "
                            "ask for one at https://kirkeai.org/studio")
    return member


async def require_owner(request: Request) -> Member:
    """FastAPI dependency: the owner only (the Members panel and its actions)."""
    member = await require_member(request)
    if not member.is_owner:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "only Studio's owner can do this")
    return member
