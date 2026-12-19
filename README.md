# verifier

CPU lock for Wetware. The company is one rented `REACTORS` vessel ([`wetwareorg/reactor`](https://github.com/wetwareorg/reactor)). This repo does not start the pump and does not sell the run.

`"Does this artifact follow from pinned laws / replay its trace?" == CPU COMPILATION`

Live lock: `https://getwetware.xyz/` (`/checks`, `/checks/mcp`, `/checks/openapi.json`, `/checks/bot.txt`). Not the product.

Read [`DISCLAIMER`](DISCLAIMER) first. On conflict, [`docs/follow-agent-contract.md`](docs/follow-agent-contract.md) governs. Router: [`docs/read-repository.md`](docs/read-repository.md). Index: [`ooc/verifier.og`](ooc/verifier.og).

## Role

No new bit without a shot. Three classes, one membrane: `ROBOTS` place, `ROCKETS` cross, `REACTORS` copy matter. Exact rational `[lo, hi]`, append-only trace, `<= 1 bit`. `V1–V13` do not drive hardware (`procedure` Ax.9), do not grade Wetware's lab (`self_verdict`), and do not attest the sensor. The asset is `(spec, condition) -> signed [lo, hi]`. It lives in `reactor`. See [`systems/probe-boundary.md`](systems/probe-boundary.md).

## Chain

- **CPU:** `Lean 4.35` + stdlib reference, zero floats, content-addressed delta cache, over pinned `M_t`.
- **GPU / TPU:** untrusted proposals. CPU kills drift before a shot.
- **ASIC / FPGA / ZK:** hash, SAT/SMT, NTT/MSM proofs over CPU traces.
- **Probes (3, pinned in `verifier.json`):** `ROBOTS` (`bounded_workspace_contact`), `ROCKETS` (`uncontained_high_energy_remote`), `REACTORS` (`contained_vessel_statistical`). Same membrane. No class is the judge.

## Core Primitive

Untrusted formalizers pay the expensive search (proposing specs and proofs). `verifier` runs cheap deterministic CPU checking over one git-versioned root:

```text
root(R) -> coherence(v_1..v_k) /\ realizable(C_mfg, grant_cap, trace) -> {verified | refuted | refusal_code}
```

- **Sieve:** kill drift and bound violations before a shot. A refusal is free.
- **Bind:** unmatched delta only, under pinned `M_t`. A receipt is not a warranty of the vial.
- **Outside the kernel:** sector adapters, HTTP `402`, and every probe. `ROBOTS` and `ROCKETS` stay upstream until `REACTORS` returns a trace a weight cannot invent.

## Repository Map

- `DISCLAIMER` — Single-line scope and liability boundary.
- `verifier.json` — Machine-readable kernel pins, hash/domain limits, closed refusal codes, and Stage-0 revenue-gate configuration (`K6`).
- `docs/follow-agent-contract.md` — Normative contract (`K1–K10`, objects, replay rules, delta billing, boundaries).
- `docs/read-repository.md` — Non-normative agent router and reading-order graph.
- `docs/pin-sources.md` — Pinned upstream repos (exact commit SHAs) and external references (`K7`).
- `skills/` — Three horizontal service modes (`gate-action.md`, `verify-artifact.md`, `cache-lemma.md`, `confirm-binding.md`).
- `systems/` — Economic, transport, and physical boundaries (`stage0-modal-402.md`, `constructor-reuse.md`, `consumer-underwriting.md`, `probe-boundary.md`).
- `ooc/verifier.og` — ObjectGraph index with SHA-256 checksum (`W8`).
- `ref/verifier.py` — Deterministic Python reference implementation (stdlib-only).
- `lean/` — Lean v4.35.0 executable kernel, theorem audit, and pinned Catalog membrane dependency.
- `vectors/cache-1/` — Golden verification, delta-reuse, drift, grant-attenuation, and refusal vectors.
- `scripts/lint_ownership.py` — Ownership/settlement term boundary linter for core specifications.
- `tests/` — SPECbase invariant tests (`test_specbase.py`) and deterministic kernel tests (`test_verifier.py`).
- `tests/test_parity.py` — Exact Python ↔ Lean result parity over every vector.

## Verification

```sh
python3 scripts/lint_ownership.py
python3 -m unittest discover -s tests -v
(cd lean && lake build && lake exe cache-audit ../vectors/cache-1/vectors.json)
VERIFIER_REQUIRE_LEAN=1 python3 -m unittest discover -s tests -v
```

Lean theorem-to-invariant mapping and audited axioms are in [`lean/AUDIT.md`](lean/AUDIT.md).
