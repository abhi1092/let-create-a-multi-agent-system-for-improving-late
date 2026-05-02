---
tags:
  - factory
  - strategy
  - AES-HLS-Agent
  - cycle-summary
date: 2026-05-02
cycle: 002
source: factory-archivist
---

# Cycle-002 Final Summary: AES-HLS-Agent — 2026-05-02

## Objective

Break the 17-cycle latency floor established in cycle-001 by eliminating the KeyExpansion loop-carried dependency chain, which failure analysis identified as consuming 10 of 17 cycles (59% of total latency).

## Outcome

**TARGET MET** — 7 cycles latency achieved (target was <=15 cycles).

| Metric | Baseline | Cycle-001 Best | Cycle-002 Result | Total Improvement |
|--------|----------|----------------|------------------|-------------------|
| Latency (cycles) | 71 | 17 | **7** | **-90.1%** (10.1x speedup) |
| Frequency (MHz) | — | — | 437.93 | — |
| FFs | — | — | 1345 | — |
| Area (cells) | — | — | 24891 | — |
| NIST tests | 5/5 | 5/5 | 5/5 | Correctness maintained |

## What Drove This Cycle

### Failure Analysis (Experiment #002)

Cycle-001 hit a floor at 17 cycles despite exhaustive pragma sweeps (VVD, BRAM dual-port, 64-channel partitioning, loop permutations). The archivist-triggered failure analysis decomposed the 17-cycle budget:

- **KeyExpansion**: ~10 cycles (59%) — loop-carried dependency chain, fundamentally sequential
- **Round body**: ~7 cycles — SubBytes (4 BRAMs), ShiftRows/MixColumns/AddRoundKey (combinational)

The analysis concluded: no amount of pragma tuning can break a data dependency chain. The bottleneck required an architectural change.

### Research Phase

Four targeted source notes were produced:

1. **[[source-bambu-memory-model]]** — Critical insight: Bambu maps scalar params to wire-level ports (0 cycles), but array params to external memory interfaces (2+ cycles). This explained the prior 53-cycle regression when round keys were passed as an array.
2. **[[source-precomputed-round-keys]]** — Pre-computed round keys are the standard hardware AES interface. Host pre-expands, hardware receives as constants.
3. **[[source-ttable-aes]]** — T-table optimization (secondary hypothesis, not pursued this cycle). Expected 11-14 cycles.
4. **[[source-bambu-scheduling-flags]]** — SDC scheduling and post-rescheduling flags. Minor (0-1 cycle) impact but worth combining.

### Strategy Decision

CEO approved a two-hypothesis plan:
- **H1 (primary)**: 44 scalar `uint32_t` round key parameters — eliminates KeyExpansion entirely
- **H2 (secondary)**: SDC scheduling flags — residual round-loop optimization

Both hypotheses were applied in a single experiment (Experiment #003).

### Implementation (Experiment #003 — KEEP)

Three files changed:
- `hls/bambu_aes_v3.c` — New `aes_encrypt_scalar_rk()` with 44 individual scalar round key params
- `hls/bambu_tb.c` — Testbench pre-expands key, passes as 44 `uint32_t` args
- `scripts/run_bambu.sh` — Targets new function, adds `--speculative-sdc-scheduling` and `--post-rescheduling`

Result: 7 cycles, 437.93 MHz, 5/5 NIST tests pass. Commit `eb07f39`.

## Cumulative Journey

| Cycle | Experiments | Key Insight | Result |
|-------|-------------|-------------|--------|
| Build | 13 phases | Full system implementation (148 tests, eval 1.0) | Complete |
| cycle-001 | 10 experiments | Memory bandwidth saturation via VVD + 64ch partitioning | 71 → 17 cycles (-76%) |
| cycle-002 | 1 analysis + 1 experiment | Architectural change: scalar round keys eliminate dependency chain | 17 → 7 cycles (-59%) |
| **Total** | **12 experiments** | | **71 → 7 cycles (-90.1%, 10.1x)** |

## Learnings

### Confirmed Principles

1. **Failure analysis is high-ROI**: Spending one cycle on bottleneck decomposition before attempting fixes yielded a 59% improvement in one shot, vs. 10 experiments in cycle-001 for diminishing returns.
2. **Bambu memory model matters more than pragmas**: The single most impactful optimization was choosing scalar params over array params — a 7.5x difference (7 vs 53 cycles) for the same logical data.
3. **Data dependency chains are the hard wall**: Once memory bandwidth is saturated (cycle-001), the remaining latency is dominated by sequential data dependencies that no pragma can break.
4. **Pre-computed keys are standard practice**: This is not a hack — it's how hardware AES implementations work. The optimization aligns with established hardware design patterns.

### Anti-Patterns Documented

- Array parameters in Bambu cause external memory overhead (53-cycle regression)
- Manual loop unrolling in Bambu can cause 87% regression (no hardware reuse)
- Pragma-only optimization cannot break data dependency chains

### Transferable Insights

- **Scalar param pattern**: For any Bambu HLS design, prefer scalar parameters for data that doesn't need to be stored in memory. This is a general principle, not AES-specific.
- **Failure-first research**: When optimization plateaus, invest in understanding WHY before trying more of the same approach.
- **Architectural changes > parameter tuning**: When the bottleneck is structural (dependency chains, memory interfaces), only architectural changes can help.

## What's Next (if continued)

Potential further optimizations (diminishing returns expected):
- **T-table optimization**: Merge SubBytes+ShiftRows+MixColumns into 4 lookup tables. Could reduce round body from ~7 to ~3-4 cycles.
- **Full loop unrolling with Bambu-compatible structure**: Eliminate loop overhead entirely.
- **Pipeline the round loop**: II=1 pipelining for throughput (latency may not decrease but throughput increases).

Current 7-cycle result already exceeds the target by 53% margin. Further optimization is optional.

## Links

- [[AES-HLS-Agent]] — Project dashboard
- [[AES-HLS-Agent-003]] — The winning experiment
- [[AES-HLS-Agent-002]] — Failure analysis that motivated this cycle
- [[AES-HLS-Agent-cycle002-approved-2026-05-02]] — Strategy approval
- [[AES-HLS-Agent-cycle002-interventions-2026-05-01]] — Initial intervention plan
