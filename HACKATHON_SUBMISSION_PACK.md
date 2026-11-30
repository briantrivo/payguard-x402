# PayGuard x402 — Multi-Hackathon Submission Pack

**Author / Team:** Brian Vo (`OhanaNeonSquad`)  
**GitHub Repository:** `https://github.com/briantrivo/payguard-x402`  
**Live Interactive Demo (GitHub Pages):** `https://briantrivo.github.io/payguard-x402/`  
**Demo Video (YouTube 1080p):** `https://youtu.be/ITiu1AUQoq8` (`demo/payguard_x402_demo_1080p.mp4`)  
**DoraHacks BUIDL:** `https://dorahacks.io/build/52384`

---

## 1. HSK Chain Horizon Hackathon (DoraHacks — 12,000 USDT, Due Dec 3, 2026)

- **Track:** Agent Payments & A2A (Agent-to-Agent) Settlement
- **Project Name:** PayGuard x402 — Non-Custodial Spending Firewall for Autonomous AI Agents on HashKey Chain
- **One-Line Tagline:** Stop prompt-injected & runaway AI agents from draining stablecoin wallets — HTTP 402 micropayment guardrails with live HashKey Chain Testnet (ID 133) anchoring.
- **Project Description (Copy-Paste Ready):**
  > **Problem:** Autonomous AI agents increasingly pay for market data, inference compute, and APIs machine-to-machine using HTTP `402 Payment Required` (`x402`) stablecoin flows. However, giving an autonomous agent direct signing access to a wallet is an unacceptable security risk — a single prompt injection (`evil-drainer.xyz`), hallucinated invoice, or runaway retry loop can empty an agent's USDT treasury in seconds.
  >
  > **Solution:** **PayGuard x402** is a non-custodial spending policy firewall and HTTP 402 A2A settlement gateway with native **HashKey Chain Testnet (Chain ID 133, `https://testnet.hsk.xyz`)** live RPC telemetry and EVM receipt anchoring (plus cross-rail Solana Devnet support). Before any agent settles an x402 challenge, PayGuard enforces 6 deterministic guardrails:
  > 1. **Per-Transaction Cap** (blocks over-cap invoices like `2.50 USDT` vs `0.50 USDT` limit)
  > 2. **Rolling 24h Daily Budget**
  > 3. **Merchant Domain Allowlist** (blocks prompt-injected drainers before signing)
  > 4. **Runaway Loop Guard** (`max tx/min` circuit breaker)
  > 5. **Replay Nonce & Forged `X-PAYMENT` Verifier** (rejects spoofed receipts with HTTP `402`)
  > 6. **1-Click Emergency Freeze Kill Switch**
  >
  > **Try it Live:** Open `https://briantrivo.github.io/payguard-x402/`, switch to **HashKey Chain Testnet (USDT • ID 133)**, see live block height fetched directly from `https://testnet.hsk.xyz`, and test approved payments, prompt-injection blocks, forged headers, and the emergency kill switch. All 10 automated unit & live HTTP E2E tests pass with zero external Python dependencies.

---

## 2. Solana Hackathon (Dec 2026 — Opens Dec 1, 2026)

- **Track:** Agentic Payments (`x402` + Solana)
- **Project Name:** PayGuard x402 — Non-Custodial Spending Policy & HTTP 402 USDC Gateway for Solana AI Agents
- **One-Line Tagline:** Safe autonomous USDC micropayments on Solana: per-tx caps, 24h budgets, domain allowlists, runaway loop guards, and a 1-click kill switch for HTTP 402 AI agents.
- **Highlights for Judges:**
  - Live **Solana Devnet RPC** (`https://api.devnet.solana.com`) telemetry (`getLatestBlockhash` slot & blockhash + `getSignatureStatuses` verification endpoint).
  - Genuine HTTP `402 Payment Required` merchant server emitting `X-PAYMENT-REQUIRED` headers and strictly rejecting forged `X-PAYMENT` headers.
  - Real end-to-end Python AI agent CLI (`src/agent_x402_client.py`) + 10/10 passing unit & HTTP E2E tests + live zero-setup browser sandbox.

---

## 3. Zyrelyx Global AI Hackathon (Devpost — $15,000, Dec 1–7, 2026)

- **Category:** AI Agents & Autonomous SaaS
- **Inspiration:** AI agents are moving from read-only chatbots to autonomous economic actors that buy API data and GPU compute on demand. Without a programmable spending firewall, enterprises cannot trust autonomous agents with budgets.
- **What It Does:** PayGuard x402 turns any HTTP API into an agent-payable `x402` endpoint while giving humans a real-time Control Dashboard to set caps, allowlists, rate limits, inspect cryptographic audit trails, and freeze runaway agents in 1 click.
- **How We Built It:** Zero-dependency Python 3.10+ HTTP 402 gateway & policy engine (`server.py`), dual-rail live JSON-RPC telemetry (`solana_devnet.py`), autonomous agent CLI (`src/agent_x402_client.py`), 10-test automated suite (`tests/test_payguard.py`), and a standalone interactive web dashboard (`docs/index.html`).
