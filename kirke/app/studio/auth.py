"""Who may use Studio: the owner, signed in through Cloudflare Access.

Cloudflare Access sits in front of studio.kirkeai.org: only the owner's email gets past its login
(a one-time code to the inbox, or Google). Access then sends every request with a signed JWT in
``Cf-Access-Jwt-Assertion``. Studio does not trust the network: it checks that JWT itself against
the team's public keys, the application's AUD tag and the owner's email, so a request that reaches
the server some other way (straight to the IP, a forged header) is refused.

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
    email = str(claims.get("email") or "").lower()
    if email != settings.studio_owner_email.lower():
        raise PermissionError("this account is not Studio's owner")
    return email


async def require_owner(request: Request) -> str:
    """FastAPI dependency: the owner's email, or 401/403."""
    if settings.studio_dev_no_auth:
        return "dev@localhost"
    token = request.headers.get("cf-access-jwt-assertion") or request.cookies.get("CF_Authorization")
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "sign in through Cloudflare Access")
    try:
        return await verify_token(token)
    except PermissionError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(exc)) from exc
