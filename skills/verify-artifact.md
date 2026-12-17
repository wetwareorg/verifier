# `verify-artifact` — ideation falsification and proof-delta replay

`type: resource.skill` · Mode 2 of the horizontal CPU verifier.

Verify or cheaply falsify a submitted multi-view artifact and proof/trace DAG against pinned laws on deterministic CPU, executing and billing strictly on the deduplicated unmatched cache delta.

## Specification

```json { type: notebook.cell }
{
  "id": "skills/verify-artifact.md",
  "type": "resource.skill",
  "role": "check single-root multi-view coherence, DAG realizability, and trace replay on unmatched delta",
  "reads": ["docs/follow-agent-contract.md", "verifier.json"],
  "writes": [],
  "must": [
    "verify single canonical root R across all declared views",
    "reject cycles and tampered cache entries before execution",
    "require dependency destination interfaces to match consumer source interfaces",
    "bill strictly on deduplicated unmatched delta nodes including paid refuted verdicts",
    "refuse self-verified probe outputs (self_verdict)"
  ],
  "check": ["V1", "V2", "V3", "V4", "V5", "V7", "V8", "V9", "V11", "V13"]
}
```

## Graph

- ← [../docs/read-repository.md](../docs/read-repository.md)
- ← [../docs/follow-agent-contract.md](../docs/follow-agent-contract.md)
- ← [gate-action.md](gate-action.md)
- → [cache-lemma.md](cache-lemma.md)
- → [confirm-binding.md](confirm-binding.md)
- → [../systems/stage0-modal-402.md](../systems/stage0-modal-402.md)

## Procedure

1. Parse canonical envelope (`pinned_law_sha`, `artifact_root`, `views[]`, `dag[]`, optional `origin_is_self_probe`).
2. Refuse `self_verdict` if `origin_is_self_probe` is true (`popper` §0).
3. Verify `pinned_law_sha` is non-empty and valid 64-hex `sha256` (otherwise `unpinned_law`).
4. Check multi-view coherence (`V2`): recompute `sha256` over canonical bytes of every view `v_i` and confirm each view's declared `root` equals `artifact_root` and its digest matches (mismatch → `view_drift` or `refuted` depending on envelope vs. content check; exact code pinned in `ref/verifier.py`).
5. Validate DAG acyclicity (`cycle_in_dag`) and resolve content-hashed lemma keys via `skills/cache-lemma.md`, deduplicating diamond dependencies (`V9`).
6. In topological order, require every dependency's `dst_interface` to equal the current node's `src_interface` under canonical JSON bytes (`interface_mismatch` otherwise).
7. Audit every matched cache entry against its recomputed `cache_key` (`tampered_cache` on mismatch).
8. Execute deterministic linear bound / rule checks **only** on the unmatched delta nodes:
   - Any unchecked nonlinear predicate → non-billable `unchecked_nonlinear`.
   - Any violated linear bound or failing check → billable `refuted` verdict naming the first counterexample node.
   - All unmatched delta nodes pass → billable `verified` verdict + canonical `verdict_receipt_digest`.
