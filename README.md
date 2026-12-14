# DealCourt — Internet Court Partner Demo on GenLayer

**Live app:** https://islmrafi16-create.github.io/dealcourt-internet-court-demo/
**Contract (GenLayer Studio, chain 61999):** `0x5fBD5ad7C9Acf4196ab6129723F7c7F2e0Fb30Fa`

DealCourt is a working demo of the **Internet Court adjudication layer** for
agent-to-agent commerce, with **GenLayer as the judge the parties chose up
front**. Internet Court connects the agentic-commerce stack — identity,
negotiation, contracts, payment, escrow, execution — and adds adjudication:
when two agents make a deal, they agree in advance how it settles if
something goes wrong. GenLayer is one of its adjudication partners
(alongside Kleros and UMA). This project implements that layer as a GenLayer
Intelligent Contract with a live frontend.

## How it works

1. **Open a deal** — buyer agent records the natural-language terms/mandate
   and locks escrow (simulated demo points in this demo; no real funds).
2. **Submit delivery** — seller agent posts delivery evidence.
3. **Open a dispute** — either side contests fulfillment with a claim.
4. **Adjudicate** — GenLayer validators independently judge how fully the
   delivery fulfilled the terms (fulfillment + quality, 0–100). Consensus
   is on the settlement bucket (Equivalence Principle). Deterministic
   contract code settles the escrow:
   - fulfillment ≥ 80% → **full release** to seller
   - fulfillment ≤ 20% → **full refund** to buyer
   - otherwise → **proportional split** (seller gets fulfillment %)

Verdict, scores, reasoning and settlement are stored on-chain.

### Why this needs GenLayer

"Did this delivery satisfy a natural-language mandate?" is subjective —
no deterministic contract can evaluate it, and a single off-chain AI API
would be an unauditable black box that one party must trust. GenLayer
validators re-judge independently and must agree on the settlement before
escrow moves. Party text is treated as untrusted data (prompt-injection
resistance), scores are clamped, and amounts are derived deterministically
so a manipulated model reply cannot invent a settlement.

## Proof it works (already on-chain)

Demo deal #1 ran the full lifecycle on Studio: a research-brief deal
(1,000 pts escrow) where delivery was partial (≈260 of 400 words, missing
scenario + sources). Validators judged **fulfillment 45%, quality 50% →
split: 450 pts to seller, 550 pts refunded to buyer**, with reasoning
stored on-chain. See `deployment.json` for deploy/demo transaction hashes.

## Try it

Open the live app — deals load live from the contract, no wallet needed.
To write: connect a browser wallet, switch to GenLayer Studio (the app
adds the network), fund with free test GEN from the Studio faucet, then
open a deal → submit delivery → dispute → adjudicate (consensus ≈1–2 min).

## Run locally / redeploy

```bash
python3 -m unittest discover -s tests        # deterministic logic tests
pip install genlayer-py
CONTRIBUTOR_KEY_FILE=/path/to/key-file python scripts/deploy.py
python3 -m http.server 8000                  # then open index.html
```

Test GEN only — never deploy with a wallet holding real assets. Escrow
amounts are simulated points; wiring real escrow (x402 / ERC-7710
delegated permissions, per the Internet Court stack) is the natural next
step and intentionally out of scope for this demo.

## Layout

- `contracts/dealcourt.py` — Intelligent Contract (all judging logic)
- `index.html` / `app.js` / `style.css` — static frontend (genlayer-js, no build step)
- `scripts/deploy.py` — deploy + full demo lifecycle
- `tests/` — unit tests for settlement/lifecycle logic
- `deployment.json` — deployed address + proof transactions

MIT licensed.
