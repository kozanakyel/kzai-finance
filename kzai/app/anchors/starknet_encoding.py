"""Encode anchor identifiers and SHA-256 roots for the SealRegistry Cairo ABI.  # pragma: allowlist secret

Pure domain helpers: no I/O, no Starknet client. Layout matches
``contracts/seal_registry`` and the off-chain anchor model (``symbol`` /
``population_id`` / ``day`` / 64-hex digests in ``app.anchors.models``).

* ``arena`` / ``population`` — Cairo short-string ``felt252`` (≤ 31 ASCII bytes).
* ``day`` — ``YYYYMMDD`` as ``u32`` (e.g. 2026-12-20 → ``20261220``).
* ``root`` — 32-byte SHA-256 as Starknet ``u256 { low, high }`` where the integer  # pragma: allowlist secret
  value is ``high << 128 | low`` (Cairo's native ``u256`` layout).
"""
from __future__ import annotations

from datetime import date

# felt252 holds at most 31 bytes as a Starknet short string.
_MAX_SHORT_STRING_BYTES = 31
_U128_MASK = (1 << 128) - 1
_HEX_ROOT_LEN = 64  # pragma: allowlist secret

U256 = tuple[int, int]  # (low, high) — both unsigned 128-bit


def day_to_u32(day: date) -> int:
    """``date(2026, 12, 20)`` → ``20261220``."""
    return day.year * 10_000 + day.month * 100 + day.day


def u32_to_day(value: int) -> date:
    """``20261220`` → ``date(2026, 12, 20)``. Rejects non-positive and malformed packs."""
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValueError(f"day u32 must be a positive int, got {value!r}")
    year, rem = divmod(value, 10_000)
    month, day = divmod(rem, 100)
    try:
        return date(year, month, day)
    except ValueError as exc:
        raise ValueError(f"day u32 {value} is not a calendar date") from exc


def short_string_to_felt(text: str) -> int:
    """ASCII short string → ``felt252`` integer (big-endian), as Cairo ``'BTCUSDT'``."""
    if not isinstance(text, str) or not text:
        raise ValueError("short string must be a non-empty str")
    raw = text.encode("ascii")
    if len(raw) > _MAX_SHORT_STRING_BYTES:
        raise ValueError(f"short string exceeds {_MAX_SHORT_STRING_BYTES} bytes: {text!r}")
    return int.from_bytes(raw, "big")


def felt_to_short_string(value: int) -> str:
    """Inverse of ``short_string_to_felt`` for values that encode printable ASCII."""
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"felt must be a non-negative int, got {value!r}")
    if value.bit_length() > 251:
        raise ValueError("felt exceeds felt252 range")
    length = max(1, (value.bit_length() + 7) // 8)
    raw = value.to_bytes(length, "big")
    try:
        return raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("felt is not an ASCII short string") from exc


def arena_felt(symbol: str) -> int:
    """Trading symbol as on-chain ``arena`` (e.g. ``BTCUSDT``)."""
    return short_string_to_felt(symbol)


def population_felt(population_id: str) -> int:
    """Crowd id as on-chain ``population`` (e.g. ``crowd-v3``)."""
    return short_string_to_felt(population_id)


def root_hex_to_u256(hex_root: str) -> U256:  # pragma: allowlist secret
    """64 lowercase/uppercase hex chars → ``(low, high)`` for Cairo ``u256``."""
    if not isinstance(hex_root, str):  # pragma: allowlist secret
        raise TypeError("hex root must be a str")  # pragma: allowlist secret
    text = hex_root[2:] if hex_root.startswith(("0x", "0X")) else hex_root  # pragma: allowlist secret
    if len(text) != _HEX_ROOT_LEN:  # pragma: allowlist secret
        raise ValueError(f"hex root must be {_HEX_ROOT_LEN} characters, got {len(text)}")  # pragma: allowlist secret
    try:
        value = int(text, 16)
    except ValueError as exc:
        raise ValueError(f"hex root is not hexadecimal: {hex_root!r}") from exc  # pragma: allowlist secret
    low = value & _U128_MASK
    high = value >> 128
    return low, high


def u256_to_root_hex(low: int, high: int) -> str:  # pragma: allowlist secret
    """Cairo ``u256 { low, high }`` → 64-char lowercase hex (no ``0x``)."""
    for name, part in (("low", low), ("high", high)):
        if not isinstance(part, int) or isinstance(part, bool) or part < 0 or part > _U128_MASK:
            raise ValueError(f"u256 {name} must be an int in [0, 2**128), got {part!r}")
    value = (high << 128) | low
    return f"{value:064x}"


def is_zero_u256(low: int, high: int) -> bool:
    return low == 0 and high == 0


__all__ = [
    "U256",
    "arena_felt",
    "day_to_u32",
    "felt_to_short_string",
    "is_zero_u256",
    "population_felt",
    "root_hex_to_u256",  # pragma: allowlist secret
    "short_string_to_felt",
    "u256_to_root_hex",  # pragma: allowlist secret
    "u32_to_day",
]
