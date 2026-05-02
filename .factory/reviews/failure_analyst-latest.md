# Failure_Analyst Agent Output

- **timestamp:** 2026-05-01T22:36:51Z
- **exit_code:** 0

---

Here is the summary for stdout:

---

## Failure Analysis — Cycle 2 Summary

**Result**: 17 cycles (target: 15, baseline: 71) — 76.1% reduction achieved, 2 cycles to target

### Failure Distribution
```
DATA_DEPENDENCY_FLOOR:       2 instances (20%) — the 17-cycle plateau
COMPILER_FLAGS_INEFFECTIVE:  1 instance (10%)
UNROLL_REGRESSION:           1 instance (10%) — manual unrolling → 133 cycles (WORSE)
CHANNEL_SATURATION:          1 instance (10%) — 128ch = same as 64ch
PARTIAL_IMPROVEMENT:         4 instances (40%)
UNOPTIMIZED_BASELINE:        1 instance (10%)
```

**Dominant bottleneck**: `DATA_DEPENDENCY_FLOOR` — confirmed by 64ch→128ch experiment producing zero improvement.

### Why 17 Cycles? — Critical Path Decomposition

| Component | Cycles | % of Total | Bottleneck Type |
|-----------|--------|------------|-----------------|
| **KeyExpansion** | **~10** | **59%** | Loop-carried data dependency (40 iterations, each reads prior output) |
| Round loop (9 rounds) | ~5-6 | 29-35% | Loop overhead + round ops |
| Setup + final + output | ~1-2 | 6-12% | Minimal |

**KeyExpansion is 59% of total latency.** It has a 40-iteration loop where each iteration depends on the previous iteration's output (`rk[(i-1)*4]`). This is an irreducible RAW dependency — no amount of memory bandwidth or parallelism can break it. The 64-channel memory eliminated all memory-bound bottlenecks (B1, B2, B4 from baseline), exposing B3 (KeyExpansion) as the new dominant floor.

### Bottleneck Shift (baseline → cycle-001)
- B1 Sequential rounds: **RESOLVED** (by 64 channels)
- B2 S-box memory: **RESOLVED** (by 64 channels)
- B3 KeyExpansion deps: **NOW DOMINANT** (was masked, now exposed)
- B4 MixColumns: **RESOLVED**
- B5 Byte conversion: **RESOLVED**

### Recommended Interventions (ranked)

1. **Pre-computed round keys** (HIGH) — Change function interface to accept `roundkeys[176]` instead of computing inline. Eliminates ~10 cycles entirely. Expected: **17 → 7-10 cycles**. Risk: Previous attempt with separate function FAILED (53 cycles) because Bambu treated the key array as external memory. Must pass keys as parameter, not via separate function call.

2. **T-table implementation** (HIGH) — Replace SubBytes+MixColumns with four 256×32-bit T-tables. Reduces per-round operations. Expected: **17 → 11-14 cycles**. Risk: 4KB table area increase.

3. **32-bit word state** (MEDIUM) — Replace `uint8_t s[16]` with `uint32_t s[4]`. Fewer memory operations = fewer FSM states. Expected: **17 → 14-16 cycles**.

4. **Interleaved key expansion** (MEDIUM) — Compute round keys just-in-time, overlapping with round computation. Expected: **17 → 13-15 cycles**.

5. **Bambu scheduling flags** (LOW) — `--speculative-sdc-scheduling`, `--pipelining`. Expected: marginal, may be zero.

### Recommended Strategy for Cycle-002

**Primary**: Intervention 1 (pre-computed keys). If the function interface change is acceptable, this alone drops latency to ~7-10 cycles — well below the 15-cycle target. The critical lesson from cycle-001's failed attempt: pass keys as a *function parameter* (internal memory), NOT via a separate function writing to a shared array (external memory).

**Fallback**: If the interface cannot change, combine Interventions 2+4 (T-tables + interleaved key expansion) for an expected 11-14 cycles.

### New Failure Taxonomy Entries
- `COMPILER_FLAGS_INEFFECTIVE` — Bambu flags produce zero cycle change
- `UNROLL_REGRESSION` — Manual unrolling increases latency via resource pressure
- `CHANNEL_SATURATION` — More memory channels yield zero improvement at the dependency floor
- `DATA_DEPENDENCY_FLOOR` — Latency set by irreducible data dependencies
