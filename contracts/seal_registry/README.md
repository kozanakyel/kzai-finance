# SealRegistry

Immutable Starknet contract that publishes KZAI daily SHA-256 seal roots <!-- pragma: allowlist secret -->
(`anchors.[REDACTED]` / chain tips) for public verification.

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

Requires [Scarb](https://docs.swmansion.com/scarb/) 2.11.x and
[Starknet Foundry](https://foundry-rs.github.io/starknet-foundry/) (`snforge`) 0.45.x.

```bash
cd contracts/seal_registry
scarb build
snforge test
# or: scarb test
```

Python encoding helpers that match this layout live in
`kzai/app/anchors/starknet_encoding.py` (hex root ↔ `u256`, short-string felts, <!-- pragma: allowlist secret -->
`date` ↔ `YYYYMMDD`).

## ABI sketch

- `seal(arena, population, day, prev_root, root)` — writer only <!-- pragma: allowlist secret -->
- `root_of(arena, population, day) -> u256` — `0` if unsealed <!-- pragma: allowlist secret -->
- `head(arena, population) -> (day, root)` — `(0, 0)` before genesis <!-- pragma: allowlist secret -->
- `writer() -> ContractAddress` / `set_writer(new_writer)` — owner only
- Ownable: `owner`, `transfer_ownership`, `renounce_ownership`

Events: `Sealed` (keys: `arena`, `day`) and `WriterUpdated` (keys: previous /
new writer).
