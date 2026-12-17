# `gate-action` — pre-commit rule and grant-lattice gate

`type: resource.skill` · Mode 1 of the horizontal CPU verifier.

Check a proposed good or service action against pinned laws, formal realizability bounds (`C_mfg`), and an allow-only distributive grant lattice `(∪, ∩, ∅)` *before* spending physical energy, tooling, reagents, or counterparty capital.

## Specification

```json { type: notebook.cell }
{
  "id": "skills/gate-action.md",
  "type": "resource.skill",
  "role": "pre-commit gate over allow-only grants, linear spend/safety/tolerance caps, and multi-view coherence",
  "reads": ["docs/follow-agent-contract.md", "verifier.json"],
  "writes": [],
  "must": [
    "enforce deny-by-default allow-only lattice (U, n, empty)",
    "refuse any non-monotone deny rule (forbidden_deny_rule)",
    "verify requested capabilities lie inside attenuate(granted, policy)",
    "refuse hardware actuation commands (hardware_actuation_forbidden)"
  ],
  "check": ["V3", "V4", "V6", "V11"]
}
```

## Graph

- ← [../docs/read-repository.md](../docs/read-repository.md)
- ← [../docs/follow-agent-contract.md](../docs/follow-agent-contract.md)
- → [verify-artifact.md](verify-artifact.md)
- → [../systems/stage0-modal-402.md](../systems/stage0-modal-402.md)

## Procedure

1. Validate envelope fields (`requested`, `granted`, `policy`, optional `bounds`, optional `actuates_hardware`). Missing required fields return `bad_envelope`.
2. If `actuates_hardware` is true, return `hardware_actuation_forbidden` (`procedure` Ax.9).
3. Reject any `deny` field or non-monotone negation token (`forbidden_deny_rule`, pinning `catalog` `Membrane.lean`).
4. Compute effective grants `E = meet(granted, policy)` where `meet` is set intersection; verify `requested ⊆ E` (otherwise refuse `grant_escalation`).
5. Evaluate linear rational/integer constraints `C_mfg` (spend caps, tolerances, safety margins) using exact arithmetic:
   - Nonlinear constraint without a linear certificate → refuse `unchecked_nonlinear`.
   - Violated linear constraint → emit billable `refuted` verdict (early ideation falsification).
   - All grants and linear constraints clear → emit `verified` verdict.
