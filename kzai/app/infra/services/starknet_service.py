"""Starknet JSON-RPC client for SealRegistry (v3 transactions via starknet-py).

Injectable for unit tests: pass a stub with the same async methods. Production
builds an Account on FullNodeClient from settings. Never raises out of the
public helpers used by the sidecar — callers wrap further if needed.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, Sequence

from app.anchors.starknet_encoding import (
    arena_felt,
    day_to_u32,
    population_felt,
    root_hex_to_u256,  # pragma: allowlist secret
    u256_to_root_hex,  # pragma: allowlist secret
)
from app.shared.logger import get_logger

logger = get_logger("starknet")

ZERO_DIGEST = "0" * 64


@dataclass(frozen=True)
class SealCalldata:
    """One ``seal`` invocation ready for a Starknet multicall."""

    symbol: str
    population_id: str
    day_u32: int
    prev_hex: str
    digest_hex: str


class ISealRegistryClient(Protocol):
    async def head(self, symbol: str, population_id: str) -> tuple[int, str]:
        """On-chain ``head(arena, population)`` → ``(day_u32, digest_hex)``; empty is ``(0, zeros)``."""

    async def execute_seals(self, seals: Sequence[SealCalldata]) -> str:
        """Submit all seals in one v3 multicall; return the transaction hash hex."""


def _addr_int(value: str) -> int:
    return int(value, 0)


def _seal_calldata(seal: SealCalldata) -> list[int]:
    prev_low, prev_high = root_hex_to_u256(seal.prev_hex)  # pragma: allowlist secret
    dig_low, dig_high = root_hex_to_u256(seal.digest_hex)  # pragma: allowlist secret
    return [
        arena_felt(seal.symbol),
        population_felt(seal.population_id),
        seal.day_u32,
        prev_low,
        prev_high,
        dig_low,
        dig_high,
    ]


def _parse_head_result(result: Sequence[int]) -> tuple[int, str]:
    if len(result) < 3:
        return 0, ZERO_DIGEST
    day_u32 = int(result[0])
    low, high = int(result[1]), int(result[2])
    return day_u32, u256_to_root_hex(low, high)  # pragma: allowlist secret


class StarknetSealClient:
    """Live SealRegistry client (starknet-py Account + FullNodeClient)."""

    def __init__(
        self,
        *,
        rpc_url: str,
        contract_address: str,
        account_address: str,
        private_key: str,
        chain_id: str | None = None,
    ) -> None:
        from starknet_py.hash.selector import get_selector_from_name
        from starknet_py.net.account.account import Account
        from starknet_py.net.full_node_client import FullNodeClient
        from starknet_py.net.models import StarknetChainId
        from starknet_py.net.signer.stark_curve_signer import KeyPair

        self._contract = _addr_int(contract_address)
        self._selector_head = get_selector_from_name("head")
        self._selector_seal = get_selector_from_name("seal")
        client = FullNodeClient(node_url=rpc_url)
        key = KeyPair.from_private_key(private_key)
        # Sepolia is the default test network for this sidecar.
        resolved_chain = StarknetChainId.SEPOLIA
        if chain_id:
            resolved_chain = getattr(StarknetChainId, chain_id.upper(), StarknetChainId.SEPOLIA)
        self._account = Account(
            client=client,
            address=_addr_int(account_address),
            key_pair=key,
            chain=resolved_chain,
        )

    async def head(self, symbol: str, population_id: str) -> tuple[int, str]:
        from starknet_py.net.client_models import Call

        call = Call(
            to_addr=self._contract,
            selector=self._selector_head,
            calldata=[arena_felt(symbol), population_felt(population_id)],
        )
        result = await self._account.client.call_contract(call)
        return _parse_head_result(result)

    async def execute_seals(self, seals: Sequence[SealCalldata]) -> str:
        from starknet_py.net.client_models import Call

        if not seals:
            raise ValueError("no seals to execute")
        calls = [
            Call(
                to_addr=self._contract,
                selector=self._selector_seal,
                calldata=_seal_calldata(seal),
            )
            for seal in seals
        ]
        sent = await self._account.execute_v3(calls, auto_estimate=True)
        tx = getattr(sent, "transaction_hash", None) or getattr(sent, "hash", None)
        if tx is None:
            raise RuntimeError(f"execute_v3 returned no transaction hash: {sent!r}")
        return hex(tx) if isinstance(tx, int) else str(tx)


def build_pending_seals(
    symbol: str,
    population_id: str,
    anchors: Sequence,  # Anchor rows, oldest first
    head_day_u32: int,
    head_digest_hex: str,
) -> list[SealCalldata]:
    """Anchors strictly after the on-chain head, linked for one multicall chain."""
    pending = [a for a in anchors if day_to_u32(a.day) > head_day_u32]
    if not pending:
        return []
    prev = head_digest_hex if head_day_u32 else ZERO_DIGEST
    out: list[SealCalldata] = []
    for anchor in pending:
        digest = anchor.root  # pragma: allowlist secret
        out.append(
            SealCalldata(
                symbol=symbol,
                population_id=population_id,
                day_u32=day_to_u32(anchor.day),
                prev_hex=prev,
                digest_hex=digest,
            )
        )
        prev = digest
    return out
