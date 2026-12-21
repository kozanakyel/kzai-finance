"""SealRegistry sidecar: head catch-up, multicall batching, never-raises. Free/mocked."""
from __future__ import annotations

from datetime import date, datetime
from types import SimpleNamespace

import pytest

from app.anchors.models import (
    STARKNET_FAILED,
    STARKNET_SUBMITTED,
    ZERO_ROOT,  # pragma: allowlist secret
    Anchor,
    AnchorStarknet,
)
from app.anchors.starknet_encoding import day_to_u32
from app.anchors.starknet_seal import publish_pending_seals, starknet_configured
from app.infra.db.mappers import anchor_starknet_mapper
from app.infra.services.starknet_service import (
    SealCalldata,
    build_pending_seals,
)

pytestmark = pytest.mark.free

POP = "crowd-v3"
MANIFEST = {"spec": 1, "tables": {"crowd_runs": ["run_id"]}, "run_keys": ["run_id"]}


def _digest(n: int) -> str:
    return f"{n:064x}"


def _anchor(symbol: str, day: date, digest: str, prev: str = ZERO_ROOT) -> Anchor:  # pragma: allowlist secret
    return Anchor(
        symbol=symbol,
        population_id=POP,
        day=day,
        public_hash=_digest(1),
        full_hash=_digest(2),
        prev_root=prev,  # pragma: allowlist secret
        root=digest,  # pragma: allowlist secret
        manifest=MANIFEST,
        created_at=datetime(2026, 12, 20),
    )


class FakeStore:
    def __init__(self, anchors_by_symbol: dict[str, list[Anchor]] | None = None) -> None:
        self.anchors_by_symbol = anchors_by_symbol or {}
        self.upserts: list[AnchorStarknet] = []

    async def fetch_anchors(self, population_id: str, symbol: str) -> list[Anchor]:
        assert population_id == POP
        return list(self.anchors_by_symbol.get(symbol, []))

    async def upsert_anchor_starknet(self, row: AnchorStarknet) -> None:
        self.upserts.append(row)

    async def fetch_anchor_starknet(
        self, population_id: str, symbol: str, network: str
    ) -> list[AnchorStarknet]:
        return [r for r in self.upserts if r.symbol == symbol and r.network == network]


class FakeClient:
    def __init__(
        self,
        heads: dict[tuple[str, str], tuple[int, str]] | None = None,
        *,
        fail_head: Exception | None = None,
        fail_execute: Exception | None = None,
        tx_hash: str = "0xabc",
    ) -> None:
        self.heads = heads or {}
        self.fail_head = fail_head
        self.fail_execute = fail_execute
        self.tx_hash = tx_hash
        self.executed: list[list[SealCalldata]] = []

    async def head(self, symbol: str, population_id: str) -> tuple[int, str]:
        if self.fail_head is not None:
            raise self.fail_head
        return self.heads.get((symbol, population_id), (0, ZERO_ROOT))  # pragma: allowlist secret

    async def execute_seals(self, seals) -> str:
        if self.fail_execute is not None:
            raise self.fail_execute
        self.executed.append(list(seals))
        return self.tx_hash


def _configure(monkeypatch, **over) -> None:
    from app.config.settings import settings

    defaults = {
        "starknet_rpc_url": "https://rpc.example",
        "starknet_contract_address": "0xcontract",
        "starknet_account_address": "0xaccount",
        "starknet_private_key": "0xkey",
        "starknet_network": "sepolia",
        "crowd_symbols": ["BTCUSDT", "ETHUSDT", "STRKUSDT"],
    }
    defaults.update(over)
    for key, value in defaults.items():
        monkeypatch.setattr(settings, key, value)


# ── build_pending_seals (pure) ───────────────────────────────────────────────

def test_pending_from_empty_head_is_full_chain_oldest_first():
    a1 = _anchor("BTCUSDT", date(2026, 12, 18), _digest(10))
    a2 = _anchor("BTCUSDT", date(2026, 12, 19), _digest(11), prev=_digest(10))
    a3 = _anchor("BTCUSDT", date(2026, 12, 20), _digest(12), prev=_digest(11))
    pending = build_pending_seals("BTCUSDT", POP, [a1, a2, a3], 0, ZERO_ROOT)  # pragma: allowlist secret
    assert [p.day_u32 for p in pending] == [20261218, 20261219, 20261220]
    assert pending[0].prev_hex == ZERO_ROOT  # pragma: allowlist secret
    assert pending[1].prev_hex == _digest(10)
    assert pending[2].digest_hex == _digest(12)


def test_pending_mid_chain_skips_days_at_or_before_head():
    a1 = _anchor("BTCUSDT", date(2026, 12, 18), _digest(10))
    a2 = _anchor("BTCUSDT", date(2026, 12, 19), _digest(11), prev=_digest(10))
    a3 = _anchor("BTCUSDT", date(2026, 12, 20), _digest(12), prev=_digest(11))
    pending = build_pending_seals("BTCUSDT", POP, [a1, a2, a3], 20261219, _digest(11))
    assert len(pending) == 1
    assert pending[0].day_u32 == 20261220
    assert pending[0].prev_hex == _digest(11)
    assert pending[0].digest_hex == _digest(12)


def test_pending_synced_is_empty():
    a1 = _anchor("BTCUSDT", date(2026, 12, 20), _digest(12))
    assert build_pending_seals("BTCUSDT", POP, [a1], 20261220, _digest(12)) == []


# ── publish_pending_seals ────────────────────────────────────────────────────

async def test_skips_gracefully_when_env_unconfigured(monkeypatch):
    _configure(
        monkeypatch,
        starknet_rpc_url="",
        starknet_contract_address="",
        starknet_account_address="",
        starknet_private_key="",
    )
    assert starknet_configured() is False  # pragma: allowlist secret
    lines = await publish_pending_seals(FakeStore())
    assert lines == ["skipped: unconfigured"]


async def test_catchup_from_genesis_batches_all_coins_in_one_multicall(monkeypatch):
    _configure(monkeypatch)
    store = FakeStore(
        {
            "BTCUSDT": [_anchor("BTCUSDT", date(2026, 12, 19), _digest(21)),
                        _anchor("BTCUSDT", date(2026, 12, 20), _digest(22), prev=_digest(21))],
            "ETHUSDT": [_anchor("ETHUSDT", date(2026, 12, 20), _digest(31))],
            "STRKUSDT": [_anchor("STRKUSDT", date(2026, 12, 20), _digest(41))],
        }
    )
    client = FakeClient()  # all heads empty
    lines = await publish_pending_seals(
        store,
        symbols=["BTCUSDT", "ETHUSDT", "STRKUSDT"],
        population_id=POP,
        client=client,
    )
    assert len(client.executed) == 1
    batch = client.executed[0]
    assert [s.symbol for s in batch] == ["BTCUSDT", "BTCUSDT", "ETHUSDT", "STRKUSDT"]
    assert [s.day_u32 for s in batch] == [20261219, 20261220, 20261220, 20261220]
    assert all(u.status == STARKNET_SUBMITTED and u.tx_hash == "0xabc" for u in store.upserts)
    assert len(store.upserts) == 4
    assert any("ok: submitted 4 seal" in line for line in lines)


async def test_mid_chain_catchup_only_days_after_head(monkeypatch):
    _configure(monkeypatch)
    store = FakeStore(
        {
            "BTCUSDT": [
                _anchor("BTCUSDT", date(2026, 12, 18), _digest(10)),
                _anchor("BTCUSDT", date(2026, 12, 19), _digest(11), prev=_digest(10)),
                _anchor("BTCUSDT", date(2026, 12, 20), _digest(12), prev=_digest(11)),
            ]
        }
    )
    client = FakeClient(heads={("BTCUSDT", POP): (20261219, _digest(11))})
    lines = await publish_pending_seals(
        store, symbols=["BTCUSDT"], population_id=POP, client=client,
    )
    assert len(client.executed[0]) == 1
    assert client.executed[0][0].day_u32 == 20261220
    assert client.executed[0][0].prev_hex == _digest(11)
    assert store.upserts[0].day == date(2026, 12, 20)
    assert store.upserts[0].chain_root == _digest(12)  # pragma: allowlist secret
    assert any("1 pending" in line for line in lines)


async def test_idempotent_noop_when_already_synced(monkeypatch):
    _configure(monkeypatch)
    tip = _digest(12)
    store = FakeStore(
        {"BTCUSDT": [_anchor("BTCUSDT", date(2026, 12, 20), tip)]}
    )
    client = FakeClient(heads={("BTCUSDT", POP): (20261220, tip)})
    lines = await publish_pending_seals(
        store, symbols=["BTCUSDT"], population_id=POP, client=client,
    )
    assert client.executed == []
    assert store.upserts == []
    assert lines == ["BTCUSDT: synced (head day=20261220)"]


async def test_dry_run_plans_without_submit_or_persist(monkeypatch):
    _configure(monkeypatch)
    store = FakeStore(
        {"BTCUSDT": [_anchor("BTCUSDT", date(2026, 12, 20), _digest(12))]}
    )
    client = FakeClient()
    lines = await publish_pending_seals(
        store, symbols=["BTCUSDT"], population_id=POP, client=client, dry_run=True,
    )
    assert client.executed == []
    assert store.upserts == []
    assert any("dry-run" in line for line in lines)


async def test_rpc_failure_never_raises_and_records_failed(monkeypatch):
    _configure(monkeypatch)
    store = FakeStore(
        {"BTCUSDT": [_anchor("BTCUSDT", date(2026, 12, 20), _digest(12))]}
    )
    client = FakeClient(fail_execute=RuntimeError("rpc down"))
    lines = await publish_pending_seals(
        store, symbols=["BTCUSDT"], population_id=POP, client=client,
    )
    assert any("failed: multicall" in line for line in lines)
    assert len(store.upserts) == 1
    assert store.upserts[0].status == STARKNET_FAILED
    assert "rpc down" in (store.upserts[0].error or "")


async def test_head_failure_per_symbol_never_raises(monkeypatch):
    _configure(monkeypatch)
    store = FakeStore(
        {
            "BTCUSDT": [_anchor("BTCUSDT", date(2026, 12, 20), _digest(12))],
            "ETHUSDT": [_anchor("ETHUSDT", date(2026, 12, 20), _digest(31))],
        }
    )
    client = FakeClient(fail_head=ConnectionError("no rpc"))
    lines = await publish_pending_seals(
        store, symbols=["BTCUSDT", "ETHUSDT"], population_id=POP, client=client,
    )
    assert client.executed == []
    assert all("failed" in line for line in lines)
    assert store.upserts == []


# ── anchor_starknet mapper / domain persistence shape ────────────────────────

def test_anchor_starknet_mapper_round_trip():
    now = datetime(2026, 12, 20, 1, 47)
    row = AnchorStarknet(
        symbol="BTCUSDT",
        population_id=POP,
        day=date(2026, 12, 20),
        chain_root=_digest(99),  # pragma: allowlist secret
        network="sepolia",
        contract_address="0xcontract",
        tx_hash="0xtx",
        status=STARKNET_SUBMITTED,
        error=None,
        created_at=now,
        updated_at=now,
    )
    payload = anchor_starknet_mapper.domain_to_orm_dict(row)
    assert payload["symbol"] == "BTCUSDT"
    assert payload["chain_root"] == _digest(99)  # pragma: allowlist secret
    assert payload["status"] == STARKNET_SUBMITTED
    orm = SimpleNamespace(**payload)
    back = anchor_starknet_mapper.orm_to_domain(orm)
    assert back.model_dump() == row.model_dump()


def test_day_u32_matches_pending_encoding():
    day = date(2026, 12, 20)
    a = _anchor("BTCUSDT", day, _digest(1))
    pending = build_pending_seals("BTCUSDT", POP, [a], 0, ZERO_ROOT)  # pragma: allowlist secret
    assert pending[0].day_u32 == day_to_u32(day) == 20261220
