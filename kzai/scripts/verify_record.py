#!/usr/bin/env python3
"""Public Verifier v0 — rebuild KZAI public_hash and chain digests from the public API.

Stdlib only (urllib, json, hashlib, argparse). No starknet-py, no project imports.

  python kzai/scripts/verify_record.py
  python kzai/scripts/verify_record.py --symbol BTCUSDT \
      --rpc-url https://starknet-sepolia-rpc.publicnode.com \
      --contract 0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6

``full_hash`` covers private database rows and is NOT re-verified here; only
``public_hash`` (from ``/crowd/days``) and the SHA-256 chain linkage of each
anchor row are checked. Optionally compare the tip digest to SealRegistry.head
via JSON-RPC ``starknet_call``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
from typing import Any

API_DEFAULT = "https://kzai.org/api"
# get_selector_from_name("head") — pinned; see contracts/seal_registry
HEAD_SELECTOR = "0x1ddd711764f374af026b66ad9ae88a648267af49f32f226868b582df8d8d310"
SYMBOLS = ("BTCUSDT", "ETHUSDT", "STRKUSDT")
TICK = {"BTCUSDT": "BTC", "ETHUSDT": "ETH", "STRKUSDT": "STRK"}


def _get(url: str, headers: dict[str, str] | None = None) -> Any:
    # Cloudflare refuses urllib's default User-Agent with a 403, so name the client.
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "kzai-verify-record/0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")  # pragma: allowlist secret


def sha256_hex(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def public_hash(run: dict[str, Any], run_keys: list[str]) -> str:
    kept = {key: run[key] for key in run_keys}
    return sha256_hex(kept)


def chain_digest(prev: str, public: str, full: str, manifest: dict[str, Any]) -> str:
    manifest_hash = sha256_hex(manifest)
    return hashlib.sha256(f"{prev}|{public}|{full}|{manifest_hash}".encode("ascii")).hexdigest()


def felt_hex(text: str) -> str:
    return hex(int.from_bytes(text.encode("ascii"), "big"))


def starknet_head(rpc_url: str, contract: str, symbol: str, population: str) -> tuple[int, str]:
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "starknet_call",
        "params": [
            {
                "contract_address": contract,
                "entry_point_selector": HEAD_SELECTOR,
                "calldata": [felt_hex(symbol), felt_hex(population)],
            },
            "latest",
        ],
    }
    req = urllib.request.Request(
        rpc_url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.loads(resp.read().decode())
    if "error" in payload:
        raise RuntimeError(payload["error"])
    result = payload["result"]
    day = int(result[0], 16)
    low = int(result[1], 16)
    high = int(result[2], 16)
    digest = f"{(high << 128) | low:064x}"
    return day, digest


def verify_symbol(
    api_base: str,
    symbol: str,
    population: str,
    *,
    rpc_url: str | None = None,
    contract: str | None = None,
) -> int:
    tick = TICK.get(symbol, symbol)
    print(f"\n=== {tick} ({symbol}) / {population} ===")
    anchors_url = f"{api_base.rstrip('/')}/anchors/{symbol}?population={population}"
    try:
        body = _get(anchors_url)
    except urllib.error.HTTPError as exc:
        print(f"  FAIL: cannot fetch anchors ({exc})")
        return 1
    rows = body.get("anchors") or []
    if not rows:
        print("  no anchors")
        return 1

    failures = 0
    prev = "0" * 64
    tip_digest = None
    tip_day = None
    for row in rows:
        day = row["day"]
        manifest = row["manifest"]
        run_keys = manifest["run_keys"]
        day_url = f"{api_base.rstrip('/')}/crowd/days/{symbol}/{day}?population={population}"
        try:
            day_body = _get(day_url)
        except urllib.error.HTTPError as exc:
            print(f"  {day}  FAIL fetch /crowd/days ({exc})")
            failures += 1
            prev = row["root"]  # pragma: allowlist secret
            continue
        run = day_body["run"]
        rebuilt_public = public_hash(run, run_keys)
        if rebuilt_public != row["public_hash"]:
            # Genesis rows hash a list of [day, public_hash], not a single run.
            if (row.get("note") or "").startswith("genesis"):
                print(f"  {day}  genesis public_hash (not a single-run hash) — skip run rebuild")
            else:
                print(f"  {day}  FAIL public_hash mismatch")
                print(f"         stored  {row['public_hash']}")
                print(f"         rebuilt {rebuilt_public}")
                failures += 1
        else:
            print(f"  {day}  public_hash ok")

        rebuilt_chain = chain_digest(prev, row["public_hash"], row["full_hash"], manifest)
        stored_chain = row["root"]  # pragma: allowlist secret
        if rebuilt_chain != stored_chain:
            print(f"  {day}  FAIL chain digest mismatch")
            print(f"         stored  {stored_chain}")
            print(f"         rebuilt {rebuilt_chain}")
            failures += 1
        else:
            print(f"  {day}  chain digest ok")
        if row.get("prev_root") != prev:  # pragma: allowlist secret
            print(f"  {day}  FAIL prev digest linkage (expected {prev})")
            failures += 1
        prev = stored_chain
        tip_digest = stored_chain
        tip_day = day
        proof_name = f"kzai-{tick.lower()}-{day}.ots"
        print(f"         ots verify -d {stored_chain} {proof_name}")

    print("  note: full_hash covers private DB rows and is not checked publicly.")

    if rpc_url and contract and tip_digest and tip_day:
        try:
            head_day, head_digest = starknet_head(rpc_url, contract, symbol, population)
            want = int(tip_day.replace("-", ""))
            print(f"  SealRegistry head day={head_day} digest={head_digest[:16]}…")
            if head_day < want:
                print(f"  FAIL: on-chain head day {head_day} behind tip {want}")
                failures += 1
            elif head_digest != tip_digest and head_day == want:
                print("  FAIL: on-chain tip digest mismatch")
                failures += 1
            else:
                print("  SealRegistry tip ok (day caught up)")
        except Exception as exc:  # noqa: BLE001
            print(f"  FAIL: Starknet RPC ({exc!r})")
            failures += 1

    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-base", default=API_DEFAULT)
    parser.add_argument("--symbol", action="append", dest="symbols", default=None,
                        help="repeatable; default BTCUSDT ETHUSDT STRKUSDT")
    parser.add_argument("--population", default="crowd-v3")
    parser.add_argument("--rpc-url", default=None, help="optional Starknet JSON-RPC URL (Sepolia: https://starknet-sepolia-rpc.publicnode.com)")
    parser.add_argument("--contract", default=None, help="optional SealRegistry address (Sepolia: 0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6)")
    parser.add_argument("--check-starknet-head-only", action="store_true",
                        help="only compare SealRegistry.head to --expect-day-u32 (CI helper)")
    parser.add_argument("--expect-day-u32", type=int, default=None)
    args = parser.parse_args(argv)

    if args.check_starknet_head_only:
        if not (args.rpc_url and args.contract and args.expect_day_u32 and args.symbols):
            print("need --rpc-url --contract --expect-day-u32 --symbol", file=sys.stderr)
            return 2
        symbol = args.symbols[0]
        day, digest = starknet_head(args.rpc_url, args.contract, symbol, args.population)
        print(f"head day={day} digest={digest}")
        return 0 if day >= args.expect_day_u32 else 1

    symbols = args.symbols or list(SYMBOLS)
    code = 0
    for symbol in symbols:
        code |= verify_symbol(
            args.api_base, symbol.upper(), args.population,
            rpc_url=args.rpc_url, contract=args.contract,
        )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
