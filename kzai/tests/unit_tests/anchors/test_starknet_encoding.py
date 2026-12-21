"""Golden tests for SealRegistry encoding. Pure, free."""
from __future__ import annotations

from datetime import date

import pytest

from app.anchors.models import ZERO_ROOT  # pragma: allowlist secret
from app.anchors.starknet_encoding import (
    arena_felt,
    day_to_u32,
    felt_to_short_string,
    is_zero_u256,
    population_felt,
    root_hex_to_u256,  # pragma: allowlist secret
    short_string_to_felt,
    u256_to_root_hex,  # pragma: allowlist secret
    u32_to_day,
)

pytestmark = pytest.mark.free

# Cairo short-string literals used in contracts/seal_registry tests.
BTCUSDT_FELT = int.from_bytes(b"BTCUSDT", "big")
CROWD_V3_FELT = int.from_bytes(b"crowd-v3", "big")

# 64-hex roots: low-only, high-only, and a mixed golden vector.  # pragma: allowlist secret
ROOT_LOW = "00000000000000000000000000000000" + "0000000000000000000000000000002a"  # pragma: allowlist secret
ROOT_HIGH = "00000000000000000000000000000001" + "00000000000000000000000000000000"  # pragma: allowlist secret
ROOT_MIXED = "0123456789abcdef0123456789abcdef" + "fedcba9876543210fedcba9876543210"  # pragma: allowlist secret
ROOT_MAX = "f" * 64  # pragma: allowlist secret


def test_day_round_trips_yyyymmdd():
    day = date(2026, 12, 20)
    assert day_to_u32(day) == 20261220
    assert u32_to_day(20261220) == day
    assert day_to_u32(date(2026, 1, 1)) == 20260101


def test_day_rejects_invalid_u32():
    with pytest.raises(ValueError):
        u32_to_day(0)
    with pytest.raises(ValueError):
        u32_to_day(20261301)  # month 13
    with pytest.raises(ValueError):
        u32_to_day(-1)


def test_short_string_felts_match_cairo_literals():
    assert arena_felt("BTCUSDT") == BTCUSDT_FELT
    assert population_felt("crowd-v3") == CROWD_V3_FELT
    assert felt_to_short_string(BTCUSDT_FELT) == "BTCUSDT"
    assert felt_to_short_string(CROWD_V3_FELT) == "crowd-v3"
    assert short_string_to_felt("ETHUSDT") == int.from_bytes(b"ETHUSDT", "big")


def test_short_string_rejects_empty_non_ascii_and_too_long():
    with pytest.raises(ValueError):
        short_string_to_felt("")
    with pytest.raises(ValueError):
        short_string_to_felt("café")
    with pytest.raises(ValueError):
        short_string_to_felt("x" * 32)


def test_root_hex_to_u256_low_high_layout():  # pragma: allowlist secret
    low, high = root_hex_to_u256(ROOT_LOW)  # pragma: allowlist secret
    assert low == 0x2A and high == 0
    assert u256_to_root_hex(low, high) == ROOT_LOW  # pragma: allowlist secret

    low, high = root_hex_to_u256(ROOT_HIGH)  # pragma: allowlist secret
    assert low == 0 and high == 1
    assert u256_to_root_hex(low, high) == ROOT_HIGH  # pragma: allowlist secret

    low, high = root_hex_to_u256(ROOT_MIXED)  # pragma: allowlist secret
    assert high == int("0123456789abcdef0123456789abcdef", 16)
    assert low == int("fedcba9876543210fedcba9876543210", 16)
    assert u256_to_root_hex(low, high) == ROOT_MIXED  # pragma: allowlist secret


def test_root_round_trip_max_and_zero_root():  # pragma: allowlist secret
    assert u256_to_root_hex(*root_hex_to_u256(ROOT_MAX)) == ROOT_MAX  # pragma: allowlist secret
    assert root_hex_to_u256(ZERO_ROOT) == (0, 0)  # pragma: allowlist secret
    assert is_zero_u256(0, 0)
    assert not is_zero_u256(1, 0)
    assert u256_to_root_hex(0, 0) == ZERO_ROOT  # pragma: allowlist secret


def test_root_accepts_0x_prefix_and_uppercase():  # pragma: allowlist secret
    assert root_hex_to_u256("0x" + ROOT_MIXED) == root_hex_to_u256(ROOT_MIXED)  # pragma: allowlist secret
    assert root_hex_to_u256(ROOT_MIXED.upper()) == root_hex_to_u256(ROOT_MIXED)  # pragma: allowlist secret


def test_root_rejects_bad_input():  # pragma: allowlist secret
    with pytest.raises(ValueError):
        root_hex_to_u256("abcd")  # pragma: allowlist secret
    with pytest.raises(ValueError):
        root_hex_to_u256("g" * 64)  # pragma: allowlist secret
    with pytest.raises(TypeError):
        root_hex_to_u256(None)  # type: ignore[arg-type]  # pragma: allowlist secret
    with pytest.raises(ValueError):
        u256_to_root_hex(-1, 0)  # pragma: allowlist secret
    with pytest.raises(ValueError):
        u256_to_root_hex(0, 1 << 128)  # pragma: allowlist secret


def test_golden_vector_matches_cairo_u256_shift():
    """Explicit integer identity: value == high<<128 | low (Cairo u256)."""
    digest = "a" * 32 + "b" * 32
    low, high = root_hex_to_u256(digest)  # pragma: allowlist secret
    value = int(digest, 16)
    assert value == (high << 128) | low
    assert f"{value:064x}" == digest
