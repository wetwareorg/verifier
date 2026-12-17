# `confirm-binding` — cached verdict-to-artifact binding confirmation

`type: resource.skill` · Mode 3 of the horizontal CPU verifier.

Confirm that a previously cached verdict receipt still binds the exact artifact bytes and pinned law set a downstream buyer holds.

## Specification

```json { type: notebook.cell }
{
  "id": "skills/confirm-binding.md",
  "type": "resource.skill",
  "role": "confirm cryptographic binding between a held artifact digest, pinned law set, and cached verdict receipt",
  "reads": ["docs/follow-agent-contract.md", "verifier.json"],
  "writes": [],
  "must": [
    "recompute binding digest over held_artifact_digest, pinned_law_sha, and verdict_receipt",
    "fail on any single-byte mismatch (bad_digest)",
    "return verification binding status only — never an insurance policy or IRL warranty"
  ],
  "check": ["V1", "V2", "V10"]
}
```

## Graph

- ← [../docs/read-repository.md](../docs/read-repository.md)
- ← [../docs/follow-agent-contract.md](../docs/follow-agent-contract.md)
- ← [verify-artifact.md](verify-artifact.md)
- → [../systems/consumer-underwriting.md](../systems/consumer-underwriting.md)

## Procedure

1. Parse `held_artifact_digest`, `pinned_law_sha`, `verdict_receipt` (`verdict`, `artifact_root`, `pinned_law_sha`, `receipt_digest`), and `expected_binding_digest`.
2. Recompute `receipt_digest` from the canonical verdict payload; mismatch → `bad_digest`.
3. Verify `verdict_receipt.artifact_root == held_artifact_digest` and `verdict_receipt.pinned_law_sha == pinned_law_sha`; mismatch → `bad_digest`.
4. Compute `binding_digest = sha256(canonical_json({"held_artifact_digest": ..., "pinned_law_sha": ..., "receipt_digest": ...}))` and confirm equality with `expected_binding_digest` (if provided).
5. Return `{ "bound": true, "verdict": verdict_receipt.verdict, "binding_digest": binding_digest }`.
