"""What must never be stored: keys, tokens, passwords. A body that holds one is not kept at all."""
from __future__ import annotations

import os
import re
from collections.abc import Mapping
from urllib.parse import urlsplit

from app.config.settings import settings

_NAMES = re.compile(r"KEY|SECRET|TOKEN|PASSWORD|PASSWD|_PW$", re.IGNORECASE)
_SHAPES = {
    "an Anthropic key": re.compile(rb"sk-ant-[A-Za-z0-9_\-]{20,}"),
    "an API key": re.compile(rb"\bsk-(?:proj-|or-|lf-)?[A-Za-z0-9_\-]{32,}"),
    "an AWS key": re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
    "a GitHub token": re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{36,}"),
    "a private key": re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "a database address with a password": re.compile(rb"postgres(?:ql)?(?:\+\w+)?://[^\s:/@]+:[^\s@]+@"),
}


def _password(address: str) -> str:
    try:
        return urlsplit(address).password or ""
    except ValueError:
        return ""


def secret_values(env: Mapping[str, str] | None = None) -> dict[str, bytes]:
    """The secrets this process holds, by name: the surest thing to look for. They come from the
    environment and from the settings, which may have read them from a .env file."""
    if env is None:
        env = {**{k: v for k, v in settings.model_dump().items() if isinstance(v, str)}, **os.environ}
    out: dict[str, bytes] = {}
    for name, value in env.items():
        value = value.strip()
        if _NAMES.search(name) and len(value) >= 12:
            out[name] = value.encode()
        elif "://" in value and len(password := _password(value)) >= 8:
            out[name] = password.encode()
    return out


def find_secret(data: bytes, secrets: Mapping[str, bytes]) -> str | None:
    """What was found, in words that never repeat the secret; None when the text is clean."""
    for name, value in secrets.items():
        if value in data:
            return f"holds the value of {name}"
    for what, shape in _SHAPES.items():
        if shape.search(data):
            return f"looks like it holds {what}"
    return None
