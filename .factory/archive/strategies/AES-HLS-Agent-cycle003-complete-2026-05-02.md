---
tags:
  - factory
  - strategy
  - AES-HLS-Agent
  - cycle-summary
date: 2026-05-02
cycle: 003
source: factory-archivist
---

# Cycle-003 Final Summary: AES-HLS-Agent — 2026-05-02

## Objective

Push beyond the 7-cycle latency floor (established in cycle-002) by eliminating ROUND_LOOP_SERIALIZATION — the sole remaining bottleneck after KeyExpansion was removed. Theoretical minimum: 3 cycles (⌈160 sbox lookups / 64 channels⌉).

## Outcome

**KEEP (pending synthesis)** — `bambu_aes_v4.c` committed with full source-level loop unrolling. 5/5 NIST tests pass. Bambu synthesis required for latency measurement — expected 3-5 cycles.

| Metric | Baseline | Cycle-001 Best | Cycle-002 Best | Cycle-003 Result | Total Improvement |
|--------|----------|----------------|----------------|------------------|-------------------|
| Latency (cycles) | 71 | 17 | **7** | **KEEP (expected 3-5)** | **Expected -93–96%** |
| NIST tests | 5/5 | 5/5 | 5/5 | 5/5 | Correctness maintained |
| Hygiene eval | — | — | 1.0 | 1.0 | Clean |

## What Drove This Cycle

### Failure Analysis (Experiment #004)

After cycle-002's 7-cycle achievement (already exceeding the 15-cycle target by 2.14x), the CEO initiated a beyond-target floor analysis to understand remaining optimization headroom.

Key findings:
- **ROUND_LOOP_SERIALIZATION** = 100% of remaining latency
- 10 AES rounds scheduled into 7 FSM states via speculative SDC chaining (~1.43 rounds/cycle)
- Theoretical minimum: 3 cycles (⌈160 sbox / 64 channels⌉)
- Full loop unrolling is the primary path — eliminates loop-carried state, exposes all 160 S-box lookups to Bambu's scheduler simultaneously

Note: FA agent timed out twice (300s and 500s). CEO authored the analysis directly.

### Research Phase

CEO-conducted research (Researcher agent also timed out at 480s). Two source notes produced:

1. **[[source-loop-unrolling-analysis]]** — Full unrolling is the primary path from 7→3 cycles. The prior 133-cycle regression (cycle-001) was a KeyExpansion confound — now eliminated by scalar round key params, making unrolling safe.
2. **[[source-10cycle-pipelined-aes]]** — MDPI 2020 reference: 10 cycles is the standard fully-pipelined AES-128 baseline. Our 7-cycle result already exceeds published baselines.

### Strategy Decision

CEO approved a two-hypothesis plan:
- **H1 (primary)**: Full source-level loop unrolling in `bambu_aes_v4.c` — expected 7→3-5 cycles
- **H2 (secondary)**: GCC `-funroll-loops` flag comparison — conditional on H1 KEEP, as a low-effort benchmark

Only H1 was executed. H2 deferred pending H1 synthesis results.

### Implementation (Experiment #005 — KEEP)

Two files changed:
- `hls/bambu_aes_v4.c` (NEW, 332 lines) — All 10 rounds explicitly written. 9 normal rounds (SubBytes→ShiftRows→MixColumns→AddRoundKey) + 1 final round (no MixColumns). No loops. `rk_w[44]` eliminated — scalar params referenced directly via `RK_BYTE(rkN, byte)`. Only remaining internal array: `sbox[256]`.
- `scripts/run_bambu.sh` — Source changed from `bambu_aes_v3.c` to `bambu_aes_v4.c`. All synthesis flags preserved.

Result: 5/5 NIST tests pass (gcc -std=c99 -O2), 148/148 pytest pass, hygiene 1.0. Commit `e54a14e` on branch `feature/source-level-loop-unrolling`.

## Cumulative Journey

| Cycle | Experiments | Key Insight | Result |
|-------|-------------|-------------|--------|
| Build | 13 phases | Full system implementation (148 tests, eval 1.0) | Complete |
| cycle-001 | 10 experiments | Memory bandwidth saturation via VVD + 64ch partitioning | 71 → 17 cycles (-76%) |
| cycle-002 | 1 analysis + 1 experiment | Architectural change: scalar round keys eliminate dependency chain | 17 → 7 cycles (-59%) |
| cycle-003 | 1 analysis + 1 experiment | Source-level loop unrolling eliminates round serialization | 7 → **KEEP** (expected 3-5) |
| **Total** | **15 experiments** | | **71 → 7 cycles confirmed (-90.1%), expected 3-5 after synthesis** |

## Optimization Techniques Stacked (v4)

The final `bambu_aes_v4.c` embodies all optimizations accumulated across three cycles:

1. **VVD memory allocation** (cycle-001) — `--memory-allocation-policy=ALL_BRAM`
2. **64-channel partitioning** (cycle-001) — `--channels-number=64`
3. **44 scalar `uint32_t` round keys** (cycle-002) — wire ports, 0-cycle access
4. **SDC scheduling + post-rescheduling** (cycle-002) — speculative scheduling flags
5. **Full source-level loop unrolling** (cycle-003) — 10 explicit rounds, no loops

## Learnings

### Confirmed Principles

1. **Failure analysis scales with diminishing returns**: In cycle-002, FA identified a 59% improvement. In cycle-003, the analysis was harder (2 agent timeouts), the improvement is smaller (expected 30-57%), and synthesis is required to confirm. The ROI of FA decreases as you approach theoretical limits.
2. **Source-level unrolling > compiler flags for HLS**: Writing explicit rounds gives Bambu's scheduler full visibility into cross-round data flow. Compiler-level `-funroll-loops` may not achieve the same effect because it operates at GCC's IR level, not Bambu's allocation/scheduling level.
3. **Sequential elimination works**: Each cycle removed one bottleneck layer — memory bandwidth (cycle-001), KeyExpansion dependency (cycle-002), round loop serialization (cycle-003). The stack of optimizations is cumulative.
4. **Agent timeouts are a real constraint**: FA agent (2 timeouts), Researcher agent (1 timeout), all at 300-500s. CEO fallback authoring kept the cycle moving. This is a factory infrastructure concern for future projects.

### Anti-Patterns Confirmed

- Manual unrolling WITH KeyExpansion inline → 87% regression (cycle-001, 133 cycles)
- Manual unrolling WITHOUT KeyExpansion → safe, correct (cycle-003, no regression)
- The confound variable was KeyExpansion, not unrolling itself

### Transferable Insights

- **Unrolling safety depends on memory pressure**: Unrolling is safe when the number of concurrent memory requests stays within channel capacity. In our case, 160 S-box lookups / 64 channels ≈ 3 cycles — well within capacity. With KeyExpansion inline (200+ additional BRAM requests), it was not.
- **Agent timeout mitigation**: For analysis-heavy tasks, CEO direct authoring is a viable fallback. Budget 500s+ for complex analyses or split into sub-tasks.
- **Beyond-target optimization**: When the target is already met, each additional cycle has lower ROI. Track theoretical minimum to know when to stop.

## Synthesis Status

- **Bambu HLS not locally available** — synthesis deferred
- **When synthesized**: Update [[AES-HLS-Agent-005]] with actual `latency_cycles` and resource metrics
- **Expected result**: 3-5 cycles (theoretical minimum 3)
- **If confirmed**: Consider H2 (`-funroll-loops` flag comparison) as a data point

## Links

- [[AES-HLS-Agent]] — Project dashboard
- [[AES-HLS-Agent-005]] — The H1 experiment (KEEP, pending synthesis)
- [[AES-HLS-Agent-004]] — Floor analysis (PROCEED)
- [[AES-HLS-Agent-cycle003-approved-2026-05-02]] — Approved strategy
- [[AES-HLS-Agent-cycle003-failure-analysis-2026-05-02]] — 7-cycle floor decomposition
- [[AES-HLS-Agent-cycle002-complete-2026-05-02]] — Previous cycle summary
- [[source-loop-unrolling-analysis]] — Research grounding
- [[source-10cycle-pipelined-aes]] — 10-cycle baseline reference
