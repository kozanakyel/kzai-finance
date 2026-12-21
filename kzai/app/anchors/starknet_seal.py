"""Publish pending anchor digests onto SealRegistry. Never raises.

On-chain ``head(arena, population)`` is the source of truth: every ``anchors`` row
with ``day`` strictly after that head is queued, encoded, and submitted in one
v3 multicall. Results land in ``anchor_starknet`` only — append-only ``anchors``
rows are never rewritten. When Starknet settings are unset, this is a no-op.
"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from app.anchors.models import (
    STARKNET_FAILED,
    STARKNET_SUBMITTED,
    AnchorStarknet,
)
from app.anchors.ports import IAnchorStarknetStore, IAnchorStore
from app.anchors.starknet_encoding import day_to_u32, u32_to_day
from app.config.settings import settings
from app.infra.services.starknet_service import (
    ZERO_DIGEST,
    ISealRegistryClient,
    SealCalldata,
    StarknetSealClient,
    build_pending_seals,
)
from app.shared.logger import get_logger

logger = get_logger("anchors.starknet")


def starknet_configured() -> bool:
    return bool(
        settings.starknet_rpc_url
        and settings.starknet_contract_address
        and settings.starknet_account_address
        and settings.starknet_private_key
    )


def _client_from_settings() -> StarknetSealClient:
    chain = "SEPOLIA" if settings.starknet_network.lower() == "sepolia" else "MAINNET"
    return StarknetSealClient(
        rpc_url=settings.starknet_rpc_url,
        contract_address=settings.starknet_contract_address,
        account_address=settings.starknet_account_address,
        private_key=settings.starknet_private_key,
        chain_id=chain,
    )


async def _record(
    store: IAnchorStarknetStore,
    *,
    seal: SealCalldata,
    network: str,
    contract: str,
    status: str,
    tx_hash: str | None = None,
    error: str | None = None,
) -> None:
    now = datetime.utcnow()
    await store.upsert_anchor_starknet(
        AnchorStarknet(
            symbol=seal.symbol,
            population_id=seal.population_id,
            day=u32_to_day(seal.day_u32),
            chain_root=seal.digest_hex,  # pragma: allowlist secret
            network=network,
            contract_address=contract,
            tx_hash=tx_hash,
            status=status,
            error=error,
            created_at=now,
            updated_at=now,
        )
    )


async def publish_pending_seals(
    store: IAnchorStore | IAnchorStarknetStore,
    *,
    symbols: Sequence[str] | None = None,
    population_id: str | None = None,
    client: ISealRegistryClient | None = None,
    dry_run: bool = False,  # pragma: allowlist secret
) -> list[str]:
    """Catch every coin up to SealRegistry. Never raises; returns one status line per symbol."""
    lines: list[str] = []
    try:
        if not starknet_configured() and client is None:
            logger.info("starknet seal skipped: STARKNET_* settings unset")
            return ["skipped: unconfigured"]

        population = population_id or "crowd-v3"
        coins = [s.strip().upper() for s in (symbols or settings.crowd_symbols)]
        network = settings.starknet_network.lower() or "sepolia"
        contract = settings.starknet_contract_address
        rpc_client = client or _client_from_settings()

        batch: list[SealCalldata] = []
        for symbol in coins:
            try:
                anchors = await store.fetch_anchors(population, symbol)  # type: ignore[attr-defined]
                head_day, head_digest = await rpc_client.head(symbol, population)
                pending = build_pending_seals(symbol, population, anchors, head_day, head_digest)
                if not pending:
                    lines.append(f"{symbol}: synced (head day={head_day})")
                    continue
                batch.extend(pending)
                lines.append(
                    f"{symbol}: {len(pending)} pending after day={head_day} "
                    f"(through {pending[-1].day_u32})"
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("starknet head/plan failed for %s: %r", symbol, exc)
                lines.append(f"{symbol}: failed ({exc!r})")

        if not batch:
            return lines or ["ok: nothing pending"]

        if dry_run:
            lines.append(f"dry-run: would submit {len(batch)} seal(s) in one multicall")
            return lines

        try:
            tx_hash = await rpc_client.execute_seals(batch)
        except Exception as exc:  # noqa: BLE001
            logger.warning("starknet multicall failed: %r", exc)
            for seal in batch:
                try:
                    await _record(
                        store,  # type: ignore[arg-type]
                        seal=seal,
                        network=network,
                        contract=contract,
                        status=STARKNET_FAILED,
                        error=repr(exc),
                    )
                except Exception as persist_exc:  # noqa: BLE001
                    logger.warning("anchor_starknet persist failed: %r", persist_exc)
            lines.append(f"failed: multicall {exc!r}")
            return lines

        for seal in batch:
            try:
                await _record(
                    store,  # type: ignore[arg-type]
                    seal=seal,
                    network=network,
                    contract=contract,
                    status=STARKNET_SUBMITTED,
                    tx_hash=tx_hash,
                )
            except Exception as persist_exc:  # noqa: BLE001
                logger.warning("anchor_starknet persist failed: %r", persist_exc)

        lines.append(f"ok: submitted {len(batch)} seal(s) tx={tx_hash}")
        return lines
    except Exception as exc:  # noqa: BLE001 - never raise to CLI/cron
        logger.warning("starknet seal aborted: %r", exc)
        return [f"failed: {exc!r}"]


__all__ = ["publish_pending_seals", "starknet_configured", "day_to_u32", "ZERO_DIGEST"]
