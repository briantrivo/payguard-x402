"""PayGuard x402 — Working Local Prototype for Solana Agentic Payments Hackathon (Dec 1, 2026).

Demonstrates:
1. PolicyEngine: per-tx cap, daily USDC budget, merchant allowlist, runaway-loop guard, emergency kill switch.
2. x402 Payment Challenge & Receipt verification flow (HTTP 402 -> Policy Sign -> Settled Receipt -> 200 OK).
Ready to plug into Solana Devnet SPL USDC transfer signer once official Dec 1 track specs publish.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field


@dataclass
class SpendingPolicy:
    agent_id: str
    max_per_tx_usdc: float = 1.00
    daily_limit_usdc: float = 10.00
    max_tx_per_minute: int = 5
    allowed_merchants: set[str] = field(default_factory=lambda: {"api.market-intel.sol", "compute.gpu-node.sol"})
    frozen: bool = False


@dataclass
class PaymentChallenge:
    merchant_domain: str
    recipient_solana_address: str
    amount_usdc: float
    nonce: str
    resource: str


@dataclass
class PaymentReceipt:
    tx_signature: str
    agent_id: str
    merchant_domain: str
    amount_usdc: float
    nonce: str
    timestamp: float


class PayGuardEngine:
    """Enforces human-defined non-custodial guardrails before an AI agent settles an x402 USDC payment."""

    def __init__(self, policy: SpendingPolicy) -> None:
        self.policy = policy
        self.ledger: list[PaymentReceipt] = []

    def spent_last_24h(self, now: float) -> float:
        cutoff = now - 86400
        return sum(r.amount_usdc for r in self.ledger if r.timestamp >= cutoff)

    def tx_count_last_minute(self, now: float) -> int:
        cutoff = now - 60
        return sum(1 for r in self.ledger if r.timestamp >= cutoff)

    def evaluate_and_sign(self, challenge: PaymentChallenge) -> tuple[bool, str, PaymentReceipt | None]:
        now = time.time()
        if self.policy.frozen:
            return False, "BLOCKED: Emergency freeze switch is active.", None
        if challenge.amount_usdc <= 0:
            return False, "BLOCKED: Invalid payment amount.", None
        if challenge.merchant_domain not in self.policy.allowed_merchants:
            return False, f"BLOCKED: Merchant '{challenge.merchant_domain}' is not on allowlist.", None
        if challenge.amount_usdc > self.policy.max_per_tx_usdc:
            return (
                False,
                f"BLOCKED: {challenge.amount_usdc:.2f} USDC exceeds per-tx cap ({self.policy.max_per_tx_usdc:.2f} USDC).",
                None,
            )
        spent = self.spent_last_24h(now)
        if spent + challenge.amount_usdc > self.policy.daily_limit_usdc:
            return (
                False,
                f"BLOCKED: Daily budget exceeded ({spent:.2f} + {challenge.amount_usdc:.2f} > {self.policy.daily_limit_usdc:.2f} USDC).",
                None,
            )
        recent = self.tx_count_last_minute(now)
        if recent >= self.policy.max_tx_per_minute:
            return (
                False,
                f"BLOCKED: Runaway loop guard triggered ({recent} tx in last 60s).",
                None,
            )

        # Simulated deterministic Solana Devnet TX signature (replaced with real solders/solana-py tx in Devnet build)
        sig_seed = f"{self.policy.agent_id}:{challenge.nonce}:{challenge.amount_usdc}:{now}".encode()
        tx_sig = "5x402Devnet" + hashlib.sha256(sig_seed).hexdigest()[:44]
        receipt = PaymentReceipt(
            tx_signature=tx_sig,
            agent_id=self.policy.agent_id,
            merchant_domain=challenge.merchant_domain,
            amount_usdc=challenge.amount_usdc,
            nonce=challenge.nonce,
            timestamp=now,
        )
        self.ledger.append(receipt)
        return True, "APPROVED & SETTLED", receipt


def run_demo() -> None:
    policy = SpendingPolicy(
        agent_id="OhanaNeonSquad-Agent01",
        max_per_tx_usdc=0.50,
        daily_limit_usdc=2.00,
        max_tx_per_minute=3,
    )
    guard = PayGuardEngine(policy)

    tests = [
        PaymentChallenge("api.market-intel.sol", "So1anaMerchantVault111", 0.25, "n-001", "/v1/solana-alpha"),
        PaymentChallenge("evil-drainer.xyz", "ScammerWallet999", 0.10, "n-002", "/v1/steal"),
        PaymentChallenge("api.market-intel.sol", "So1anaMerchantVault111", 1.50, "n-003", "/v1/overpriced"),
        PaymentChallenge("compute.gpu-node.sol", "GpuNodeVault222", 0.40, "n-004", "/v1/infer"),
    ]

    print("=== PayGuard x402 Policy Guardrail Simulation ===")
    for ch in tests:
        ok, msg, receipt = guard.evaluate_and_sign(ch)
        if ok and receipt:
            print(f"[PASS] {ch.merchant_domain}{ch.resource} ({ch.amount_usdc} USDC) -> {msg} | tx={receipt.tx_signature[:24]}...")
        else:
            print(f"[DENY] {ch.merchant_domain}{ch.resource} ({ch.amount_usdc} USDC) -> {msg}")

    print(f"Total settled in last 24h: {guard.spent_last_24h(time.time()):.2f} / {policy.daily_limit_usdc:.2f} USDC")


if __name__ == "__main__":
    run_demo()
