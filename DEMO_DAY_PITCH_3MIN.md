# PayGuard x402 — HSK Chain Horizon 3-Minute Demo Day Pitch Script

- **DoraHacks BUIDL:** `https://dorahacks.io/build/52384`
- **Track:** `Agent Payments & A2A Settlement (HSP: HashKey Settlement Platform)` (`6,000 USDT`: `3,000 / 2,000 / 1,000 USDT`)
- **Live Demo:** `https://briantrivo.github.io/payguard-x402/` | **Video:** `https://youtu.be/ITiu1AUQoq8`

---

## Slide / Talk Track (3:00 Total)

### 0:00 – 0:40 | Hook & Problem
> "Hi judges! AI agents are starting to purchase APIs, compute, and datasets autonomously using HTTP `402 Payment Required` (`x402`). But giving an autonomous agent an open wallet creates two critical risks: **unbounded spend on prompt-injected or compromised endpoints**, and **no cryptographic proof linking what the agent paid for to what it actually received**."

### 0:40 – 1:40 | Solution: PayGuard x402 + HashKey Settlement Platform (HSP)
> "We built **PayGuard x402** as a policy-enforced escrow & settlement gateway between AI agents and paid tool APIs:
> 1. **Pre-Payment Policy Guard:** Enforces per-call caps, cumulative session budgets, domain allowlists, and sliding-window velocity limits before any ERC-20 / stablecoin signature leaves the agent wallet.
> 2. **402 Payment-Proof Handshake:** Captures HTTP `402` challenge headers, signs deterministic typed payment authorizations, and verifies merchant response hashes upon delivery.
> 3. **HashKey Chain HSP Settlement & Dispute Ledger:** Logs verifiable delivery receipts and dispute states (`10/10` automated unit tests verified) so enterprises get compliant, auditable A2A settlement."

### 1:40 – 2:30 | Live Proof
> *(Show `https://briantrivo.github.io/payguard-x402/`)*  
> "In our live interactive demo, an agent hits a protected endpoint -> receives an `x402` quote -> PayGuard approves within budget -> settles -> and blocks malicious overspend or unapproved merchants in real time."

### 2:30 – 3:00 | Roadmap & Ask
> "Built from Day 1 with modular policy hooks ready for HashKey Chain production agents. Thank you — happy to take questions!"
