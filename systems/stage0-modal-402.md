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

## Outer HTTP Flow (Proposal)

1. `POST /checks` validates envelope syntax, pinned law digest, and cache-delta size *before* quoting (malformed inputs fail fast with `422` and zero charge).
2. Return HTTP `402` carrying an input-bound quote computed strictly from `unmatched_delta_nodes` and resource caps (`max_wall_seconds`, `max_rss_mb` in `verifier.json`).
3. Accept a retried request carrying outer settlement proof, map `(request_digest, receipt)` idempotently to one job, and return `202` with `Location: /checks/{job_id}`.
4. `GET /checks/{job_id}` returns the deterministic kernel verdict (`verified` or `refuted`, both billable) plus its canonical `receipt_digest` and `binding_digest`.
5. Infrastructure failure or resource exhaustion (`resource_limit`) is never reported as `refuted`.

## Stage-0 Capital Gate (`K6`)

- `idle_hardware_capex_usd = 0`: start on metered Modal CPU (`https://modal.com/docs/guide/resources`) with zero reserved idle hardware.
- Dedicated local/fleet CPU boxes are authorized only after observed repeat paid volume clears `revenue_gate_repeat_paid_checks` and `revenue_gate_repeat_buyers` in `verifier.json`.
