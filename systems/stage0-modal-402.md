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

1. `POST /checks` validates body size, JSON syntax, and mode, then runs a quote pass in a bounded worker subprocess using `max_wall_seconds` and `max_rss_mb` from `verifier.json`.
2. Kernel refusals return `422` without settlement. A worker timeout, resource-limit failure, nonzero exit, or invalid output becomes the non-billable `resource_limit` refusal and is never reported as `refuted`.
3. A zero-delta result is free: it is stored and returned as `202` with `Location: /checks/{job_id}`. For a billable result, the first request creates a Stripe Checkout Session and returns `402` with the amount and session URL, but not the verdict. If pricing is unset, the endpoint fails closed with `503`.
4. The retry supplies `X-Stripe-Checkout-Session`. Settlement is accepted only for a paid, complete session whose `metadata.request_digest` and `client_reference_id` match the canonical request digest and whose amount and currency match the quote.
5. An accepted session maps idempotently to one job. The endpoint returns `202` with `Location: /checks/{job_id}`; `GET /checks/{job_id}` returns the stored request digest and deterministic kernel result.
6. The worker applies subprocess `RLIMIT_AS`, `RLIMIT_CPU`, and a wall timeout. Stage 0 is CPU-only (`gpu: none`); the implementation is in `stage0/`, outside the deterministic kernel.

## Stage-0 Capital Gate (`K6`)

- `idle_hardware_capex_usd = 0`: start on metered Modal CPU (`https://modal.com/docs/guide/resources`) with zero reserved idle hardware.
- Dedicated local/fleet CPU boxes are authorized only after observed repeat paid volume clears `revenue_gate_repeat_paid_checks` and `revenue_gate_repeat_buyers` in `verifier.json`.
