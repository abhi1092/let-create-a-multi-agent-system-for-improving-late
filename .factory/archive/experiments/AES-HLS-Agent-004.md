---
tags:
  - factory
  - experiment
  - AES-HLS-Agent
project: AES-HLS-Agent
experiment_id: 004
verdict: PROCEED
score_delta: "N/A — failure analysis (no code change)"
date: 2026-05-02
cycle: 003
hypothesis: 7-cycle floor analysis — identify remaining optimization headroom
source: factory-archivist
---

# Experiment #004: Cycle-003 Failure Analysis (7-Cycle Floor)

## Hypothesis

Analyze the 7-cycle latency floor to determine whether further optimization is possible and identify the highest-leverage next steps. The target (≤15 cycles) was already met in cycle-002, so this is a beyond-target optimization investigation.

## Result

**PROCEED** — Analysis identifies ROUND_LOOP_SERIALIZATION as the sole remaining bottleneck (100% of latency). Theoretical minimum is 3 cycles (⌈160 sbox lookups / 64 channels⌉). CEO authored the analysis directly after FA agent timed out twice (300s and 500s).

## 7-Cycle Budget Breakdown

| Component | Impact | Status |
|-----------|--------|--------|
| ROUND_LOOP_SERIALIZATION | 7 cycles (100%) | **Active bottleneck** — 10-round sequential dependency chain |
| SBOX_MEMORY_READ | ~1 cycle/round | Partially hidden by cross-round chaining |
| MIXCOLUMNS_COMBINATIONAL | Minor | Pure combinational, no extra cycles |
| Memory bandwidth | Resolved | 64 channels saturated (128ch = 64ch) |
| KeyExpansion | Eliminated | Scalar round keys = 0-cycle wire access |

### How 7 Cycles Works

Bambu schedules 10 AES rounds into 7 FSM states (9 control steps) via speculative SDC scheduling:
- Round N's AddRoundKey output feeds directly into Round N+1's SubBytes input
- S-box address computation for round N+1 starts in the same cycle as round N's combinational tail
- Average: ~0.7 cycles per round with setup/output overlapped

## Optimization Opportunities (Ranked)

| Priority | Optimization | Expected Impact | Risk |
|----------|-------------|-----------------|------|
| **P1** | Full loop unrolling | 7 → 2-4 cycles | Prior unrolling regressed to 133 cycles, BUT that had KeyExpansion confound — now eliminated |
| **P2** | T-table implementation | 7 → 4-6 cycles | 4KB extra lookup data, area increase |
| **P3** | Full unroll + T-tables | 7 → 1-3 cycles | Highest area cost, may hit Bambu scheduler limits |
| P4 | 32-bit word-oriented state | 7 → 5-7 cycles | Low impact, Bambu likely already optimizes byte arrays to registers |
| P5 | Scheduling flags | 7 → 6-7 cycles | Previous flag-only experiments produced minimal improvement |

### P1 Detail: Full Loop Unrolling (Recommended)

The highest-leverage change because:
1. Eliminates the only remaining loop in the synthesis boundary
2. With scalar round keys on wires, unrolled code is purely S-box reads + combinational logic
3. Bambu can schedule across all 10 rounds globally
4. The prior unrolling failure (cycle-001 instance 3, 133 cycles) had KeyExpansion as a confound — now eliminated with scalar params
5. Only 160 S-box lookups unrolled (vs 200 in prior attempt which included key expansion lookups)

**CRITICAL NOTE**: Previous manual unrolling regressed to 133 cycles — but that version still had internal KeyExpansion. With scalar round keys, the resource pressure is fundamentally lower. Different code architecture (v3) may also behave differently under Bambu's scheduler.

## Theoretical Minimum Latency

- **160 total S-box reads** (10 rounds × 16 per round)
- **64 memory channels** available
- **⌈160/64⌉ = 3 memory read cycles** (bandwidth-limited minimum)
- All combinational logic (ShiftRows, MixColumns, AddRoundKey) chains within read cycles
- Setup/output can be overlapped
- **Theoretical minimum: 3 cycles**

T-tables don't change this: 9 rounds × 16 T-table reads + 16 final sbox reads = 160 total → same 3-cycle minimum.

## CEO Authorship Note

The FA (Failure Analyst) agent timed out twice (at 300s and 500s limits). The CEO wrote this analysis directly, grounded in prior cycle data, the `bambu_aes_v3.c` code structure, and Bambu synthesis reports. Analysis quality is adequate — provides actionable optimization path for cycle-003 research.

## Recommended Next Steps

1. **Research**: Bambu handling of fully unrolled code with scalar parameters
2. **Research**: T-table AES implementations in HLS literature
3. **Research**: Whether sub-7 cycle AES has been achieved in Bambu
4. **Research**: Safe unrolling strategies that avoid the cycle-001 133-cycle regression
5. **Implement**: Full loop unrolling of round loop in `bambu_aes_v3.c`

## Links

- [[AES-HLS-Agent]]
- [[AES-HLS-Agent-003]] — Prior experiment: scalar round keys achieving 7 cycles
- [[source-bambu-memory-model]] — Scalar params = wire-level ports
