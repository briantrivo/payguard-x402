# PayGuard x402 — Non-Custodial Spending Firewall & HTTP 402 Settlement Gateway for AI Agents

**Live Interactive Demo (GitHub Pages):** `https://briantrivo.github.io/payguard-x402/`  
**Demo Video (1080p Walkthrough):** `https://youtu.be/ITiu1AUQoq8`  
**DoraHacks BUIDL:** `https://dorahacks.io/build/52384`  
**Supported Live Testnet Rails:**
- **HashKey Chain Testnet** (`https://testnet.hsk.xyz` • Chain ID `133` • USDT • `x402-hsk-evm-v1`)
- **Solana Devnet** (`https://api.devnet.solana.com` • USDC • `x402-solana-v1`)

Built for **HSK Chain Horizon Hackathon · Seoul (`Agent Payments & A2A Settlement`)** and **Solana Agentic Payments (`x402`)**.

---

## The Problem
Autonomous AI agents can now pay APIs, GPU nodes, and data feeds machine-to-machine using **HTTP `402 Payment Required` (`x402`)** stablecoin micropayments.  
**The fatal blocker to real adoption:** no human or enterprise can safely hand an autonomous agent an unlimited hot wallet. A single prompt injection (`evil-drainer.xyz`), malformed tool call, or runaway retry loop can drain the treasury in seconds.

## The Solution: PayGuard x402
**PayGuard x402** sits as a deterministic, non-custodial spending firewall between the AI agent and stablecoin settlement rails:

1. **Per-Transaction Cap:** Rejects any single x402 invoice above the human-defined ceiling (e.g., `0.50 USDC/USDT`).
2. **Rolling 24h Daily Budget:** Enforces a strict 24-hour cumulative spending limit across all agent tasks.
3. **Merchant Domain Allowlist:** Blocks prompt-injected or untrusted endpoints (`evil-drainer.xyz`) before signing.
4. **Runaway Loop Guard:** Enforces a `max tx / minute` circuit breaker to stop broken autonomous loops.
5. **Replay Nonce & Strict `X-PAYMENT` Verifier:** Rejects duplicate challenge nonces and forged `X-PAYMENT` headers with HTTP `402`.
6. **1-Click Emergency Freeze Kill Switch:** Instantly halts all outbound agent payments from the Control Dashboard.
7. **Live Dual-Rail RPC Anchoring:** Fetches real-time **Solana Devnet slot/blockhash** or **HashKey Chain Testnet block height** and anchors every approved receipt in the cryptographic audit ledger.

---

## Quickstart (Zero Required Dependencies — Python 3.10+)

```bash
# 1. Run automated unit + live HTTP 402 E2E test suite (10 tests)
python -m unittest discover -s tests -v

# 2. Start PayGuard x402 Server & Control Dashboard
python server.py
# Open http://127.0.0.1:8402

# 3. Run the autonomous AI Agent HTTP 402 CLI client (in a second terminal)
python src/agent_x402_client.py
```

---

## Architecture & Live Endpoints

```
AI Agent  --(1) GET /api/merchant/solana-alpha-->  x402 Merchant API
AI Agent  <-(2) HTTP 402 + X-PAYMENT-REQUIRED----  x402 Merchant API
AI Agent  --(3) Policy Check & Settlement------->  PayGuard x402 Firewall
                                                   ├── Allowlist / Per-Tx Cap / 24h Budget
                                                   ├── Loop Guard / Nonce / Emergency Freeze
                                                   └── Live RPC Anchor (Solana Devnet / HSK Testnet)
AI Agent  --(4) Retry + verified X-PAYMENT------>  x402 Merchant API  --> HTTP 200 OK Data
```

- `GET /` — Interactive PayGuard x402 Control Dashboard + Dual-Rail Telemetry + Simulator + Audit Ledger
- `GET /api/devnet/health` — Live Solana Devnet / HashKey Chain Testnet RPC telemetry (`slot`, `blockhash`, `latency_ms`)
- `GET /api/devnet/verify?sig=<tx>` — Queries Solana Devnet `getSignatureStatuses`
- `GET /api/merchant/<service_id>` — Genuine HTTP `402 Payment Required` merchant endpoint with strict `X-PAYMENT` receipt verification
- `POST /api/agent/execute` — Executes full `402 → PayGuard Policy → Live RPC Anchor → 200 OK` flow
- `POST /api/policy`, `POST /api/freeze`, `POST /api/reset` — Live guardrail configuration & emergency kill switch

## Repository Layout
- `server.py` — Zero-dependency HTTP 402 merchant gateway, PayGuard policy engine & REST API
- `solana_devnet.py` — Live Dual-Rail JSON-RPC telemetry client (Solana Devnet + HashKey Chain Testnet ID 133)
- `src/agent_x402_client.py` — Real end-to-end HTTP `402 → PayGuard → 200` AI agent client
- `web/index.html` — Local server Control Dashboard UI
- `docs/index.html` — Standalone GitHub Pages live interactive sandbox (direct browser RPC calls to Solana Devnet & HashKey Chain Testnet)
- `tests/test_payguard.py` — 10 automated unit & live HTTP E2E tests
- `demo/payguard_x402_demo_1080p.mp4` — 2-minute narrated product walkthrough video

## License
MIT © 2026 Brian Vo (`OhanaNeonSquad`)
