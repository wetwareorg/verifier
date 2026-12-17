---
name: wetware-verifier
description: "Use when verifying specs, gating agent actions, or confirming verdict bindings via getwetware.xyz/checks."
---

# Wetware Verifier

Call the live deterministic CPU verifier at `https://getwetware.xyz/checks` (HTTP + x402 v2 / Stripe) or `https://getwetware.xyz/checks/mcp` (unauthenticated Streamable HTTP MCP).

## When to use

- **Pre-commit action gate (`gate_action`):** Check an agent action against an allow-only grant lattice `(∪, ∩, ∅)` and exact rational spend/safety bounds before committing capital or state.
- **Artifact & proof-delta check (`verify_artifact`):** Check multi-view root coherence (`CAD+PCB+BOM`, `panel.csv+SPEC.md`, `.pro+.gcode`, contracts) and DAG lemmas against the server-owned SHA-256 cache (pay only for unmatched delta nodes; cached hits are free).
- **Verdict binding (`confirm_binding`):** Confirm a cached verdict receipt still binds the exact artifact digest and pinned law SHA you hold.

## Endpoints

- Offer JSON: `GET https://getwetware.xyz/checks`
- Plain-text agent instructions: `GET https://getwetware.xyz/checks/bot.txt`
- OpenAPI 3.1: `GET https://getwetware.xyz/checks/openapi.json`
- MCP (Streamable HTTP): `POST https://getwetware.xyz/checks/mcp`
- Submit check: `POST https://getwetware.xyz/checks`
- Fetch result: `GET https://getwetware.xyz/checks/{job_id}`

## Pricing & Payment

- `1` cent USD per unmatched delta node (`50` cent first-buyer minimum; `confirm_binding` flat `50` cents; fully cached = `$0`; `422` refusals = `$0`; both `verified` and `refuted` are billable).
- **Autonomous agents (x402 v2):** On HTTP `402`, sign the `PAYMENT-REQUIRED` header (USDC `exact` on Base `eip155:8453` or Solana `solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp`, PayAI facilitator) and retry the exact same `POST /checks` body with `PAYMENT-SIGNATURE`.
- **Card fallback (Stripe Checkout):** Open `checkout_url` from the `402` body, then retry `POST /checks` with `X-Stripe-Checkout-Session: cs_...`.

## Rules

- Encode all numeric bounds as integers or exact decimal/rational strings — floats are refused (`bad_envelope`).
- Never send a caller-supplied `cache` field — Stage-0 enforces a server-owned lemma cache.
- A `verified` verdict certifies formal consistency conditional on the pinned model `M_t`, never physical truth or an insurance warranty.
