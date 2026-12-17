# Lean kernel audit

`Verifier` is the Lean v4.35.0 executable reference. It imports Lean core/Std and the pinned `Catalog.Membrane` module; the strict JSON parser is local so float lexemes remain distinguishable from integer lexemes.

| Theorem or check | Contract invariant |
|---|---|
| `Verifier.Json.canonical` and float rejection in all modes | V1 |
| `Verifier.Sha256.selfTest` (FIPS 180-4 vectors) | V1, V2, V7, V10 |
| `Verifier.Interface.interval_check_true_iff` | V3 |
| `Verifier.Interface.nonlinear_without_certificate_never_passes` | V4 |
| `Verifier.Audit.topoSort` | V5 |
| `Verifier.Membrane.attenuate_refines_catalog`, `attenuate_no_escalation`, `distributivity` | V6 |
| `Verifier.Cache.lemmaCacheKey` | V7 |
| `Verifier.Cache.cache_substitution_soundness` | V8 |
| `Verifier.Cache.unmatched_delta_complete`, `unmatched_delta_nodup`, `unmatched_delta_subset_keys` | V9 |
| `Verifier.Audit.confirmBinding` | V10 |
| `Verifier.Audit.refusal_is_not_billable`, `billable_iff_verdict` | §2 billing |
| `Verifier.Audit.gateAction`, `verifyArtifact` (`self_verdict`, `hardware_actuation_forbidden` checks) | V11 |
| `scripts/lint_ownership.py` | V12 |
| `Verifier.Morphism.passing_check_preserves_each_interface` | V13 |

`verifyArtifact` computes cache hits and unmatched deltas with `Cache.cacheHits` and `Cache.unmatchedDelta`, checks interfaces with `Morphism.interfaceCompatible`, and `gateAction` derives grants with `Membrane.attenuate`.

The public declarations above are checked with Lean's `#print axioms` in `Verifier.lean`. Their proof dependencies are standard Lean axioms only (`propext`, `Classical.choice`, and `Quot.sound` where required); there are no `sorry`, `axiom`, or `native_decide` declarations.

## Graph

- ← [../docs/read-repository.md](../docs/read-repository.md)

## Commands

```sh
cd lean
lake build
lake exe cache-audit ../vectors/cache-1/vectors.json
lake exe cache-audit --emit ../vectors/cache-1/vectors.json
```
