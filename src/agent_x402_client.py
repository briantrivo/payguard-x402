"""Real end-to-end HTTP x402 AI Agent Client.

Demonstrates the complete machine-to-machine HTTP 402 flow:
1. Agent calls GET /api/merchant/<service_id> -> receives HTTP 402 + X-PAYMENT-REQUIRED header.
2. Agent submits challenge to PayGuard Policy Engine (`/api/agent/execute`).
3. If approved, Agent retries GET /api/merchant/<service_id> with `X-PAYMENT: <tx_sig>` -> receives HTTP 200 OK!
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlparse


def _open_request(req: urllib.request.Request, timeout: float = 10):
    host = (urlparse(req.full_url).hostname or "").lower()
    if host in ("127.0.0.1", "localhost", "::1"):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return opener.open(req, timeout=timeout)
    return urllib.request.urlopen(req, timeout=timeout)


def fetch_x402_resource(base_url: str, service_id: str) -> dict[str, Any]:
    merchant_url = f"{base_url.rstrip('/')}/api/merchant/{service_id}"
    req = urllib.request.Request(merchant_url, method="GET")
    try:
        with _open_request(req, timeout=10) as resp:
            return {"status": resp.status, "data": json.loads(resp.read().decode("utf-8"))}
    except urllib.error.HTTPError as e:
        if e.code != 402:
            raise
        challenge_hdr = e.headers.get("X-PAYMENT-REQUIRED")
        body_402 = json.loads(e.read().decode("utf-8"))
        challenge = json.loads(challenge_hdr) if challenge_hdr else body_402["x402"]

    # Step 2: Request approval & settlement from PayGuard Policy Engine
    pay_req = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/agent/execute",
        data=json.dumps({"service_id": service_id}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with _open_request(pay_req, timeout=10) as resp:
        settlement = json.loads(resp.read().decode("utf-8"))

    if not settlement.get("approved"):
        return {
            "status": 402,
            "approved": False,
            "challenge": challenge,
            "reason": settlement["entry"]["reason"],
        }

    # Step 3: Retry merchant endpoint with verified X-PAYMENT receipt
    tx_sig = settlement["entry"]["tx_signature"]
    retry_req = urllib.request.Request(
        merchant_url,
        headers={"X-PAYMENT": tx_sig},
        method="GET",
    )
    with _open_request(retry_req, timeout=10) as resp:
        return {
            "status": resp.status,
            "approved": True,
            "tx_signature": tx_sig,
            "devnet_slot": settlement["entry"].get("devnet_slot"),
            "payload": json.loads(resp.read().decode("utf-8")),
        }


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8402"
    svc = sys.argv[2] if len(sys.argv) > 2 else "solana-alpha"
    print(json.dumps(fetch_x402_resource(base, svc), indent=2))
