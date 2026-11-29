"""Automated unit + real HTTP end-to-end tests for PayGuard x402."""

from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from agent_x402_client import fetch_x402_resource  # noqa: E402
from server import PayGuardState, create_server  # noqa: E402


class TestPayGuardX402(unittest.TestCase):
    def setUp(self) -> None:
        self.state = PayGuardState(enable_live_devnet=False)

    def test_valid_payment_settles(self) -> None:
        ch = self.state.issue_challenge("solana-alpha")
        res = self.state.evaluate_and_settle(ch)
        self.assertTrue(res["approved"])
        self.assertEqual(res["entry"]["status"], "SETTLED")
        self.assertIsNotNone(res["merchant_response"])
        self.assertAlmostEqual(self.state.spent_last_24h(), 0.25)

    def test_blocks_unlisted_merchant(self) -> None:
        ch = self.state.issue_challenge("evil-drainer")
        res = self.state.evaluate_and_settle(ch)
        self.assertFalse(res["approved"])
        self.assertIn("ALLOWLIST_DENIED", res["entry"]["reason"])
        self.assertIsNone(res["merchant_response"])

    def test_blocks_over_per_tx_cap(self) -> None:
        ch = self.state.issue_challenge("overpriced-data")
        res = self.state.evaluate_and_settle(ch)
        self.assertFalse(res["approved"])
        self.assertIn("PER_TX_CAP_EXCEEDED", res["entry"]["reason"])

    def test_blocks_replay_nonce(self) -> None:
        ch = self.state.issue_challenge("solana-alpha")
        first = self.state.evaluate_and_settle(ch)
        second = self.state.evaluate_and_settle(ch)
        self.assertTrue(first["approved"])
        self.assertFalse(second["approved"])
        self.assertIn("REPLAY_BLOCKED", second["entry"]["reason"])

    def test_emergency_freeze_kill_switch(self) -> None:
        self.state.policy.frozen = True
        ch = self.state.issue_challenge("solana-alpha")
        res = self.state.evaluate_and_settle(ch)
        self.assertFalse(res["approved"])
        self.assertIn("EMERGENCY_FREEZE", res["entry"]["reason"])

    def test_runaway_loop_guard(self) -> None:
        self.state.policy.max_tx_per_minute = 2
        for _ in range(2):
            res = self.state.evaluate_and_settle(self.state.issue_challenge("solana-alpha"))
            self.assertTrue(res["approved"])
        third = self.state.evaluate_and_settle(self.state.issue_challenge("solana-alpha"))
        self.assertFalse(third["approved"])
        self.assertIn("LOOP_GUARD_TRIGGERED", third["entry"]["reason"])


class TestPayGuardLiveHTTP(unittest.TestCase):
    def setUp(self) -> None:
        self.state = PayGuardState(enable_live_devnet=False)
        self.server = create_server("127.0.0.1", 0, state=self.state)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_forged_payment_header_rejected_with_402(self) -> None:
        req = urllib.request.Request(
            f"{self.base_url}/api/merchant/solana-alpha",
            headers={"X-PAYMENT": "FORGED_SIGNATURE_XYZ"},
            method="GET",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(ctx.exception.code, 402)
        body = json.loads(ctx.exception.read().decode("utf-8"))
        self.assertIn("Invalid or forged", body["error"])

    def test_end_to_end_agent_x402_flow_pass_and_block(self) -> None:
        ok_res = fetch_x402_resource(self.base_url, "solana-alpha")
        self.assertEqual(ok_res["status"], 200)
        self.assertTrue(ok_res["approved"])
        self.assertIn("data", ok_res["payload"])

        bad_res = fetch_x402_resource(self.base_url, "evil-drainer")
        self.assertEqual(bad_res["status"], 402)
        self.assertFalse(bad_res["approved"])
        self.assertIn("ALLOWLIST_DENIED", bad_res["reason"])

    def test_dual_rail_switch_to_hashkey_testnet(self) -> None:
        req = urllib.request.Request(
            f"{self.base_url}/api/policy",
            data=json.dumps({"network": "hashkey-testnet"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            snap = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(snap["policy"]["network"], "hashkey-testnet")
        self.assertEqual(snap["policy"]["asset"], "USDT")

        exec_req = urllib.request.Request(
            f"{self.base_url}/api/agent/execute",
            data=json.dumps({"service_id": "solana-alpha"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(exec_req, timeout=5) as resp:
            res = json.loads(resp.read().decode("utf-8"))
        self.assertTrue(res["approved"])
        self.assertEqual(res["challenge"]["protocol"], "x402-hsk-evm-v1")
        self.assertTrue(res["entry"]["tx_signature"].startswith("0x"))
        self.assertIn("testnet-explorer.hsk.xyz", res["entry"]["solscan_url"])

    def test_daily_budget_cap_blocks_overrun(self) -> None:
        self.state.policy.max_per_tx_usdc = 1.00
        self.state.policy.daily_limit_usdc = 0.60
        first = self.state.evaluate_and_settle(self.state.issue_challenge("gpu-infer"))  # 0.40
        second = self.state.evaluate_and_settle(self.state.issue_challenge("solana-alpha"))  # +0.25 > 0.60
        self.assertTrue(first["approved"])
        self.assertFalse(second["approved"])
        self.assertIn("DAILY_BUDGET_EXCEEDED", second["entry"]["reason"])


if __name__ == "__main__":
    unittest.main()
