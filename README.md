# verifier

Deterministic CPU lock and audit kernel for **Wetware** — a hardware company building physical probes on the **`REACTORS`** vertical ([`wetwareorg/reactor`](https://github.com/wetwareorg/reactor)).

`"Does this artifact follow from pinned laws / replay its trace?" == CPU COMPILATION`

Live endpoint (lock & audit surface, not the product): `https://getwetware.xyz/` (`/checks`, `/checks/mcp`, `/checks/openapi.json`, `/checks/bot.txt`).

Read [`DISCLAIMER`](DISCLAIMER) first. On any conflict between files, [`docs/follow-agent-contract.md`](docs/follow-agent-contract.md) governs. Start navigation at [`docs/read-repository.md`](docs/read-repository.md) or traverse the machine index at [`ooc/verifier.og`](ooc/verifier.og).

## Physics & Business Role (`WET-189`)

- **Physics:** A closed computer cannot create a new empirical bit beyond its pinned model `M_t`. Physical reality is mined across **three symmetric probe classes** (`ROBOTS` human / bounded-workspace contact, `ROCKETS` superhuman / uncontained high-energy or remote, `REACTORS` subhuman / contained-vessel statistical) — together the technical fulfillment of a von Neumann probe. Each class crosses the same one-way deterministic membrane (`[lo, hi]` exact rationals, append-only trace, `<= 1 bit` verdict); kernel checks (`V1–V13`) never drive hardware (`procedure` Ax.9), never grade Wetware's own lab (`self_verdict`), and do not attest upstream sensors or calibration.
- **Business:** Wetware sells real physical runs and validated `[lo, hi]` data from vessels — starting with one `REACTORS` bench (water trace before culture; no fleet before a paid run). `verifier` is the open, horizontal CPU lock and audit layer; any probe vertical keeps separate books across the same public membrane (`systems/probe-boundary.md`).

## Computing Chain (`CPU -> Probes`)

- **CPU (`verifier`, the lock & judge):** Runs exact scalar compilation (`Lean 4.35` + stdlib Python reference, zero floats, content-addressed delta cache) over a pinned model `M_t`.
- **GPU / TPU (hypothesis miners):** Explore exponential search spaces and propose untrusted candidate specs/proofs; CPU kills contradictory or drifted proposals cheap before physical spend.
- **ASIC / FPGA / ZK (exact-primitive provers):** Accelerate hash, SAT/SMT, and NTT/MSM execution proofs over deterministic CPU traces.
- **Physical Probes (count 3, pinned in `verifier.json`):** `ROBOTS` (`bounded_workspace_contact`), `ROCKETS` (`uncontained_high_energy_remote`), and `REACTORS` (`contained_vessel_statistical`, Wetware's beachhead vertical) spend real energy on matter and return quantized `[lo, hi]` surprise updates (`M_t -> M_{t+1}`). See [`systems/probe-boundary.md`](systems/probe-boundary.md).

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
