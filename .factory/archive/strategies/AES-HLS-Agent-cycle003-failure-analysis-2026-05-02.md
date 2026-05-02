---
tags:
  - factory
  - strategy
  - AES-HLS-Agent
date: 2026-05-02
cycle: 003
source: factory-archivist
---

# Strategy: AES-HLS-Agent — Cycle-003 Failure Analysis

## Context

Cycle-002 achieved 7 cycles latency (90.1% reduction from 71-cycle baseline, target ≤15 met). Cycle-003 investigates whether further optimization below 7 cycles is feasible.

## Dominant Bottleneck

**ROUND_LOOP_SERIALIZATION** — The 10-round AES sequential dependency chain accounts for 100% of the 7-cycle latency. All prior bottlenecks (memory bandwidth, KeyExpansion) have been fully eliminated.

## Strategy Decision

**Priority 1: Full loop unrolling** of the AES round loop in `bambu_aes_v3.c`.

### Rationale
- Eliminates loop overhead (FSM states, counter, branch, back-edge)
- Enables Bambu's scheduler to find cross-round chaining opportunities invisible within a loop body
- With 64 channels, Bambu can schedule S-box reads for multiple rounds in the same cycle using different memory ports
- Prior unrolling regression (133 cycles) was confounded by KeyExpansion — now eliminated via scalar params

### Expected Outcome
- 7 → 2-4 cycles (conservative estimate)
- Theoretical minimum: 3 cycles (⌈160 sbox lookups / 64 channels⌉)

### Fallback
If unrolling alone doesn't achieve significant reduction, combine with T-table implementation to shorten per-round critical path. Expected: 7 → 1-3 cycles with combined approach.

## Research Directives for Cycle-003

1. Bambu handling of fully unrolled code with scalar parameters
2. T-table AES implementations in HLS
3. Whether sub-7 cycle AES has been achieved in Bambu
4. Safe unrolling strategies avoiding the cycle-001 regression pattern

## CEO Note

FA agent timed out 2× — analysis authored directly by CEO. Verdict: PROCEED with full loop unrolling as primary strategy.
