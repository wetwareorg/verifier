# `probe-boundary` — one-way deterministic membrane to physical probes

`type: resource.system` · Epistemic, control, and P&L separation between physical probes and the CPU verifier.

## Specification

```json { type: notebook.cell }
{
  "id": "systems/probe-boundary.md",
  "type": "resource.system",
  "role": "enforce one-way epistemic, membrane, and P&L separation between upstream physical probes and the horizontal CPU verifier",
  "reads": ["docs/follow-agent-contract.md", "docs/pin-sources.md"],
  "writes": [],
  "must": [
    "keep ROBOTS, ROCKETS, and REACTORS as separate upstream P&L suppliers",
    "quantize raw analog observations into canonical [lo, hi] interval bounds before crossing the membrane",
    "forbid ACT from driving hardware (procedure Ax.9) and forbid self-verified lab runs (popper self_verdict)",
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

## Probe Classes

The membrane admits exactly three probe classes. Scale names the observation, not a preferred vendor.

| Class | Scale | Observation |
| --- | --- | --- |
| `ROBOTS` | human | bounded workspace readings |
| `ROCKETS` | superhuman | remote or orbital readings |
| `REACTORS` | subhuman | closed-loop vessel readings |
