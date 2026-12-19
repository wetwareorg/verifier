# verifier

Wetware **all-in verification** core (`FOCUS 1.0`): horizontal, domain-agnostic (`--WLOG`) deterministic CPU verification across the computing chain (`CPU -> GPU/TPU -> ASIC/FPGA/ZK -> Physics Miners`), with [`wetwareorg/reactor`](https://github.com/wetwareorg/reactor) as the companion physical reality miner behind a fail-closed membrane.

`"Does this artifact follow from pinned laws / replay its trace?" == CPU COMPILATION`

Live endpoint: `https://getwetware.xyz/` (`/checks`, `/checks/mcp`, `/checks/openapi.json`, `/checks/bot.txt`).

Read [`DISCLAIMER`](DISCLAIMER) first. On any conflict between files, [`docs/follow-agent-contract.md`](docs/follow-agent-contract.md) governs. Start navigation at [`docs/read-repository.md`](docs/read-repository.md) or traverse the machine index at [`ooc/verifier.og`](ooc/verifier.og).

## Computing Chain (`CPU -> Miners`)

- **CPU (`verifier`, the judge):** Runs exact scalar compilation (`Lean 4.35` + stdlib Python reference, zero floats, content-addressed delta cache) over a pinned model `M_t`.
- **GPU / TPU (hypothesis miners):** Explore exponential search spaces and propose untrusted candidate specs/proofs; CPU kills 99% of contradictory or drifted proposals cheap before downstream spend.
- **ASIC / FPGA / ZK (exact-primitive provers):** Accelerate hash, SAT/SMT, and NTT/MSM execution proofs over deterministic CPU traces.
- **Physics Miners (empirical probes, count 3):** `ROBOTS` (human scale), `ROCKETS` (superhuman scale), and `REACTORS` (subhuman scale) spend energy on matter behind a one-way membrane and return hardware-attested `[lo, hi]` plus `<= 1 bit` surprise updates (`M_t -> M_{t+1}`). Any flagship vertical, including [`wetwareorg/reactor`](https://github.com/wetwareorg/reactor), stays a ring-fenced supplier on that same membrane.

## Core Primitive

Untrusted formalizers pay the expensive search (proposing specs and proofs). `verifier` runs cheap deterministic CPU checking over one git-versioned root:

```text
root(R) -> coherence(v_1..v_k) /\ realizable(C_mfg, grant_cap, trace) -> {verified | refuted | refusal_code}
```

- **Ideation (falsification sieve):** Kill multi-view drift (`CAD/PCB/BOM`, `panel.csv/SPEC`, `.pro/.gcode`, cart/cap/ledger) and pinned law/cap/tolerance violations for pennies as paid `refuted` checks before IRL spend.
- **Handoff (consistency & binding):** Check unmatched content-hashed proof deltas (`FormalGen` reuse) and confirm cached verdicts still bind held artifacts under pinned model `M_t`.
- **Whole-economy horizontal core:** Sector adapters (pharma/bio, hardware, energy/aerospace, software/agents, consumer/travel, finance/insurance, science/publishing, legal/public) stay strictly outside the normative kernel.
- **Decoupled probes & metering:** Physical probes (`ROBOTS`, `ROCKETS`, `REACTORS`) remain separate upstream P&L suppliers across a one-way deterministic membrane (`procedure` Ax.6/9, `popper` §0 `self_verdict`); HTTP `402` metering lives strictly at the outer Stage-0 Modal envelope.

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
