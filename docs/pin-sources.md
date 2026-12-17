# `pin-sources` — upstream commits and external references

`type: resource.pins` · normative pins (`K7`: pin, never vendor). Exact commit SHAs are mirrored in `verifier.json`.

## Specification

```json { type: notebook.cell }
{
  "id": "docs/pin-sources.md",
  "type": "resource.pins",
  "role": "pin neighbouring wetware repositories and external algorithmic references with explicit scope limits",
  "reads": ["verifier.json"],
  "writes": [],
  "must": ["pin exact commit SHAs for stack neighbours", "separate algorithmic bases from non-billable conceptual framing"],
  "check": ["every SHA matches verifier.json"]
}
```

## Graph

- ← [read-repository.md](read-repository.md)
- ← [follow-agent-contract.md](follow-agent-contract.md)
- → [../skills/cache-lemma.md](../skills/cache-lemma.md)
- → [../systems/constructor-reuse.md](../systems/constructor-reuse.md)
- → [../systems/probe-boundary.md](../systems/probe-boundary.md)

## Pinned Stack Neighbours

| Repository | Pinned `main` SHA | Borrowed Invariant |
|---|---|---|
| `wetwareorg/catalog` | `124a64dc87cfae5f19cd1d65e3174c973f47f6a0` | Allow-only distributive grant lattice (`lean/Catalog/Membrane.lean`), Lean `v4.35.0` core-only audit discipline, ownership lint (`scripts/lint_ownership.py`) |
| `wetwareorg/web` | `e1c771e387420644857558e83b766dde3ee8efa5` | K1–K10 K-lines (`docs/recall-klines.md`), K9 SPECbase shape, mutual `## Graph` reciprocity, `W8` `.og` SHA-256 checksum |
| `wetwareorg/popper` | `80cb8fda5a57850826ed5855da06ff75c780ae91` | Popperian asymmetry, `<= 1 bit` empirical verdicts, `self_verdict` refusal, Contraindications ("Lean checks the rule, never physical truth") |
| `wetwareorg/procedure` | `aee35251e7f57f11499b7dd2f310667a4ff52ac6` | Ax.6 single-cycle realtime loop; Ax.9 specification-only output boundary (`ACT` never drives hardware) |
| `wetwareorg/water` | `941f7632357316992565c8d459a8d9f57846d53c129933c6d91033a1cfa21d50` | Canonical `sha256:` JSON identifiers and dual Python/Lean validation parity |
| `wetwarehq/pharma` | `1ee878322ee0fa11868e43ee7137478084eac916` | Live domain-adapter precedent: SHA-256 pinned snapshots + exact linear real arithmetic counterexample stop (`generate.py --formal-cpu-verification`) |

## External Algorithmic & Operational References

- **FormalGen (`arXiv:2611.41809v1`, Marom & Buehler, 2026-11-30):** Algorithmic basis for typed law morphisms, content-hashed compositional lemma reuse, and unmatched-delta amortization. Note: FormalGen still requires external simulation (FEM) for physical validation — formal checking certifies derivation under pinned laws only.
- **Modal metered CPU (`https://modal.com/docs/guide/resources`):** Stage-0 usage-priced CPU execution surface with zero idle hardware capex.
- **Stripe API `2026-11-18.endive`:** Checkout Sessions are used for outer settlement only and never enter the deterministic kernel.
- **Constructor Theory & Assembly Theory (conceptual framing only):** Explicitly non-billable conceptual inspirations (`WET-189`). Neither supplies a billable consumer certificate or a physical warranty.
