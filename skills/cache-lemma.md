# `cache-lemma` — content-hashed compositional lemma indexing

`type: resource.skill` · Algorithmic engine for FormalGen proof reuse and unmatched-delta accounting.

## Specification

```json { type: notebook.cell }
{
  "id": "skills/cache-lemma.md",
  "type": "resource.skill",
  "role": "derive canonical SHA-256 lemma cache keys, audit cache integrity, and compute deduplicated unmatched DAG deltas",
  "reads": ["docs/follow-agent-contract.md", "docs/pin-sources.md", "verifier.json"],
  "writes": [],
  "must": [
    "bind pinned_law_sha, toolchain, src_interface, dst_interface, canonical body, and sorted dependency keys into every cache key",
    "verify cache entry integrity before substitution",
    "deduplicate shared unmatched nodes in diamond DAGs"
  ],
  "check": ["V1", "V5", "V7", "V8", "V9"]
}
```

## Graph

- ← [../docs/read-repository.md](../docs/read-repository.md)
- ← [../docs/follow-agent-contract.md](../docs/follow-agent-contract.md)
- ← [../docs/pin-sources.md](../docs/pin-sources.md)
- ← [verify-artifact.md](verify-artifact.md)
- → [../systems/constructor-reuse.md](../systems/constructor-reuse.md)

## Cache Key Rule (`V7`)

A cached lemma is composable only when every ambient assumption is bound inside its canonical digest:

```text
cache_key(node) = sha256(canonical_json({
  "pinned_law_sha": pinned_law_sha,
  "toolchain": toolchain,
  "src_interface": node.src_interface,
  "dst_interface": node.dst_interface,
  "body": node.body,
  "dep_keys": sorted(cache_key(d) for d in node.deps)
}))
```

## Unmatched Delta Rule (`V9`)

1. Topologically sort the DAG (cycle → refuse `cycle_in_dag`).
2. For each node in topological order, compute `cache_key(node)`.
3. If `cache_key` exists in the verified cache store:
   - Recompute the stored entry's digest; any mismatch refuses `tampered_cache` (`V8`).
   - Otherwise record a cache hit and skip re-checking.
4. Collect all cache misses into an ordered set keyed by `cache_key` so shared sub-lemmas in a diamond DAG are verified and billed **once**.
