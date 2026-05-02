---
tags:
  - factory
  - experiment
  - AES-HLS-Agent
  - failure-analysis
project: AES-HLS-Agent
experiment_id: 002
verdict: proceed
score_delta: null
date: 2026-05-01
source: factory-archivist
cycle: cycle-002
---

# Experiment #002: Failure Analysis — 17-Cycle Floor Decomposition

## Hypothesis
Analyze why the 17-cycle floor exists after cycle-001's 71-to-17 optimization (76% reduction), identify the dominant remaining bottleneck, and recommend interventions to reach the 15-cycle target.

## Result
**PROCEED** — CEO approved the analysis. The 17-cycle floor is fully explained by data dependencies in KeyExpansion. Clear intervention path identified.

## Critical Path Decomposition (17 cycles)

| Component | Cycles | % of Total | Bottleneck Type |
|-----------|--------|------------|-----------------|
| KeyExpansion | ~10 | 59% | Data dependency (loop-carried) |
| Round loop (9 rounds) | ~5-6 | 29-35% | Loop overhead + round ops |
| Setup + final round + output | ~1-2 | 6-12% | Minimal |

## Key Findings

### Dominant Bottleneck: DATA_DEPENDENCY_FLOOR
KeyExpansion has a 40-iteration loop where each iteration depends on the previous iteration's output (`rk[(i-1)*4]`). This is a TRUE data dependency (RAW hazard) — cannot be parallelized, pipelined, or reordered. Bambu schedules this as ~10 FSM states.

### Resolved Bottlenecks (from cycle-001)
- B1 (Sequential rounds): RESOLVED by 64 memory channels
- B2 (S-box memory access): RESOLVED by 64 channels
- B4 (MixColumns): RESOLVED by multi-channel scheduling
- B5 (Byte conversion): RESOLVED — trivially overlapped

### Channel Saturation Confirmed
64 channels → 17 cycles. 128 channels → 17 cycles (identical). More memory bandwidth cannot break this floor.

### Anti-Patterns Discovered
1. **COMPILER_FLAGS_INEFFECTIVE**: BAMBU-PERFORMANCE-MP produced zero improvement. Bambu optimization is structural (memory channels, code shape), not flag-driven.
2. **UNROLL_REGRESSION**: Manual loop unrolling INCREASED latency from 71 to 133 cycles (87% worse). Exposing 160 S-box lookups simultaneously serializes through single-port memory. Never manually unroll for Bambu.
3. **CHANNEL_SATURATION**: Doubling channels past the dependency floor produces zero improvement.

## Recommended Interventions (CEO-approved priority)

1. **Pre-computed round keys via function parameter** (PRIMARY) — Expected 7-10 cycles. Eliminates KeyExpansion entirely. Standard hardware AES interface. CAUTION: keys must be function parameter (internal memory), NOT separate function output (external memory) — prior attempt with separate function hit 53 cycles.
2. **T-table AES implementation** (SECONDARY) — Expected 11-14 cycles. Combines SubBytes+ShiftRows+MixColumns into 4 lookup tables. 4KB area cost.

## Critical Lesson
> Pre-computed round keys must be a **direct function parameter** (stays in internal memory), not written by a separate function (forces external memory reads). This distinction caused a 53-cycle regression in a prior attempt.

## Cycle-001 Summary (10 experiments)
| Config | Latency | Category |
|--------|---------|----------|
| Baseline (no opt) | 71 | UNOPTIMIZED_BASELINE |
| BAMBU-PERFORMANCE-MP | 71 | COMPILER_FLAGS_INEFFECTIVE |
| Manual unroll | 133 | UNROLL_REGRESSION |
| VVD preset | 57 | PARTIAL_IMPROVEMENT |
| VVD + 4ch | 36 | PARTIAL_IMPROVEMENT |
| VVD + 8ch | 27 | PARTIAL_IMPROVEMENT |
| VVD + 16ch | 23 | PARTIAL_IMPROVEMENT |
| VVD + 32ch | 19 | PARTIAL_IMPROVEMENT |
| VVD + 64ch | 17 | DATA_DEPENDENCY_FLOOR |
| VVD + 128ch | 17 | CHANNEL_SATURATION |

## Links
- [[AES-HLS-Agent]]
- [[AES-HLS-Agent-001]]
