# `constructor-reuse` — content-hashed proof-cache flywheel

`type: resource.system` · Economic engine for amortizing CPU verification across synthetic reasoning chains.

## Specification

```json { type: notebook.cell }
{
  "id": "systems/constructor-reuse.md",
  "type": "resource.system",
  "role": "specify FormalGen content-hashed proof reuse and close the open-cache margin leak",
  "reads": ["docs/follow-agent-contract.md", "docs/pin-sources.md", "skills/cache-lemma.md"],
  "writes": [],
  "must": [
    "treat FormalGen content-hashed lemma reuse as the billable amortization mechanism",
    "keep Constructor Theory and Assembly Theory strictly conceptual and non-billable",
    "capture margin via private delta checks, SLA binding confirmation, or curated registries rather than reselling public cache bytes"
  ],
  "check": ["V7", "V8", "V9"]
}
```

## Graph

- ← [../docs/read-repository.md](../docs/read-repository.md)
- ← [../docs/follow-agent-contract.md](../docs/follow-agent-contract.md)
- ← [../docs/pin-sources.md](../docs/pin-sources.md)
- ← [../skills/cache-lemma.md](../skills/cache-lemma.md)
- ← [stage0-modal-402.md](stage0-modal-402.md)

## Flywheel Mechanics

- **Algorithmic engine (`FormalGen`):** Compositional proof steps are indexed by canonical `sha256` digests (`skills/cache-lemma.md`). As shared libraries of verified lemmas grow, each subsequent check pays compute only on its deduplicated unmatched delta `delta(G, cache)`.
- **Non-billable framing:** Constructor Theory ("a constructor can exist") and Assembly Theory (construction index) are conceptual framing only — they add zero billable certificate guarantees and are never priced as consumer warranties.
- **Plugging the open-cache leak:** Public caches reduce *everyone's* replay cost and can be mirrored freely; they do not confer exclusive resale rights over public bytes. Sustainable margin is captured through:
  1. **Private delta checks** over proprietary specs and pre-release artifacts;
  2. **SLA binding confirmation** confirming cached verdicts still bind held counterparty artifacts;
  3. **Curated domain registries** maintaining pinned, audited law sets and linear tolerance envelopes.
