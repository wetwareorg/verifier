# `probe-boundary` — one-way deterministic membrane to physical probes

`type: resource.system` · Epistemic, control, and P&L separation between physical probes and the CPU verifier.

## Specification

```json { type: notebook.cell }
{
  "id": "systems/probe-boundary.md",
  "type": "resource.system",
  "role": "enforce one-way epistemic, membrane, and P&L separation between upstream physical probes and the horizontal CPU verifier",
  "reads": ["docs/follow-agent-contract.md", "docs/pin-sources.md", "verifier.json"],
  "writes": [],
  "must": [
    "admit exactly three symmetric probe classes (ROBOTS, ROCKETS, REACTORS) pinned in verifier.json without vendor privilege",
    "keep ROBOTS, ROCKETS, and REACTORS as separate upstream P&L suppliers",
    "quantize raw analog observations into canonical [lo, hi] interval bounds before crossing the membrane",
    "forbid ACT from driving hardware (procedure Ax.9) and forbid self-verified lab runs (popper self_verdict)",
    "separate kernel checks (V1-V13) from upstream hardware attestation and sensor calibration",
    "gate any sister probe vertical to Stage 2+ as a ring-fenced entity over the same public membrane and 402 API"
  ],
  "check": ["V11"]
}
```

## Graph

- ← [../docs/read-repository.md](../docs/read-repository.md)
- ← [../docs/follow-agent-contract.md](../docs/follow-agent-contract.md)
- ← [../docs/pin-sources.md](../docs/pin-sources.md)

## Three Separation Boundaries

1. **Epistemic (`popper` §0, §2, Contraindications):** Probes operate in the data world, spending physical energy on non-replayable experiments to emit `<= 1 bit` empirical verdicts (`corroborated`, `refuted`, `inconclusive`). The CPU verifier operates in the formal world, checking consistency under pinned laws `M_t`. Probe surprises update `M_t -> M_{t+1}` over time.
2. **Membrane (`procedure` Ax.6, Ax.9):** Analog sensors are quantized at the hardware edge (FPGA/MCU) into canonical `[lo, hi]` bounds and append-only traces. `ACT` returns immutable `.pro` specifications only and never commands actuators (`hardware_actuation_forbidden`).
3. **Economic & Neutrality (`self_verdict`):** Physical capex and variable wear stay off CPU software margins. A neutral horizontal verifier allows any external robot, rocket, or reactor supplier to plug in without competitive conflict.

## Vertical Sequencing Rule

- **Stage 0–1:** Ship only the horizontal CPU verifier on metered Modal CPU (zero hardware capex, open to all third-party probes).
- **Stage 2+ (optional):** Any flagship probe vertical (e.g., a sister Thinking Reactor) operates as a separate legal entity and P&L purchasing checks over the exact same public membrane and outer `402` API as any third party.

## Probe Classes (`MCHU-103`: First Principles · Brute Fact · Abstraction)

The membrane admits **exactly three symmetric probe classes** pinned in `verifier.json`. Length scale is only a shorthand; the physical partition is **containment and degree-of-freedom coupling** relative to the operator, never a preferred vendor or vertical.

| Class | Scale | Physical Regime | Observation Crossing Membrane |
| --- | --- | --- | --- |
| `ROBOTS` | human | `bounded_workspace_contact` | quantized kinematics, force, and geometry bounds |
| `ROCKETS` | superhuman | `uncontained_high_energy_remote` | quantized flight, orbital, and wide-area telemetry bounds |
| `REACTORS` | subhuman | `contained_vessel_statistical` | quantized bulk vessel and assay bounds |

### 1. `ROBOTS` — Human Scale (`bounded_workspace_contact`)

- **First Principles:** Ideal geometry and rigid-body models in `M_t` omit burrs, friction, compliance, and gravity. A robot spends mechanical work on individually addressable degrees of freedom to test whether spatial or contact claims survive solid matter.
- **Brute Fact:** Servos, optical encoders, strain gauges, IMUs, LiDAR, and tactile arrays at `100 Hz-1 kHz` inside a bounded workspace. Failure modes are backlash, thermal drift, stick-slip friction, cable fatigue, and irreversible collisions.
- **Abstraction:** The external supplier runs closed-loop control; edge MCU/FPGA firmware quantizes sensor streams into canonical exact-rational `[lo, hi]` intervals and an append-only trace reducing to a `<= 1 bit` empirical verdict (`corroborated | refuted | inconclusive`) that updates `M_t -> M_{t+1}`.
- **Counterexamples (refused at membrane):** Emitting motor PWM or torque commands (`hardware_actuation_forbidden`), submitting IEEE-754 float readings (`bad_envelope`), or judging an internal rig (`origin_is_self_probe: true` -> `self_verdict`).

### 2. `ROCKETS` — Superhuman Scale (`uncontained_high_energy_remote`)

- **First Principles:** Atmospheres, vacuum, orbital mechanics, and megawatt thrust cannot be contained on a benchtop. Concentrated energy probes uncontained macro-scale regimes where small specification errors amplify catastrophically.
- **Brute Fact:** Cryogenic propellants, turbopumps, rad-hardened FPGAs, star trackers, RF/optical downlinks, balloons, sounding/orbital vehicles, and wide-area sensor grids. Failure modes are extreme `dE/dt`, light-time latency, cosmic-ray bit-flips, narrow bandwidth, and non-repeatable high-cost shots.
- **Abstraction:** Highest pre-spend CPU sieve leverage: multi-view coherence (`CAD + harness + BOM + flight-envelope`) and exact-rational bounds kill broken specs as cheap paid `refuted` verdicts before ignition. Post-flight edge hardware quantizes sparse telemetry bursts into canonical `[lo, hi]` bounds stamped with calibration digests and `<= 1 bit` empirical surprises updating `M_t -> M_{t+1}`.
- **Counterexamples (refused at membrane):** Flight-control actuation commands (`hardware_actuation_forbidden`), raw floating-point telemetry (`bad_envelope`), or unpinned aerodynamic/orbital laws (`unpinned_law`).

### 3. `REACTORS` — Subhuman Scale (`contained_vessel_statistical`)

- **First Principles:** Ensembles of `~10^20` thermally colliding molecules or cells cannot be individually addressed or simulated from first principles. A sealed vessel spends chemical, thermal, or optical energy so physical matter evaluates microscopic kinetics in parallel while exposing macroscopic boundary proxies.
- **Brute Fact:** Bioreactors, microfluidic chips, peristaltic pumps, PID heaters, photodiodes, pH/DO electrodes, sequencers, and mass spectrometers. Failure modes are mutation, contamination, optical fouling, evaporation, thermal runaway, and irreversible mixing.
- **Abstraction:** Vessel-local fail-closed safety interlocks live strictly outside `verifier`. Edge quantizers reduce continuous optical/thermal/assay streams into exact-rational `[lo, hi]` intervals bound to reagent-lot and calibration digests, emitting `<= 1 bit` empirical verdicts updating `M_t -> M_{t+1}`. Any flagship sister reactor stays a Stage-2+ ring-fenced entity with no kernel privilege.
- **Counterexamples (refused at membrane):** Pump or heater actuation commands (`hardware_actuation_forbidden`), raw float optical-density series (`bad_envelope`), or judging an affiliated vessel (`origin_is_self_probe: true` -> `self_verdict`).

## Kernel vs. Probe-Edge Epistemic Boundary

- **Enforced by `verifier` (`V1-V13`):** Canonical float-free JSON (`V1`), SHA-256 digest binding (`V2`), exact-rational `[lo, hi]` linear bounds (`V3`), and refusal of self-judged probes or hardware actuation (`V11`).
- **Upstream of the membrane (not checked by `V1-V13`):** Hardware key attestation (`HSM/TPM/PUF` signatures, local HMAC audit chains), sensor calibration accuracy, zero-bias drift, and unmodeled physical confounders. A miscalibrated probe that emits well-formed exact rationals can still pass `V1-V13`; empirical validity requires independent supplier replication and pinned calibration digests outside CPU compilation.
- **Scale invariance (`--WLOG`):** Once an external domain adapter and edge quantizer reduce a physical reading to canonical `[lo, hi]` rationals and a trace digest, `lean/Verifier/` and `ref/verifier.py` execute identically across `ROBOTS`, `ROCKETS`, and `REACTORS`.
