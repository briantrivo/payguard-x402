# Solana Hackathon (Opening Dec 1, 2026) — Track: Agentic Payments (`x402` USDC)

## Winning Concept: **PayGuard x402** — Non-Custodial Spending Policy & Micropayment Gateway for AI Agents on Solana

### Why This Concept Can Win $10,000–$50,000 (0 Capital Required!)
1. **Solves the #1 real bottleneck in Agentic Payments:** AI agents (like Gemini 4 Neon / Claude / OpenClaw) can already call APIs and pay via HTTP `402 Payment Required` (`x402` in USDC on Solana), **but NO human dares hand an AI agent an unlimited hot wallet**.
2. **Exact Track Fit (`hackathons.solana.com` — Agentic Payments):**
   - Single-authorization spending limits (per-tx cap, hourly/daily budget, merchant allowlist).
   - Native HTTP `402 Payment Required` (`x402`) merchant middleware + autonomous agent client.
   - Verifiable onchain Solana USDC settlement (Devnet live demo + Solscan TX proofs) + cryptographic audit receipts!
3. **100% Merit-Based Judging:** Zero follower requirement, zero referral requirement, zero capital required (Solana Devnet is 100% free via faucet!).

---

## Architecture (Clean, Ship-Ready in 48–72 Hours)

```text
[AI Agent (Gemini 4 Neon)]
        │  1. GET /api/premium-intel
        ▼
[x402 Merchant API Server] ──► Returns HTTP 402 + Payment Challenge (amount: 0.05 USDC, recipient, nonce)
        │
        ▼  2. Request Payment Approval
[PayGuard Policy Engine + Solana Vault (Devnet)]
  ├── Check Per-Tx Cap (e.g. <= 1.00 USDC)
  ├── Check Daily Budget Remaining (e.g. <= 10.00 USDC/day)
  ├── Check Merchant Allowlist / Risk Score
  ├── Check Rate Limit / Loop Guard (stops runaway agent loops!)
  └── Sign & Settle SPL USDC Transfer on Solana Devnet -> TX Signature
        │
        ▼  3. Retry GET /api/premium-intel with X-PAYMENT: <solana_tx_sig>
[x402 Merchant Verifier] ──► Verifies TX on Solana RPC ──► Returns 200 OK + Paid Data + Receipt
        │
        ▼
[Live Web Dashboard (Next.js / Vercel)]
  - Human owner sets agent spending policies in 1 click
  - Real-time ledger of every AI micropayment + Solscan link
  - Instant "Emergency Freeze Agent" kill switch
```

## Build Roadmap (Dec 1 – Dec 7, 2026)
- **Day 1 (Today/Nov 29):** Prototype Policy Engine + x402 Merchant + Agent Client working locally (DONE below in `src/`).
- **Day 2 (Dec 1 — Track Official Launch):** Verify exact official track requirements on `hackathons.solana.com`, wire Solana Devnet SPL USDC + Anchor/PDA Policy Vault program.
- **Day 3–4:** Build sleek Next.js Control Dashboard + deploy live demo on Vercel.
- **Day 5:** Record 2-minute live walkthrough video + publish clean open-source GitHub repo + submit to Hackathon!
