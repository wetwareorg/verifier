# `consumer-underwriting` — whole-economy buyers and underwriting boundary

`type: resource.system` · Downstream demand surface for the horizontal CPU verifier.

## Specification

```json { type: notebook.cell }
{
  "id": "systems/consumer-underwriting.md",
  "type": "resource.system",
  "role": "define whole-economy horizontal demand via thin external adapters and isolate verification from insurance underwriting",
  "reads": ["docs/follow-agent-contract.md", "skills/confirm-binding.md", "systems/stage0-modal-402.md"],
  "writes": [],
  "must": [
    "keep all vertical sector adapters strictly outside the normative kernel",
    "position verdicts as verification inputs feeding underwriting and settlement — never as insurance policies",
    "support pre-commit gating, verdict binding, and audit replay across every GDP sector"
  ],
  "check": ["V10", "V12"]
}
```

## Graph

- ← [../docs/read-repository.md](../docs/read-repository.md)
- ← [../docs/follow-agent-contract.md](../docs/follow-agent-contract.md)
- ← [../skills/confirm-binding.md](../skills/confirm-binding.md)
- ← [stage0-modal-402.md](stage0-modal-402.md)

## Whole-Economy Horizontal Coverage (External Thin Adapters)

The CPU verifier stays 100% horizontal (`--WLOG`). Thin external adapters map every manufacturable good or service across eight economic sectors onto the same three kernel modes (`gate-action`, `verify-artifact`, `confirm-binding`):

1. **Pharmaceuticals & Bio** *(live precedent: `wetwarehq/pharma` + `procedure`)* — pinned benchmark/UniProt/PDB records, Z3 interval rank/margin bounds, `.pro`→`.gcode` spec checks.
2. **Manufacturing & Hardware** — single-root `CAD + PCB + BOM` coherence, DRC/DFM tolerance bounds, supplier stock checks.
3. **Energy, Infrastructure & Aerospace** — linearized thermal/load safety-envelope proofs and quantized `[lo, hi]` telemetry conformance.
4. **Software & Agent Markets** — reproducible build digests, proof-delta checks, allow-only grant lattices before outer `402` settlement.
5. **Consumer Commerce & Travel** — realizable inventory/booking slots, per-purchase spend caps, continuous refund/chargeback trace replay.
6. **Finance & Insurance** — solvency/conservation invariants, ledger reconciliation, cached verdict-to-artifact binding feeding underwriting models.
7. **Science & Publishing** — FormalGen proof-delta replay, paid negative (`refuted`) receipts, peer-review reproducibility checks.
8. **Legal, Tax & Public Sector** — machine-checkable contract/clause consistency, statutory compliance bounds, auditable public-tender traces.

## Underwriting Boundary

Verification checks formal consistency conditional on pinned model `M_t`. Pricing cheap CPU replay as an insurance policy absorbs unbounded off-model tail risk (`1 - P(IRL | V_sim, M_t)`). Repeat buyers (downstream agents, marketplaces, journals, regulators, and insurers) pay to confirm that a cached verdict still binds the exact artifact they hold — separate insurers price the residual IRL policy.
