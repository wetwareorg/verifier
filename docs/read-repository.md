# `read-repository` — map the verifier specification

`type: resource.router` · non-normative; `docs/follow-agent-contract.md` governs on any conflict.

`verifier` specifies a horizontal, domain-agnostic CPU verification service across manufacturable goods and services.

## Specification

```json { type: notebook.cell }
{
  "id": "docs/read-repository.md",
  "type": "resource.router",
  "role": "route agents and reviewers to the governing contract, skills, systems, and reference code",
  "reads": ["DISCLAIMER"],
  "writes": [],
  "must": ["read DISCLAIMER first", "apply docs/follow-agent-contract.md before any skill or system"],
  "check": ["every route resolves inside the repository"]
}
```

## Graph

- → [follow-agent-contract.md](follow-agent-contract.md)
- → [pin-sources.md](pin-sources.md)
- → [../skills/gate-action.md](../skills/gate-action.md)
- → [../skills/verify-artifact.md](../skills/verify-artifact.md)
- → [../skills/cache-lemma.md](../skills/cache-lemma.md)
- → [../skills/confirm-binding.md](../skills/confirm-binding.md)
- → [../systems/stage0-modal-402.md](../systems/stage0-modal-402.md)
- → [../systems/constructor-reuse.md](../systems/constructor-reuse.md)
- → [../systems/consumer-underwriting.md](../systems/consumer-underwriting.md)
- → [../systems/probe-boundary.md](../systems/probe-boundary.md)
- → [../lean/AUDIT.md](../lean/AUDIT.md)

## Route

| Task | Path |
|---|---|
| Read the governing rules, objects, and refusal codes | `docs/follow-agent-contract.md` |
| Inspect pinned upstream repos and external papers | `docs/pin-sources.md` + `verifier.json` |
| Gate a pre-commit action against laws and grant lattice | `skills/gate-action.md` |
| Falsify or verify a multi-view artifact / DAG on CPU | `skills/verify-artifact.md` |
| Compute content-hashed lemma keys and unmatched deltas | `skills/cache-lemma.md` |
| Confirm a cached verdict still binds a held artifact | `skills/confirm-binding.md` |
| Serve Stage-0 metered CPU behind outer HTTP `402` | `systems/stage0-modal-402.md` |
| Understand proof-cache monetization without public-byte resale | `systems/constructor-reuse.md` |
| Scope whole-economy buyers and underwriting boundaries | `systems/consumer-underwriting.md` |
| Enforce one-way physical probe separation (`ROBOTS`/`ROCKETS`/`REACTORS`) | `systems/probe-boundary.md` |
| Traverse without reading prose | `ooc/verifier.og` |
| Run deterministic reference checks and golden vectors | `ref/verifier.py` + `tests/test_verifier.py` |
| Inspect the Lean kernel, theorem map, and exact parity harness | `lean/` + `tests/test_parity.py` |

## Reading Order

```mermaid { type: notebook.cell }
flowchart LR
  D[DISCLAIMER] --> R[read-repository]
  R --> C[follow-agent-contract]
  C --> P[pin-sources]
  C --> G[gate-action]
  C --> V[verify-artifact]
  V --> L[cache-lemma]
  V --> B[confirm-binding]
  V --> M[stage0-modal-402]
  L --> CR[constructor-reuse]
  B --> CU[consumer-underwriting]
  P --> PB[probe-boundary]
```
