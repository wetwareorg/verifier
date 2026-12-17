# `stage0-modal-402` — metered CPU execution behind outer HTTP 402

`type: resource.system` · Transport and Stage-0 capital discipline boundary.

Stage 0 serves deterministic CPU checks on usage-priced Modal workers behind an outer HTTP `402` metering envelope with zero idle hardware capex until repeat paid checks clear the revenue gate pinned in `verifier.json`.

## Specification

```json { type: notebook.cell }
{
  "id": "systems/stage0-modal-402.md",
  "type": "resource.system",
  "role": "separate outer HTTP 402 transport and metered Stage-0 CPU execution from the ownership-free normative verification kernel",
  "reads": ["docs/follow-agent-contract.md", "verifier.json"],
  "writes": [],
  "must": [
    "validate inputs before quoting or charging",
    "keep HTTP 402 transport strictly outside the deterministic kernel",
    "authorize dedicated hardware spend only after repeat paid checks clear verifier.json stage0 gates",
    "distinguish billable verified/refuted checks from non-billable pre-execution refusals"
  ],
  "check": ["V12"]
}
```

## Graph

- ← [../docs/read-repository.md](../docs/read-repository.md)
- ← [../docs/follow-agent-contract.md](../docs/follow-agent-contract.md)
- ← [../skills/gate-action.md](../skills/gate-action.md)
- ← [../skills/verify-artifact.md](../skills/verify-artifact.md)
- → [constructor-reuse.md](constructor-reuse.md)
- → [consumer-underwriting.md](consumer-underwriting.md)

## Outer HTTP Flow

1. `POST /checks` validates body size, JSON syntax, and mode. A caller-supplied `cache` is refused with `422`; the request digest covers only `mode` and `request`. The quote pass runs in a bounded worker subprocess using `max_wall_seconds` and `max_rss_mb` from `verifier.json`.
2. For `verify_artifact`, Stage 0 builds the worker cache only from its server-side lemma store. A verified result is added to that store only after its job is stored; refusals and refuted results never seed it. Kernel refusals return `422` without settlement.
3. Pricing is: `confirm_binding` with `bound` status costs 50 cents. With no cache hits, delta nodes cost `max(nodes * price_cents_per_delta_node, min_charge_cents)`. With hits, the raw node price applies; below the Stripe minimum, policy either waives the charge or floors it to the minimum. Zero-amount results are stored and returned as `202`; unset per-node pricing fails closed with `503`.
4. A positive quote creates a Stripe Checkout Session and returns `402` with the amount and checkout URL, but not the verdict. The amount and request digest are written to session metadata, with the digest also used as `client_reference_id`. The success URL is `https://getwetware.xyz/checks/paid?session_id={CHECKOUT_SESSION_ID}`.
5. The retry supplies `X-Stripe-Checkout-Session`. Settlement requires a paid, complete session whose metadata digest and client reference match, whose currency is configured, and whose total equals the amount in metadata and meets the Stripe minimum. The quoted amount is not recalculated if the lemma cache has grown. Accepted sessions map idempotently to one job.
6. Accepted work is run against the current server cache, stored, and returned as `202` with `Location: /checks/{job_id}`. `GET /checks/{job_id}` returns the stored request digest and deterministic kernel result.
7. The worker applies subprocess `RLIMIT_AS`, `RLIMIT_CPU`, and a wall timeout; failures become the non-billable `resource_limit` refusal and are never reported as `refuted`. Stage 0 is CPU-only (`gpu: none`); the implementation is in `stage0/`, outside the deterministic kernel.
8. `GET /metrics` tracks waived cents separately from collected cents as a counter, not revenue; `price_alarm` is true when waived cents exceed collected cents, signaling that the node price is wrong.
9. The public API base is `https://getwetware.xyz/checks`, proxied by `stage0/proxy/worker.js` to `https://wetwarehq--verifier-stage0-serve.us-east.modal.run`; `/checks/paid` remains the success page.

## Stage-0 Capital Gate (`K6`)

- `idle_hardware_capex_usd = 0`: start on metered Modal CPU (`https://modal.com/docs/guide/resources`) with zero reserved idle hardware.
- Dedicated local/fleet CPU boxes are authorized only after observed repeat paid volume clears `revenue_gate_repeat_paid_checks` and `revenue_gate_repeat_buyers` in `verifier.json`.
