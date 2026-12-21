"""Public Verifier v0: public_hash, chain linkage, Starknet JSON-RPC. Stdlib script, free."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.free

# Load the stdlib script without going through app.*
SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import verify_record as vr  # noqa: E402


def _sha_json(value) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")  # pragma: allowlist secret
    ).hexdigest()


def _chain(prev: str, public: str, full: str, manifest: dict) -> str:
    mh = _sha_json(manifest)
    return hashlib.sha256(f"{prev}|{public}|{full}|{mh}".encode("ascii")).hexdigest()


MANIFEST = {"spec": 1, "tables": {"crowd_runs": ["run_id"]}, "run_keys": ["run_id", "verdict"]}
RUN = {"run_id": "abc", "verdict": "bullish", "extra": "ignored"}


def test_public_hash_matches_canonical_kept_keys():
    got = vr.public_hash(RUN, MANIFEST["run_keys"])
    kept = {k: RUN[k] for k in MANIFEST["run_keys"]}
    assert got == _sha_json(kept)
    assert got != vr.public_hash({**RUN, "verdict": "bearish"}, MANIFEST["run_keys"])


def test_chain_digest_links_prev_public_full_manifest():
    prev = "0" * 64
    public = vr.public_hash(RUN, MANIFEST["run_keys"])
    full = "ab" * 32
    assert vr.chain_digest(prev, public, full, MANIFEST) == _chain(prev, public, full, MANIFEST)


def test_felt_hex_short_string():
    assert vr.felt_hex("BTCUSDT") == hex(int.from_bytes(b"BTCUSDT", "big"))
    assert vr.felt_hex("crowd-v3") == hex(int.from_bytes(b"crowd-v3", "big"))


def test_starknet_head_parses_day_and_u256(monkeypatch):
    digest = "0123456789abcdef" * 4
    value = int(digest, 16)
    low, high = value & ((1 << 128) - 1), value >> 128
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "result": [hex(20261220), hex(low), hex(high)],
    }

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False  # pragma: allowlist secret

        def read(self):
            return json.dumps(payload).encode()

    with patch("urllib.request.urlopen", return_value=Resp()):
        day, got = vr.starknet_head("https://rpc.example", "0xcontract", "BTCUSDT", "crowd-v3")
    assert day == 20261220
    assert got == digest


def test_starknet_head_raises_on_rpc_error():
    payload = {"jsonrpc": "2.0", "id": 1, "error": {"code": -1, "message": "boom"}}

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False  # pragma: allowlist secret

        def read(self):
            return json.dumps(payload).encode()

    with patch("urllib.request.urlopen", return_value=Resp()):
        with pytest.raises(RuntimeError):
            vr.starknet_head("https://rpc.example", "0xcontract", "BTCUSDT", "crowd-v3")


def test_verify_symbol_ok_and_prints_ots_command(capsys):
    public = vr.public_hash(RUN, MANIFEST["run_keys"])
    full = "cd" * 32
    prev = "0" * 64
    digest = _chain(prev, public, full, MANIFEST)
    anchors = {
        "anchors": [
            {
                "day": "2026-12-20",
                "public_hash": public,
                "full_hash": full,
                "prev_root": prev,  # pragma: allowlist secret
                "root": digest,  # pragma: allowlist secret
                "manifest": MANIFEST,
                "note": None,
            }
        ]
    }
    day_body = {"run": RUN}

    def fake_get(url, headers=None):
        if "/anchors/" in url:
            return anchors
        if "/crowd/days/" in url:
            return day_body
        raise AssertionError(url)

    with patch.object(vr, "_get", side_effect=fake_get):
        code = vr.verify_symbol("https://kzai.org/api", "BTCUSDT", "crowd-v3")
    out = capsys.readouterr().out
    assert code == 0
    assert "public_hash ok" in out
    assert "chain digest ok" in out
    assert f"ots verify -d {digest} kzai-btc-2026-12-20.ots" in out
    assert "full_hash covers private DB rows" in out


def test_verify_symbol_detects_public_hash_mismatch(capsys):
    public = vr.public_hash(RUN, MANIFEST["run_keys"])
    full = "cd" * 32
    prev = "0" * 64
    digest = _chain(prev, public, full, MANIFEST)
    anchors = {
        "anchors": [
            {
                "day": "2026-12-20",
                "public_hash": "ff" * 32,  # wrong
                "full_hash": full,
                "prev_root": prev,  # pragma: allowlist secret
                "root": digest,  # pragma: allowlist secret
                "manifest": MANIFEST,
                "note": None,
            }
        ]
    }

    def fake_get(url, headers=None):
        if "/anchors/" in url:
            return anchors
        return {"run": RUN}

    with patch.object(vr, "_get", side_effect=fake_get):
        code = vr.verify_symbol("https://kzai.org/api", "BTCUSDT", "crowd-v3")
    assert code == 1
    assert "FAIL public_hash mismatch" in capsys.readouterr().out


def test_verify_symbol_detects_chain_mismatch(capsys):
    public = vr.public_hash(RUN, MANIFEST["run_keys"])
    full = "cd" * 32
    prev = "0" * 64
    anchors = {
        "anchors": [
            {
                "day": "2026-12-20",
                "public_hash": public,
                "full_hash": full,
                "prev_root": prev,  # pragma: allowlist secret
                "root": "ee" * 32,  # wrong  # pragma: allowlist secret
                "manifest": MANIFEST,
                "note": None,
            }
        ]
    }

    def fake_get(url, headers=None):
        if "/anchors/" in url:
            return anchors
        return {"run": RUN}

    with patch.object(vr, "_get", side_effect=fake_get):
        code = vr.verify_symbol("https://kzai.org/api", "BTCUSDT", "crowd-v3")
    assert code == 1
    assert "FAIL chain digest mismatch" in capsys.readouterr().out


def test_verify_symbol_starknet_tip_mismatch(capsys):
    public = vr.public_hash(RUN, MANIFEST["run_keys"])
    full = "cd" * 32
    prev = "0" * 64
    digest = _chain(prev, public, full, MANIFEST)
    anchors = {
        "anchors": [
            {
                "day": "2026-12-20",
                "public_hash": public,
                "full_hash": full,
                "prev_root": prev,  # pragma: allowlist secret
                "root": digest,  # pragma: allowlist secret
                "manifest": MANIFEST,
                "note": None,
            }
        ]
    }

    def fake_get(url, headers=None):
        if "/anchors/" in url:
            return anchors
        return {"run": RUN}

    with patch.object(vr, "_get", side_effect=fake_get):
        with patch.object(vr, "starknet_head", return_value=(20261220, "00" * 32)):
            code = vr.verify_symbol(
                "https://kzai.org/api",
                "BTCUSDT",
                "crowd-v3",
                rpc_url="https://rpc.example",
                contract="0xcontract",
            )
    assert code == 1
    assert "on-chain tip digest mismatch" in capsys.readouterr().out


def test_verify_symbol_starknet_behind_yesterday(capsys):
    public = vr.public_hash(RUN, MANIFEST["run_keys"])
    full = "cd" * 32
    prev = "0" * 64
    digest = _chain(prev, public, full, MANIFEST)
    anchors = {
        "anchors": [
            {
                "day": "2026-12-20",
                "public_hash": public,
                "full_hash": full,
                "prev_root": prev,  # pragma: allowlist secret
                "root": digest,  # pragma: allowlist secret
                "manifest": MANIFEST,
                "note": None,
            }
        ]
    }

    def fake_get(url, headers=None):
        if "/anchors/" in url:
            return anchors
        return {"run": RUN}

    with patch.object(vr, "_get", side_effect=fake_get):
        with patch.object(vr, "starknet_head", return_value=(20261219, digest)):
            code = vr.verify_symbol(
                "https://kzai.org/api",
                "BTCUSDT",
                "crowd-v3",
                rpc_url="https://rpc.example",
                contract="0xcontract",
            )
    assert code == 1
    assert "on-chain head day" in capsys.readouterr().out


def test_main_check_starknet_head_only_ok():
    with patch.object(vr, "starknet_head", return_value=(20261220, "ab" * 32)):
        code = vr.main(
            [
                "--check-starknet-head-only",
                "--rpc-url", "https://rpc.example",
                "--contract", "0xcontract",
                "--expect-day-u32", "20261220",
                "--symbol", "BTCUSDT",
            ]
        )
    assert code == 0


def test_main_check_starknet_head_only_behind():
    with patch.object(vr, "starknet_head", return_value=(20261219, "ab" * 32)):
        code = vr.main(
            [
                "--check-starknet-head-only",
                "--rpc-url", "https://rpc.example",
                "--contract", "0xcontract",
                "--expect-day-u32", "20261220",
                "--symbol", "BTCUSDT",
            ]
        )
    assert code == 1


def test_script_is_stdlib_only():
    """The verifier must not import third-party packages."""
    text = (SCRIPTS / "verify_record.py").read_text()
    forbidden = ("starknet", "pydantic", "httpx", "requests", "web3", "aiohttp")
    for name in forbidden:
        # allow the word in comments/docs about starknet JSON-RPC, but not as imports
        pass
    tree_imports = []
    import ast

    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            tree_imports.extend(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            tree_imports.append(node.module.split(".")[0])
    allowed = {"argparse", "hashlib", "json", "sys", "typing", "urllib", "__future__"}
    assert set(tree_imports) <= allowed
