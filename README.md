# AEGIS — AI Rebalancing Agent with On-Chain Policy Vault

**HSK Chain Horizon Hackathon Seoul — Track 1: AI Agent Trading**

Aegis is an AI agent that manages a portfolio on HSK Chain — not by chasing
signals, but by enforcing a user-defined rebalancing policy **on-chain**.

The user writes a policy in natural language:

> "Keep 50% USDT / 30% WHSK / 20% WBTC, rebalance when drift exceeds 5%,
> max 100 USDT per trade, stop if daily loss exceeds 10%."

The agent translates that policy into an on-chain `PolicyVault`. The agent
monitors HSKSwap pools and Chainlink oracle prices; when the allocation
drifts from target, it proposes a rebalance. The vault verifies on-chain —
within caps? Pool on the allowlist? Slippage within limits? Pool price vs
oracle not too far off? — and only then executes the swap on HSKSwap.

Every decision and its reason is logged on-chain, so judges can verify the
track record without trusting a screenshot.

## Why this is different

- **Sentinel AI** (earlier Horizon participant) is a security scanner + trade
  gate. Aegis is not a scanner; verification is a *precondition*, the product
  is policy-driven rebalancing.
- **Flow / Avow** hunt per-market price drift vs an oracle. Aegis rebalances
  a **multi-asset portfolio toward target allocations** set by the user in
  natural language.

## Architecture

```
User policy (natural language)
        │  Gemini (free tier) + rule-based parser
        ▼
PolicyVault.sol  ── enforces on-chain ──► HSKSwap (Uniswap V3 fork)
  - targets + drift threshold                Router / QuoterV2
  - per-trade cap + daily volume cap         Pools: USDT/WHSK, USDT/WETH, USDT/WBTC
  - pool allowlist + max slippage            Chainlink ETH/USD, BTC/USD (read-only check)
  - DecisionLogged / Rebalanced events
        ▲
agent/ (Python + web3.py)
  - reads pool slot0 / TWAP + quotes
  - computes allocation drift
  - proposes rebalance (dry-run by default)
        │
        ▼
frontend/dashboard.html — allocation vs target, policy, decision history
```

## Repo layout

- `contracts/` — Foundry project: `PolicyVault.sol` + tests
- `agent/` — Python agent (web3.py): pool reads, drift math, policy parser
- `frontend/` — static dashboard, reads `agent/status.json`

## Quickstart

```bash
# Contracts
cd contracts && forge install foundry-rs/forge-std && forge test

# Agent (dry-run: reads chain, never broadcasts)
cd agent && pip install -r requirements.txt
cp ../.env.example .env   # fill VAULT_ADDRESS, AGENT_KEY only for --execute
python agent.py --network testnet
python agent.py --network testnet --execute   # broadcasts; needs approval + funds
```

## Chain

| | Testnet | Mainnet |
|---|---|---|
| Chain ID | 133 | 177 |
| RPC | https://testnet.hsk.xyz | https://mainnet.hsk.xyz |
| Explorer | https://testnet-explorer.hskchain.net | https://explorer.hskchain.net |
| Faucet | https://hsk.xyz/faucet | — |

HSKSwap (Uniswap V3 fork) addresses for both networks are in `agent/config.py`.
Testnet addresses were verified 1 Dec 2026: the factory's `getPool` was read
live on-chain and returned the expected pool, and the test tokens are
source-verified on the testnet explorer (public `faucet()`, 1×/hour).

## Deployed — HSK Testnet (chain 133)

PolicyVault: [`0xf56941578014ae225B02844a4214FBc3F704893A`](https://testnet-explorer.hskchain.net/address/0xf56941578014ae225B02844a4214FBc3F704893A) (deployed 1 Dec 2026 via Remix, owner = agent = `0xa94d67bd382e0bb6d3c2fc1584070eead441c729`)

- Deploy: [0x64373162…473b13ba](https://testnet-explorer.hskchain.net/tx/0x64373162112a998ab2aaa883d45534f9b2c525882cfc2e3a252ac8ec473b13ba)
- `setPoolAllowed` tWHSK/tUSDT pool: [0x13de7eaa…ceea1d](https://testnet-explorer.hskchain.net/tx/0x13de7eaa58329045ff58b432307975f1f6bfba3ffa66b00a081906d0a7ceea1d)
- `setPoolAllowed` tWBTC/tUSDT pool: [0xca388268…c2205](https://testnet-explorer.hskchain.net/tx/0xca388268252925a3e833c1cf22985c756bcc39df5030e00286ac51db51ec2205)
- `setPolicy` (50/30/20, drift 5%, cap 100 tUSDT/trade, daily 500, slippage 1%): [0x7fe2e1aa…4e577](https://testnet-explorer.hskchain.net/tx/0x7fe2e1aa94d9980aa0cf45b44cd556b5334b1b710b410a93cc0cd00e3fd4e577)

## Safety rules (standing)

- Free-only build: testnet first, no real funds without Eaglee's explicit
  approval. Mainnet deploy needs her go-ahead (real HSK gas).
- No X account step anywhere. No seed/private key in the repo (`.env` is
  gitignored; the agent only signs locally with `AGENT_KEY`).
- The vault never approves unlimited spending; every swap is capped,
  allowlisted and slippage-checked on-chain.

## Status

Contracts compile clean, **6/6 Foundry tests pass** (solc 0.8.20). PolicyVault is
**deployed and configured on HSK testnet** (see above). Next: fund the vault
with test tokens, run an end-to-end rebalance + an over-cap rejection demo,
record the 3–5 min demo video.

Submission deadline: **Thu 3 Dec 2026, 11:00 WIB**. Demo Day 5 Dec.
