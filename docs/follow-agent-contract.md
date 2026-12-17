# `follow-agent-contract` — the verifier contract

`type: resource.contract` · normative. Every other file in this repository is subordinate to this one.

`verifier` is a horizontal, domain-agnostic (`--WLOG`) deterministic CPU verification kernel for manufacturable goods and services. Untrusted formalizers pay the expensive search (proposing specifications, multi-view artifacts, and proofs); the verifier runs cheap deterministic CPU compilation to falsify broken candidates early at ideation and check consistency and binding on survivors at handoff.

## Specification

```json { type: notebook.cell }
{
  "id": "docs/follow-agent-contract.md",
  "type": "resource.contract",
  "role": "define the horizontal CPU verification kernel, multi-view coherence, cache composability, grant lattice, verdicts, and closed refusal codes",
  "reads": ["DISCLAIMER", "verifier.json", "ooc/verifier.og"],
  "writes": [],
  "must": [
    "refuse never guess (K1)",
    "verdicts are computed never authored (K2)",
    "one canonical root per artifact (K4)",
    "replay is normative (K5)",
    "limits and pins live in verifier.json (K6)",
    "pin upstream repos never vendor (K7)",
    "bill strictly on unmatched cache delta including paid refuted checks",
    "never assert physical truth, wet-lab efficacy, hardware actuation, or insurance pricing"
  ],
  "check": ["V1-V13"]
}
```

## Graph

- ← [read-repository.md](read-repository.md)
- → [pin-sources.md](pin-sources.md)
- → [../skills/gate-action.md](../skills/gate-action.md)
- → [../skills/verify-artifact.md](../skills/verify-artifact.md)
- → [../skills/cache-lemma.md](../skills/cache-lemma.md)
- → [../skills/confirm-binding.md](../skills/confirm-binding.md)
- → [../systems/stage0-modal-402.md](../systems/stage0-modal-402.md)
- → [../systems/constructor-reuse.md](../systems/constructor-reuse.md)
- → [../systems/consumer-underwriting.md](../systems/consumer-underwriting.md)
- → [../systems/probe-boundary.md](../systems/probe-boundary.md)

## Contraindications

- **Not an a priori oracle of IRL success.** Under a Bayesian view, CPU simulation and formal checking yield only a conditional result relative to a pinned model `M_t`, never a strict biconditional `V_sim(S) <=> IRL(S)`. Model misspecification breaks `V_sim => IRL`; unmodeled mechanisms and computational irreducibility break `IRL => V_sim`.
- **Not a proof-search engine.** Proof search, synthesis, and proposal generation remain the untrusted Formalizer's expense. The verifier checks only submitted artifacts, bounds, proofs, and traces.
- **Not an insurer or underwriter.** Verdicts are verification inputs confirming that a cached check still binds a held artifact under `M_t`; pricing residual off-model tail risk belongs to separate insurers.
- **Not a hardware controller or probe operator.** Per `wetwareorg/procedure` Ax.6/9 and `wetwareorg/popper` §0 (`self_verdict`), the verifier never drives actuators, runs physical probes, or judges its own lab runs.
- **Not vertical software.** Sector adapters (pharma/bio, hardware, energy/aerospace, software/agents, consumer/travel, finance/insurance, science/publishing, legal/public) stay strictly outside the normative kernel.

## §1 Universal Primitive

Every verification request reduces to one pure deterministic function over canonical bytes:

```text
root(R) -> coherence(v_1..v_k) /\ realizable(C_mfg, grant_cap, trace) -> {verified | refuted | refusal_code}
```

1. **Single canonical root (`R`):** Every submitted good or service specification carries a canonical SHA-256 root digest computed over sorted keys and UTF-8 compact JSON.
2. **Multi-view coherence (`V1`–`V2`):** Every derived view `v_i` (for example `CAD + PCB + BOM`, `panel.csv + UniProt/PDB + SPEC.md`, `.pro + .gcode`, cart + inventory + spend cap, or contract + ledger) must declare and match root `R`. Any mismatch halts immediately as `view_drift` or `refuted`.
3. **Formal realizability (`C_mfg`, `V3`–`V5`):** Linear integer/rational interval bounds and pinned law morphisms are checked deterministically on CPU. Any unchecked nonlinear side-condition must be explicitly flagged (`unchecked_nonlinear`) and never silently discharged.
4. **Bounded allow-only grant lattice (`V6`):** Pre-commit actions are checked against an allow-only distributive lattice `(∪, ∩, ∅)` (pinning `wetwareorg/catalog` `lean/Catalog/Membrane.lean`). Attenuation `meet(capabilities, policy)` never escalates (`no_escalation`). Non-monotone `deny` rules are refused (`forbidden_deny_rule`).
5. **Content-hashed proof-delta cache (`V7`–`V9`):** Each lemma node in a verification DAG is keyed by:
   `cache_key = sha256(pinned_law_sha || toolchain || src_interface || dst_interface || canonical_body || sorted_dep_keys)`.
   Verified cache hits are reused without re-checking; only the deduplicated **unmatched delta** `delta(G, cache)` is executed and billed.
6. **Verdict binding (`V10`):** Consumers verify `sha256(held_artifact_digest || pinned_law_sha || verdict_receipt_digest)` to confirm a cached verdict still binds the exact artifact they hold.

## §2 Verdicts vs. Refusals (`K1`, `K2`)

| Outcome | Class | Billable | Meaning |
|---|---|---|---|
| `verified` | Verdict | Yes (`unmatched_delta_nodes`) | Artifact survived all pinned laws, coherence checks, bounds, and trace replay under `M_t` |
| `refuted` | Verdict | Yes (`unmatched_delta_nodes`) | Well-formed artifact violated a pinned law, bound, tolerance, or trace check (cheap early falsification) |
| `refusal_code` | Refusal | No (zero mutation) | Malformed envelope, unpinned law, bad digest, tampered cache, cycle, nonlinear gap, grant escalation, or resource cap |
| `interface_mismatch` | Refusal | No (zero mutation) | A dependency's destination interface differs from the node's source interface |

Closed refusal codes are pinned in `verifier.json`:
`bad_envelope`, `unpinned_law`, `bad_digest`, `view_drift`, `grant_escalation`, `forbidden_deny_rule`, `unchecked_nonlinear`, `tampered_cache`, `cycle_in_dag`, `resource_limit`, `self_verdict`, `hardware_actuation_forbidden`, `interface_mismatch`.

## §3 Two Paid CPU Jobs

- **Ideation (falsification sieve):** Authors and formalizers pay pennies per unmatched delta to kill broken specs (`refuted`) before spending fab, wet-lab, launch, or counterparty capital.
- **Handoff (consistency & binding):** Downstream agents, marketplaces, journals, regulators, and insurers pay to check unmatched deltas or confirm that a cached verdict still binds a held artifact.

## §4 Check Invariants (`V1–V13`)

- `V1`: Canonical JSON encoding is deterministic (`sort_keys=True`, compact separators `,` and `:`); requests and cache values reject floating-point numbers anywhere in the JSON tree.
- `V2`: Every view digest and root binding matches its recomputed `sha256`.
- `V3`: Linear interval bounds (`lo <= val <= hi`, strict margin comparisons) evaluate with exact rational arithmetic (`fractions.Fraction`, zero float drift).
- `V4`: Any nonlinear constraint returns `unchecked_nonlinear` unless an explicit linear certificate is supplied.
- `V5`: DAG verification rejects cycles (`cycle_in_dag`) before execution.
- `V6`: Allow-only grant lattice satisfies `attenuate(c, p) <= c` and refuses `deny` rules (`forbidden_deny_rule`).
- `V7`: Cache key binds all ambient assumptions (`pinned_law_sha`, `toolchain`, interfaces, body, dependencies).
- `V8`: Tampered cache entries fail digest verification (`tampered_cache`) and are never trusted.
- `V9`: Shared unmatched nodes in a diamond DAG are deduplicated and billed once.
- `V10`: Binding receipts fail on any 1-byte change to artifact digest, pinned law SHA, or verdict.
- `V11`: Requests claiming self-verified probe outputs refuse as `self_verdict`; requests attempting actuator commands refuse as `hardware_actuation_forbidden`.
- `V12`: Core specifications contain zero banned ownership/settlement tokens (`scripts/lint_ownership.py`).
- `V13`: Every dependency's `dst_interface` is byte-identical under canonical JSON to its consumer's `src_interface`; otherwise verification refuses as `interface_mismatch`.
