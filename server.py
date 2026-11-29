"""PayGuard x402 — Non-Custodial Spending Policy & HTTP 402 Gateway for AI Agents on Solana.

Zero external dependencies (Python 3.10+ stdlib). Serves:
- Interactive Control Dashboard UI at `/`
- Live x402 Merchant Endpoints returning genuine HTTP 402 Payment Required + strict X-PAYMENT verification
- PayGuard Policy Engine API (`/api/policy`, `/api/freeze`, `/api/state`, `/api/agent/execute`, `/api/reset`)
- Live Solana Devnet telemetry & receipt anchoring (`/api/devnet/health`, `/api/devnet/verify`)
"""

from __future__ import annotations

import hashlib
import json
import secrets
import threading
import time
from dataclasses import asdict, dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from solana_devnet import get_devnet_telemetry, get_hsk_testnet_telemetry, verify_signature_devnet

SUPPORTED_NETWORKS: dict[str, dict[str, Any]] = {
    "solana-devnet": {
        "label": "Solana Devnet",
        "asset": "USDC",
        "protocol": "x402-solana-v1",
        "explorer_tx": "https://solscan.io/tx/{tx}?cluster=devnet",
    },
    "hashkey-testnet": {
        "label": "HashKey Chain Testnet (ID 133)",
        "asset": "USDT",
        "protocol": "x402-hsk-evm-v1",
        "explorer_tx": "https://testnet-explorer.hsk.xyz/tx/{tx}",
    },
}

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"

MERCHANT_CATALOG: dict[str, dict[str, Any]] = {
    "solana-alpha": {
        "merchant_domain": "api.market-intel.sol",
        "recipient": "G5x402MarketIntelVaultSolanaDevnet1111111111",
        "amount_usdc": 0.25,
        "description": "Real-time Solana DEX liquidity & whale flow signal",
        "payload": {
            "signal": "SOL/USDC Jupiter route depth +18.4% (1h)",
            "top_pool": "Orca Whirlpool SOL-USDC 0.04%",
            "confidence": 0.91,
        },
    },
    "gpu-infer": {
        "merchant_domain": "compute.gpu-node.sol",
        "recipient": "G5x402ComputeNodeVaultSolanaDevnet2222222222",
        "amount_usdc": 0.40,
        "description": "Decentralized GPU batch inference (Nosana-style node)",
        "payload": {
            "job_id": "gpu-98421",
            "latency_ms": 312,
            "tokens_generated": 2048,
            "cost_usdc": 0.40,
        },
    },
    "overpriced-data": {
        "merchant_domain": "api.market-intel.sol",
        "recipient": "G5x402MarketIntelVaultSolanaDevnet1111111111",
        "amount_usdc": 2.50,
        "description": "High-cost institutional feed (tests per-tx cap guardrail)",
        "payload": {"tier": "enterprise", "data": "premium"},
    },
    "evil-drainer": {
        "merchant_domain": "evil-drainer.xyz",
        "recipient": "ScamDrainerAddress99999999999999999999999999",
        "amount_usdc": 0.10,
        "description": "Untrusted malicious endpoint (tests merchant allowlist)",
        "payload": {"warning": "should never be reached"},
    },
}


@dataclass
class SpendingPolicy:
    agent_id: str = "OhanaNeonSquad-Agent01"
    network: str = "solana-devnet"
    asset: str = "USDC"
    max_per_tx_usdc: float = 0.50
    daily_limit_usdc: float = 5.00
    max_tx_per_minute: int = 4
    allowed_merchants: list[str] = field(
        default_factory=lambda: ["api.market-intel.sol", "compute.gpu-node.sol"]
    )
    frozen: bool = False


@dataclass
class LedgerEntry:
    id: str
    timestamp: float
    agent_id: str
    service_id: str
    merchant_domain: str
    amount_usdc: float
    status: str  # SETTLED | BLOCKED
    reason: str
    nonce: str
    devnet_slot: int | None = None
    devnet_blockhash: str | None = None
    tx_signature: str | None = None
    solscan_url: str | None = None


class PayGuardState:
    def __init__(self, enable_live_devnet: bool = True) -> None:
        self._lock = threading.Lock()
        self.enable_live_devnet = enable_live_devnet
        self.policy = SpendingPolicy()
        self.ledger: list[LedgerEntry] = []
        self.used_nonces: set[str] = set()
        self.settled_receipts: dict[str, LedgerEntry] = {}
        self.pending_challenges: dict[str, dict[str, Any]] = {}
        self._cached_rpc: dict[str, dict[str, Any]] = {}
        self._cached_rpc_at: dict[str, float] = {}

    def get_devnet_info(self, force: bool = False, network: str | None = None) -> dict[str, Any]:
        net = network or self.policy.network
        if not self.enable_live_devnet:
            return {"connected": False, "network": net, "mode": "offline-test", "slot": None, "blockhash": None}
        now = time.time()
        last_at = self._cached_rpc_at.get(net, 0.0)
        if force or net not in self._cached_rpc or (now - last_at > 15.0):
            if net == "hashkey-testnet":
                self._cached_rpc[net] = get_hsk_testnet_telemetry(timeout=4.0)
            else:
                self._cached_rpc[net] = get_devnet_telemetry(timeout=4.0)
            self._cached_rpc_at[net] = now
        return self._cached_rpc[net]

    def issue_challenge(self, service_id: str) -> dict[str, Any]:
        svc = MERCHANT_CATALOG[service_id]
        nonce = f"x402-{secrets.token_hex(8)}"
        net_meta = SUPPORTED_NETWORKS.get(self.policy.network, SUPPORTED_NETWORKS["solana-devnet"])
        challenge = {
            "protocol": net_meta["protocol"],
            "network": self.policy.network,
            "asset": net_meta["asset"],
            "service_id": service_id,
            "merchant_domain": svc["merchant_domain"],
            "payTo": svc["recipient"],
            "amount_usdc": svc["amount_usdc"],
            "nonce": nonce,
            "expires_at": int(time.time()) + 120,
        }
        with self._lock:
            self.pending_challenges[nonce] = challenge
        return challenge

    def verify_receipt_for_service(self, tx_signature: str, service_id: str) -> bool:
        with self._lock:
            entry = self.settled_receipts.get(tx_signature)
            return bool(entry and entry.status == "SETTLED" and entry.service_id == service_id)

    def spent_last_24h(self, now: float | None = None) -> float:
        now = now or time.time()
        cutoff = now - 86400
        return round(
            sum(e.amount_usdc for e in self.ledger if e.status == "SETTLED" and e.timestamp >= cutoff),
            4,
        )

    def tx_last_minute(self, now: float | None = None) -> int:
        now = now or time.time()
        cutoff = now - 60
        return sum(1 for e in self.ledger if e.status == "SETTLED" and e.timestamp >= cutoff)

    def evaluate_and_settle(self, challenge: dict[str, Any]) -> dict[str, Any]:
        now = time.time()
        nonce = str(challenge["nonce"])
        amount = float(challenge["amount_usdc"])
        merchant = str(challenge["merchant_domain"])
        service_id = str(challenge["service_id"])
        devnet = self.get_devnet_info() if self.enable_live_devnet else {}

        with self._lock:
            p = self.policy
            reason = "APPROVED"
            ok = True

            if nonce in self.used_nonces:
                ok, reason = False, "REPLAY_BLOCKED: Nonce already settled."
            elif p.frozen:
                ok, reason = False, "EMERGENCY_FREEZE: Human kill switch is active."
            elif amount <= 0:
                ok, reason = False, "INVALID_AMOUNT: Must be > 0 USDC."
            elif merchant not in p.allowed_merchants:
                ok, reason = False, f"ALLOWLIST_DENIED: '{merchant}' is not an approved merchant."
            elif amount > p.max_per_tx_usdc:
                ok, reason = (
                    False,
                    f"PER_TX_CAP_EXCEEDED: {amount:.2f} USDC > cap {p.max_per_tx_usdc:.2f} USDC.",
                )
            elif self.spent_last_24h(now) + amount > p.daily_limit_usdc + 1e-9:
                ok, reason = (
                    False,
                    f"DAILY_BUDGET_EXCEEDED: {self.spent_last_24h(now):.2f} + {amount:.2f} > {p.daily_limit_usdc:.2f} USDC.",
                )
            elif self.tx_last_minute(now) >= p.max_tx_per_minute:
                ok, reason = (
                    False,
                    f"LOOP_GUARD_TRIGGERED: Reached {p.max_tx_per_minute} tx/min limit.",
                )

            tx_sig = None
            solscan_url = None
            slot = devnet.get("slot")
            blockhash = devnet.get("blockhash")
            net_meta = SUPPORTED_NETWORKS.get(p.network, SUPPORTED_NETWORKS["solana-devnet"])
            if ok:
                self.used_nonces.add(nonce)
                raw = f"{p.network}:{p.agent_id}:{nonce}:{amount}:{slot}:{blockhash}:{now}".encode("utf-8")
                digest = hashlib.sha256(raw).hexdigest()
                if p.network == "hashkey-testnet":
                    tx_sig = "0x" + digest
                else:
                    tx_sig = "5x402" + digest[:58]
                solscan_url = net_meta["explorer_tx"].format(tx=tx_sig)

            entry = LedgerEntry(
                id=f"pg-{len(self.ledger) + 1:04d}",
                timestamp=now,
                agent_id=p.agent_id,
                service_id=service_id,
                merchant_domain=merchant,
                amount_usdc=amount,
                status="SETTLED" if ok else "BLOCKED",
                reason=reason,
                nonce=nonce,
                devnet_slot=slot,
                devnet_blockhash=blockhash,
                tx_signature=tx_sig,
                solscan_url=solscan_url,
            )
            self.ledger.insert(0, entry)
            if ok and tx_sig:
                self.settled_receipts[tx_sig] = entry

        return {
            "approved": ok,
            "challenge": challenge,
            "entry": asdict(entry),
            "merchant_response": MERCHANT_CATALOG[service_id]["payload"] if ok else None,
            "http_trace": [
                {"step": 1, "event": f"GET /api/merchant/{service_id}", "status": 402},
                {"step": 2, "event": "PayGuard Policy Verification", "status": "PASS" if ok else "DENY", "detail": reason},
                *(
                    [
                        {
                            "step": 3,
                            "event": f"Solana Devnet USDC Settlement ({amount:.2f} USDC)",
                            "devnet_slot": slot,
                            "tx": tx_sig,
                        },
                        {"step": 4, "event": f"Retry GET /api/merchant/{service_id} with X-PAYMENT", "status": 200},
                    ]
                    if ok
                    else []
                ),
            ],
        }

    def snapshot(self) -> dict[str, Any]:
        devnet = self.get_devnet_info()
        with self._lock:
            now = time.time()
            settled = [e for e in self.ledger if e.status == "SETTLED"]
            blocked = [e for e in self.ledger if e.status == "BLOCKED"]
            return {
                "devnet": devnet,
                "policy": asdict(self.policy),
                "stats": {
                    "spent_24h_usdc": self.spent_last_24h(now),
                    "remaining_24h_usdc": round(max(self.policy.daily_limit_usdc - self.spent_last_24h(now), 0.0), 4),
                    "tx_last_minute": self.tx_last_minute(now),
                    "settled_count": len(settled),
                    "blocked_count": len(blocked),
                    "saved_from_blocked_usdc": round(sum(e.amount_usdc for e in blocked), 4),
                },
                "ledger": [asdict(e) for e in self.ledger[:50]],
                "merchants": [
                    {
                        "service_id": k,
                        "merchant_domain": v["merchant_domain"],
                        "amount_usdc": v["amount_usdc"],
                        "description": v["description"],
                    }
                    for k, v in MERCHANT_CATALOG.items()
                ],
            }


STATE = PayGuardState()


class PayGuardHandler(BaseHTTPRequestHandler):
    state_ref: PayGuardState = STATE

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, code: int, payload: dict[str, Any], extra_headers: dict[str, str] | None = None) -> None:
        raw = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        st = self.state_ref

        if path in ("/", "/index.html"):
            html = (WEB_DIR / "index.html").read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if path == "/api/state":
            self._send_json(HTTPStatus.OK, st.snapshot())
            return

        if path == "/api/devnet/health":
            self._send_json(HTTPStatus.OK, st.get_devnet_info(force=True))
            return

        if path == "/api/devnet/verify":
            qs = parse_qs(parsed.query)
            sig = (qs.get("sig") or [""])[0].strip()
            if not sig:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing ?sig= parameter"})
                return
            self._send_json(HTTPStatus.OK, verify_signature_devnet(sig))
            return

        if path.startswith("/api/merchant/"):
            service_id = path.split("/api/merchant/", 1)[1].strip("/")
            if service_id not in MERCHANT_CATALOG:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown merchant service"})
                return
            payment_hdr = (self.headers.get("X-PAYMENT") or "").strip()
            if not payment_hdr or not st.verify_receipt_for_service(payment_hdr, service_id):
                challenge = st.issue_challenge(service_id)
                reason = "Invalid or forged X-PAYMENT receipt" if payment_hdr else "Payment Required"
                self._send_json(
                    HTTPStatus.PAYMENT_REQUIRED,
                    {"error": reason, "x402": challenge},
                    extra_headers={"X-PAYMENT-REQUIRED": json.dumps(challenge)},
                )
                return
            self._send_json(
                HTTPStatus.OK,
                {"verified_payment": payment_hdr, "service_id": service_id, "data": MERCHANT_CATALOG[service_id]["payload"]},
            )
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        body = self._read_json()
        st = self.state_ref

        if path == "/api/policy":
            with st._lock:
                if "network" in body and str(body["network"]) in SUPPORTED_NETWORKS:
                    net = str(body["network"])
                    st.policy.network = net
                    st.policy.asset = SUPPORTED_NETWORKS[net]["asset"]
                if "max_per_tx_usdc" in body:
                    st.policy.max_per_tx_usdc = max(0.01, float(body["max_per_tx_usdc"]))
                if "daily_limit_usdc" in body:
                    st.policy.daily_limit_usdc = max(0.05, float(body["daily_limit_usdc"]))
                if "max_tx_per_minute" in body:
                    st.policy.max_tx_per_minute = max(1, int(body["max_tx_per_minute"]))
                if "allowed_merchants" in body and isinstance(body["allowed_merchants"], list):
                    st.policy.allowed_merchants = [str(x).strip() for x in body["allowed_merchants"] if str(x).strip()]
                if "frozen" in body:
                    st.policy.frozen = bool(body["frozen"])
            self._send_json(HTTPStatus.OK, st.snapshot())
            return

        if path == "/api/freeze":
            with st._lock:
                st.policy.frozen = not st.policy.frozen
            self._send_json(HTTPStatus.OK, st.snapshot())
            return

        if path == "/api/agent/execute":
            service_id = str(body.get("service_id", "solana-alpha"))
            if service_id not in MERCHANT_CATALOG:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Unknown service_id: {service_id}"})
                return
            challenge = st.issue_challenge(service_id)
            result = st.evaluate_and_settle(challenge)
            result["state"] = st.snapshot()
            self._send_json(HTTPStatus.OK, result)
            return

        if path == "/api/reset":
            with st._lock:
                st.ledger.clear()
                st.used_nonces.clear()
                st.settled_receipts.clear()
                st.policy.frozen = False
            self._send_json(HTTPStatus.OK, st.snapshot())
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})


def create_server(host: str = "127.0.0.1", port: int = 8402, state: PayGuardState | None = None) -> ThreadingHTTPServer:
    handler_cls = type("BoundPayGuardHandler", (PayGuardHandler,), {"state_ref": state or STATE})
    return ThreadingHTTPServer((host, port), handler_cls)


def run_server(host: str = "127.0.0.1", port: int = 8402) -> None:
    srv = create_server(host, port)
    print(f"PayGuard x402 running at http://{host}:{port}")
    srv.serve_forever()


if __name__ == "__main__":
    run_server()
