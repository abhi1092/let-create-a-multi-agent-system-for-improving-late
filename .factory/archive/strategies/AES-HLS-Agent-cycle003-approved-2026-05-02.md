---
tags:
  - factory
  - strategy
  - AES-HLS-Agent
date: 2026-05-02
cycle: "003"
verdict: APPROVED
source: factory-archivist
---

# Strategy: AES-HLS-Agent — Cycle-003 Approved — 2026-05-02

## CEO Verdict

**PLAN APPROVED** — Two well-scoped hypotheses targeting ROUND_LOOP_SERIALIZATION bottleneck. No surface constraint or leakage issues found.

## Context

- **Current latency**: 7 cycles (target 15, exceeded by 2.14x; baseline 71)
- **Trajectory**: 71 -> 17 (cycle-001, -76%) -> 7 (cycle-002, -59%) — total 90.1% reduction
- **Dominant bottleneck**: ROUND_LOOP_SERIALIZATION — 10 AES rounds scheduled into 7 FSM states via speculative SDC chaining (~1.43 rounds/cycle)
- **Theoretical minimum**: 3 cycles (ceil(160 sbox / 64 channels))
- **Code base**: `bambu_aes_v3.c` with 44 scalar `uint32_t` round key parameters (wire ports)

## H1: Full Source-Level Loop Unrolling (PRIMARY)

- **Category**: FIX
- **Target**: ROUND_LOOP_SERIALIZATION
- **Expected impact**: 7 -> 3-5 cycles
- **Priority**: HIGH

Create `bambu_aes_v4.c` with the round loop fully unrolled: 9 explicit normal-round blocks (SubBytes -> ShiftRows -> MixColumns -> AddRoundKey) + 1 final-round block (no MixColumns). Same 44-scalar-uint32_t round key interface. Each round block uses compile-time-constant round key indices directly via `RK_BYTE(rkN, byte)`. Eliminates `rk_w[44]` local array — the only remaining internal array besides `sbox[256]`.

**Why this works now (vs cycle-001 regression):** The prior unrolling attempt regressed to 133 cycles because KeyExpansion was inline, causing 200+ simultaneous BRAM requests. KeyExpansion is now fully eliminated via scalar round key params — only 160 S-box lookups remain. With 64 memory channels, Bambu can schedule S-box reads for multiple rounds in the same cycle.

**Mutable surfaces**: `hls/bambu_aes_v4.c` (new), `hls/bambu_tb.c`, `scripts/run_bambu.sh`

## H2: GCC `-funroll-loops` Flag (SECONDARY)

- **Category**: EXPLOIT
- **Target**: ROUND_LOOP_SERIALIZATION (same bottleneck, different approach)
- **Expected impact**: 7 -> 4-6 cycles
- **Priority**: MEDIUM (run only if H1 is kept, as comparison data point)

Add `-funroll-loops` to `--extra-gcc-options` in Bambu invocation for existing `bambu_aes_v3.c`. Zero source code changes — lets GCC's frontend unroll before Bambu's IR processing.

**Purpose**: Low-effort comparison. If GCC unrolling matches source-level, validates approach with less complexity. If it underperforms, confirms source-level control is necessary.

**Mutable surfaces**: `scripts/run_bambu.sh`

## Priority Order (CEO-directed)

1. H1 first (source-level unrolling)
2. H2 second (flag-only, conditional on H1 KEEP)

## Builder Instructions (from CEO)

1. Create `bambu_aes_v4.c` with 9 explicit round blocks + 1 final round block
2. Use `RK_BYTE(rkN, byte)` with actual scalar param names, NOT via intermediate array
3. Verify correctness via gcc + testbench before any synthesis
4. Update `run_bambu.sh` to synthesize from `v4.c`

## Anti-Patterns (Validated by Prior Cycles)

- Array round key params -> external memory (53 cycles regression)
- Manual unrolling WITH KeyExpansion -> 87% regression (71 -> 133 cycles)
- Compiler-flag-only approaches in isolation -> zero improvement
- More memory channels beyond 64 -> no benefit (saturation confirmed)

## Links

- [[AES-HLS-Agent]]
- [[AES-HLS-Agent-cycle003-failure-analysis-2026-05-02]]
- [[AES-HLS-Agent-cycle002-complete-2026-05-02]]
- [[source-loop-unrolling-analysis]]
- [[source-10cycle-pipelined-aes]]
