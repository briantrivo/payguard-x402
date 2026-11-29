"""Live Dual-Rail RPC telemetry client for PayGuard x402.

Supports:
- Solana Devnet JSON-RPC (https://api.devnet.solana.com)
- HashKey Chain Testnet EVM JSON-RPC (https://testnet.hsk.xyz, Chain ID 133)

Zero required third-party packages (uses certifi CA bundle if present, else stdlib ssl).
"""

from __future__ import annotations

import json
import ssl
import time
import urllib.request
from typing import Any

SOLANA_DEVNET_RPC = "https://api.devnet.solana.com"
HSK_TESTNET_RPC = "https://testnet.hsk.xyz"
HSK_TESTNET_CHAIN_ID = 133


def _build_ssl_context() -> ssl.SSLContext:
    """Create a verified TLS context, preferring certifi's CA bundle when available."""
    try:
        import certifi  # type: ignore

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _rpc_post(url: str, method: str, params: list[Any] | None = None, timeout: float = 8.0) -> dict[str, Any]:
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params or [],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "PayGuard-x402/1.1",
        },
        method="POST",
    )
    ctx = _build_ssl_context()
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    return {"data": data, "latency_ms": latency_ms}


def get_devnet_telemetry(timeout: float = 5.0) -> dict[str, Any]:
    """Fetch live Solana Devnet slot and latest blockhash."""
    try:
        res = _rpc_post(
            SOLANA_DEVNET_RPC,
            "getLatestBlockhash",
            [{"commitment": "confirmed"}],
            timeout=timeout,
        )
        val = res["data"].get("result", {})
        ctx = val.get("context", {})
        block = val.get("value", {})
        return {
            "connected": True,
            "network": "solana-devnet",
            "rpc": SOLANA_DEVNET_RPC,
            "slot": ctx.get("slot"),
            "blockhash": block.get("blockhash"),
            "last_valid_block_height": block.get("lastValidBlockHeight"),
            "latency_ms": res["latency_ms"],
        }
    except Exception as exc:
        return {
            "connected": False,
            "network": "solana-devnet",
            "rpc": SOLANA_DEVNET_RPC,
            "slot": None,
            "blockhash": None,
            "latency_ms": None,
            "error": str(exc),
        }


def get_hsk_testnet_telemetry(timeout: float = 5.0) -> dict[str, Any]:
    """Fetch live HashKey Chain Testnet (Chain ID 133) block number."""
    try:
        res = _rpc_post(HSK_TESTNET_RPC, "eth_blockNumber", [], timeout=timeout)
        raw_hex = res["data"].get("result")
        block_num = int(raw_hex, 16) if isinstance(raw_hex, str) else None
        return {
            "connected": block_num is not None,
            "network": "hashkey-testnet",
            "chain_id": HSK_TESTNET_CHAIN_ID,
            "rpc": HSK_TESTNET_RPC,
            "slot": block_num,
            "blockhash": raw_hex,
            "latency_ms": res["latency_ms"],
        }
    except Exception as exc:
        return {
            "connected": False,
            "network": "hashkey-testnet",
            "chain_id": HSK_TESTNET_CHAIN_ID,
            "rpc": HSK_TESTNET_RPC,
            "slot": None,
            "blockhash": None,
            "latency_ms": None,
            "error": str(exc),
        }


def verify_signature_devnet(signature: str, timeout: float = 6.0) -> dict[str, Any]:
    """Query Solana Devnet for transaction confirmation status."""
    try:
        res = _rpc_post(
            SOLANA_DEVNET_RPC,
            "getSignatureStatuses",
            [[signature], {"searchTransactionHistory": True}],
            timeout=timeout,
        )
        statuses = res["data"].get("result", {}).get("value", [None])
        return {
            "ok": True,
            "signature": signature,
            "status": statuses[0] if statuses else None,
            "latency_ms": res["latency_ms"],
        }
    except Exception as exc:
        return {"ok": False, "signature": signature, "error": str(exc)}
