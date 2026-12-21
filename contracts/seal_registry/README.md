# SealRegistry

Immutable Starknet contract that publishes KZAI daily SHA-256 seal roots <!-- pragma: allowlist secret -->
(`anchors.root` / chain tips) for public verification. <!-- pragma: allowlist secret -->

One append-only chain per `(arena, population)`:

| Field | On-chain type | Off-chain meaning |
| --- | --- | --- |
| `arena` | `felt252` short string | trading symbol, e.g. `BTCUSDT` |
| `population` | `felt252` short string | crowd id, e.g. `crowd-v3` |
| `day` | `u32` | `YYYYMMDD` (e.g. `20261220`) |
| `root` / `prev_root` | `u256` | 32-byte SHA-256 as `high << 128 \| low` | <!-- pragma: allowlist secret -->

## Why immutable

The contract is **not upgradeable**: there is no proxy, no class-hash swap, and
no admin path that can rewrite a past seal. A cold **owner** (OpenZeppelin
`Ownable`) may only rotate the hot **writer** key via `set_writer`. Continuity
is enforced on every `seal`: genesis requires `prev_root == 0`; later days <!-- pragma: allowlist secret -->
require `prev_root == head.root` and a strictly greater `day`. <!-- pragma: allowlist secret -->

## Build and test

Requires [Scarb](https://docs.swmansion.com/scarb/) **2.22.0** (Cairo 2.22.0, Sierra 1.10.0) and
[Starknet Foundry](https://foundry-rs.github.io/starknet-foundry/) (`snforge`) **0.62.0**.

```bash
cd contracts/seal_registry
scarb build
snforge test
# or: scarb test
```

Python encoding helpers that match this layout live in
`kzai/app/anchors/starknet_encoding.py` (hex root ↔ `u256`, short-string felts, <!-- pragma: allowlist secret -->
`date` ↔ `YYYYMMDD`).

## Public Verifier v0

A **stdlib-only** script rebuilds `public_hash` and the SHA-256 chain digests from
the public API and optionally compares the tip to `SealRegistry.head` via JSON-RPC
`starknet_call` (no `starknet-py`):

```bash
python kzai/scripts/verify_record.py
python kzai/scripts/verify_record.py \
  --rpc-url https://starknet-sepolia-rpc.publicnode.com \
  --contract 0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6
```

`full_hash` covers private database rows and is not re-verified publicly. See also
the root [README](../../README.md#verify-the-public-record). <!-- pragma: allowlist secret -->

## Deployed addresses

| Network | Field | Value |
| --- | --- | --- |
| Starknet Sepolia (`SN_SEPOLIA`) | Contract | [`0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6`](https://sepolia.starkscan.co/contract/0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6) |
| | Class hash | `0x037c501823ac0f7fe2faf989d3507da47b33ff89dc54b7cebe9fea28c076f9db` |
| | Starkscan | [sepolia.starkscan.co](https://sepolia.starkscan.co/contract/0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6) |
| | Voyager | [sepolia.voyager.online](https://sepolia.voyager.online/contract/0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6) |
| | Public RPC | `https://starknet-sepolia-rpc.publicnode.com` |

Mainnet: not deployed yet.

## ABI sketch

- `seal(arena, population, day, prev_root, root)` — writer only <!-- pragma: allowlist secret -->
- `root_of(arena, population, day) -> u256` — `0` if unsealed <!-- pragma: allowlist secret -->
- `head(arena, population) -> (day, root)` — `(0, 0)` before genesis <!-- pragma: allowlist secret -->
- `writer() -> ContractAddress` / `set_writer(new_writer)` — owner only
- Ownable: `owner`, `transfer_ownership`, `renounce_ownership`

Events: `Sealed` (keys: `arena`, `day`) and `WriterUpdated` (keys: previous /
new writer).
