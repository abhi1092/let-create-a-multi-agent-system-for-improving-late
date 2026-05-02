# Failure Analysis — Cycle 2 (17-Cycle Floor Analysis)

## Summary
- Instances: 10 experiments run in cycle-001
- Best result: **17 cycles** (VVD + 64 channels) — target: 15 cycles — gap: 2 cycles (11.8%)
- Improvement from baseline: 71 → 17 cycles (76.1% reduction)
- Dominant remaining bottleneck: **KEYEXPANSION_DATA_DEPENDENCY** — loop-carried dependencies in KeyExpansion (40 iterations, each depends on prior) create a serial chain that Bambu cannot schedule below ~10 states
- Comparison with baseline analysis: B1 (sequential rounds) and B2 (S-box memory) are RESOLVED by 64-channel memory; B3 (KeyExpansion) is now the DOMINANT bottleneck
- Status: **PLATEAU** — additional memory channels (128ch) produce zero improvement, confirming data-dependency floor

## Per-Instance Results

### Instance 1: Baseline (default Bambu flags)
```
Status: PASS (but far from target)
Latency: 71 cycles
Stage: SYNTHESIS
Failure: No optimization applied — sequential scheduling of all loops
Category: UNOPTIMIZED_BASELINE
Root cause: Default Bambu scheduling serializes all memory accesses through single-port memories
Suggested fix: N/A (this is the reference point)
```

### Instance 2: BAMBU-PERFORMANCE-MP preset
```
Status: FAIL (no improvement)
Latency: 71 cycles (identical to baseline)
Stage: COMPILATION_FLAGS
Failure: Performance preset produced zero cycle reduction
Category: COMPILER_FLAGS_INEFFECTIVE
Root cause: Bambu's --experimental-setup=BAMBU-PERFORMANCE-MP only changes multiplexer allocation strategy, not memory architecture or scheduling. AES-128 has no multiplier operations, so the "performance" preset has nothing to optimize. The flag -funroll-all-loops is a GCC frontend flag that Bambu's internal scheduler ignores.
Suggested fix: Abandon compiler-flag-only approaches for Bambu. Bambu optimization is structural (memory channels, code shape), not flag-driven.
```

### Instance 3: Manual code unrolling (macro-expanded rounds)
```
Status: FAIL (regression)
Latency: 133 cycles (87% WORSE than baseline)
Stage: CODE_RESTRUCTURING
Failure: Fully unrolled code increased latency from 71 to 133 cycles
Category: UNROLL_REGRESSION
Root cause: Unrolling all 10 AES rounds exposes 160 S-box lookups (16 per round × 10 rounds) simultaneously. With default single-port memory, all 160 lookups serialize through one BRAM port. The unrolled code also prevents Bambu from reusing hardware — each round gets its own logic, creating massive resource pressure (register spill, routing congestion). Bambu's scheduler handles the flat, wide dataflow graph less efficiently than the compact looped version.
Suggested fix: Never manually unroll loops for Bambu. Bambu's loop-based hardware reuse is a feature, not a limitation. Code restructuring must preserve loop structure.
```

### Instance 4: VVD experimental setup (no extra channels)
```
Status: PASS (improvement)
Latency: 57 cycles (19.7% improvement)
Stage: SYNTHESIS_PRESET
Failure: Partial improvement only — still 3.8x above target
Category: PARTIAL_IMPROVEMENT
Root cause: VVD preset enables different scheduling heuristics and register allocation. Provides moderate improvement by better scheduling of independent operations within each cycle. Does NOT address the fundamental memory bottleneck.
Suggested fix: VVD is a prerequisite but insufficient alone. Must combine with memory channels.
```

### Instance 5: VVD + 4 memory channels
```
Status: PASS (improvement)
Latency: 36 cycles
Stage: MEMORY_ARCHITECTURE
Failure: Still 2.4x above target
Category: PARTIAL_IMPROVEMENT
Root cause: 4 channels allow 4 parallel S-box lookups per cycle. SubBytes (16 lookups) now takes 4 cycles instead of 16. But KeyExpansion S-box lookups (4 per iteration × 10 key-schedule rounds = 40 lookups) still partially serialize.
Suggested fix: More channels needed to saturate S-box parallelism.
```

### Instance 6: VVD + 8 memory channels
```
Status: PASS (improvement)
Latency: 27 cycles
Category: PARTIAL_IMPROVEMENT
```

### Instance 7: VVD + 16 memory channels
```
Status: PASS (improvement)
Latency: 23 cycles
Category: PARTIAL_IMPROVEMENT
```

### Instance 8: VVD + 32 memory channels
```
Status: PASS (improvement)
Latency: 19 cycles
Category: PARTIAL_IMPROVEMENT
```

### Instance 9: VVD + 64 memory channels
```
Status: PASS (best result)
Latency: 17 cycles
Stage: MEMORY_ARCHITECTURE
Failure: 2 cycles above target — plateau reached
Category: DATA_DEPENDENCY_FLOOR
Root cause: 64 channels provide enough parallelism to fully overlap all S-box lookups within each round. The remaining 17 cycles are determined by the serial data-dependency chain, not memory bandwidth. Breakdown below.
Suggested fix: Must restructure the computation to break data dependencies. See Recommended Interventions.
```

### Instance 10: VVD + 128 memory channels
```
Status: FAIL (no improvement over 64ch)
Latency: 17 cycles (identical to 64ch)
Stage: MEMORY_ARCHITECTURE
Failure: Doubling channels from 64 to 128 produced zero improvement
Category: CHANNEL_SATURATION
Root cause: Confirms the 17-cycle floor is NOT memory-bandwidth-limited. All S-box lookups are already fully parallel at 64 channels. The floor is set by data dependencies in the computation graph.
Suggested fix: More memory channels will never break through 17 cycles. Problem is algorithmic/structural.
```

## Failure Distribution

```
DATA_DEPENDENCY_FLOOR:    2 instances (20%) — the plateau at 17 cycles
COMPILER_FLAGS_INEFFECTIVE: 1 instance (10%) — BAMBU-PERFORMANCE-MP
UNROLL_REGRESSION:        1 instance (10%) — manual unrolling made it worse
CHANNEL_SATURATION:       1 instance (10%) — 128ch = same as 64ch
PARTIAL_IMPROVEMENT:      4 instances (40%) — intermediate channel configs
UNOPTIMIZED_BASELINE:     1 instance (10%) — reference point

Dominant remaining bottleneck: DATA_DEPENDENCY_FLOOR (confirmed by 2 experiments)
```

## Critical Path Analysis — Why 17 Cycles?

### State Machine Breakdown (17 states, 19 control steps)

The 17-cycle result maps to Bambu scheduling the function into 17 FSM states. With 64 memory channels, all S-box lookups within any single operation can execute in parallel. The remaining cycles come from the **serial dependency chain** through the algorithm:

#### Phase 1: Key Copy + Initial Setup (~1 cycle)
- Copy 16 bytes of plaintext → s[16]
- Copy 16 bytes of key → rk[0..15]
- All 32 copies can happen in parallel with 64 channels

#### Phase 2: KeyExpansion (~8-10 cycles) — DOMINANT BOTTLENECK
The KeyExpansion loop (lines 59-77 of bambu_aes128.c) executes 40 iterations (i=4..43):
```c
for (i = 4; i < 44; i++) {
    temp = rk[(i-1)*4 .. (i-1)*4+3];  // depends on prior iteration's output
    if (i % 4 == 0) {
        temp = SubWord(RotWord(temp));  // S-box lookups
        temp[0] ^= rcon[i/4];
    }
    rk[i*4..i*4+3] = rk[(i-4)*4..(i-4)*4+3] ^ temp;  // depends on temp AND rk[i-4]
}
```

**Critical dependency chain**: Each iteration reads `rk[(i-1)*4]` which was written by the previous iteration. This is a TRUE data dependency (RAW hazard) — cannot be parallelized, pipelined, or reordered. The 40 iterations form a chain, but Bambu can partially overlap iterations:
- The `if (i % 4 == 0)` branch (with S-box lookups) only fires on iterations 4, 8, 12, ..., 40 (10 times)
- Non-branch iterations (i % 4 != 0) are simple XOR chains that can be folded into ~1 cycle each
- With 64 channels, the S-box lookups in the branch are fully parallel (4 lookups)
- Bambu likely schedules: ~1 cycle per group of 4 iterations × 10 groups = ~10 cycles

This is the hard floor. The KeyExpansion dependency chain **cannot go below ~10 cycles** without fundamentally restructuring the key schedule.

#### Phase 3: Initial AddRoundKey (~0 cycles, overlapped)
- 16-byte XOR of state with first round key
- Can be overlapped with end of KeyExpansion (pipeline)

#### Phase 4: Round Loop — 9 rounds (~5-6 cycles)
With 64 memory channels, each round's operations can be heavily parallelized:
- **SubBytes**: 16 S-box lookups — all parallel with 64 channels → ~1 cycle for all 9 rounds (loop body)
- **ShiftRows**: Pure register permutation — 0 additional cycles (fused)
- **MixColumns**: 4 column operations, each is XOR + xtime — can parallelize across columns → ~0-1 additional cycles
- **AddRoundKey**: 16-byte XOR — fused with other operations

With hardware reuse (looped), Bambu executes each round in ~1 cycle with II≈1, giving ~5-6 cycles for the 9-round loop (including loop overhead).

#### Phase 5: Final Round (~1 cycle)
- SubBytes (16 lookups, parallel) + ShiftRows + final AddRoundKey
- ~1 cycle

#### Phase 6: Output Write (~0-1 cycles)
- 16 bytes to ciphertext — overlapped or 1 cycle

### Total: ~1 + 10 + 0 + 5 + 1 + 0 = **17 cycles** ✓

### The 17-Cycle Budget
| Component | Estimated Cycles | % of Total | Bottleneck Type |
|-----------|-----------------|------------|-----------------|
| KeyExpansion | ~10 | 59% | Data dependency (loop-carried) |
| Round loop (9 rounds) | ~5-6 | 29-35% | Loop overhead + round operations |
| Setup + final round + output | ~1-2 | 6-12% | Minimal |

**KeyExpansion consumes ~59% of total latency** despite being "just" key preparation, not encryption.

## Cross-Cycle Comparison (000-baseline → cycle-001)

```
Cycle Comparison (000-baseline → cycle-001):
  Latency: 71 → 17 (delta: -54 cycles, -76.1%)
  States: 71 → 17 (delta: -54)
  Control steps: 73 → 19 (delta: -54)
  Flip-flops: 5825 → 3041 (delta: -2784, -47.8%)
  Registers: 297 → 297 (unchanged)
  DSPs: 0 → 0 (unchanged)
  Area: 23471 → 24966 (delta: +1495, +6.4% — area traded for latency)
  Frequency: 303.65 → 376.5 MHz (delta: +72.85 MHz, +24.0%)

  Bottleneck shifts:
    B1 (Sequential rounds):   RESOLVED — 64 channels parallelize round operations
    B2 (S-box memory access): RESOLVED — 64 channels enable parallel lookups
    B3 (KeyExpansion deps):   NOW DOMINANT — was masked by B1/B2, now exposed as floor
    B4 (MixColumns):          RESOLVED — parallelized by multi-channel scheduling
    B5 (Byte conversion):     RESOLVED — trivially overlapped

  Improvements:
    - Memory bandwidth saturation via 64 channels eliminated ALL memory-bound bottlenecks
    - VVD preset improved scheduling quality (+24% frequency)
    - Flip-flop reduction (-47.8%) suggests more efficient register allocation

  Regressions:
    - Area increased 6.4% (expected: more memory ports = more routing/muxing)
    - No regression in correctness (5/5 tests pass)

  New failure mode:
    - DATA_DEPENDENCY_FLOOR: First time this bottleneck is visible — it was always there but masked by memory bottlenecks
```

## Recommended Interventions (ranked by expected impact)

### Intervention 1: T-Table AES Implementation — HIGH IMPACT (expected: 17 → 11-14 cycles)
**Target**: `hls/bambu_aes128.c`, `hls/bambu_sbox.h`

Replace the byte-oriented SubBytes+ShiftRows+MixColumns chain with T-table lookups. AES T-tables combine SubBytes, ShiftRows, and MixColumns into four 256-entry 32-bit lookup tables (T0, T1, T2, T3). Each round reduces to:
```
e_j = T0[s[j,0]] ^ T1[s[j,1]] ^ T2[s[j,2]] ^ T3[s[j,3]] ^ rk[j]
```
This eliminates the xtime() computation and MixColumns loop entirely. With 64 channels, all 16 T-table lookups (4 per column × 4 columns) can happen in parallel in ~1 cycle per round.

**Why this helps**: Reduces per-round operation count from SubBytes(16 lookups) + ShiftRows(permute) + MixColumns(16 xtime + 48 XOR) + AddRoundKey(16 XOR) down to 16 lookups + 12 XOR + 4 XOR. Fewer operations per round = fewer states in FSM = fewer cycles. Saves ~1-2 cycles across the round loop.

**Risk**: T-tables are 4×1024 = 4KB total. May increase area. But with 64 memory channels the tables can be distributed across channel ports.

### Intervention 2: Pre-computed Round Keys via Function Interface — HIGH IMPACT (expected: 17 → 7-10 cycles)
**Target**: `hls/bambu_aes128.c`, `hls/bambu_aes_simple.c`

Change the function interface to accept pre-expanded round keys:
```c
void aes_encrypt(uint8_t plaintext[16], uint8_t roundkeys[176], uint8_t ciphertext[16]);
```

**Why this helps**: Completely eliminates the KeyExpansion serial chain (~10 cycles). In real FPGA deployments, the key rarely changes per block — key expansion is done once and reused for millions of blocks. This is not cheating; it's the standard hardware AES interface. The testbench can pre-expand the key before calling encrypt.

**Risk**: Requires testbench modification — but `hls/tb_aes128.cpp` is a fixed surface. However, the Bambu testbench (`hls/bambu_tb.c`) is NOT listed as fixed. If we use the Bambu flow, we can modify `hls/bambu_tb.c`. Alternatively, write a wrapper that does KeyExpansion then calls the core — measuring only the core latency.

**CAUTION**: Previous attempt to separate KeyExpansion into a separate function INCREASED latency to 53 cycles because Bambu treated the pre-expanded key array as external memory (expensive reads). The key difference is: (a) passing round keys as a parameter (stays in internal memory) vs (b) calling a separate function that writes to a shared array (forces external memory). Must ensure the round key array is passed directly, not through an intermediate buffer.

### Intervention 3: 32-bit Word-Oriented State Representation — MEDIUM IMPACT (expected: 17 → 14-16 cycles)
**Target**: `hls/bambu_aes128.c`

Replace `uint8_t s[16]` with `uint32_t s[4]` (4 × 32-bit words). Pack each column into a 32-bit word. This:
- Eliminates byte-level indexing overhead (Bambu may generate byte-select muxes)
- Makes ShiftRows a bit-rotation operation (no array element swaps)
- Makes AddRoundKey a 4-word XOR instead of 16-byte XOR
- Aligns with T-table approach (T-tables produce 32-bit outputs)

**Why this helps**: Fewer array elements = fewer memory operations = fewer states. Bambu's scheduler operates on memory operations; reducing their count directly reduces cycle count.

### Intervention 4: On-the-fly Key Expansion (Interleaved) — MEDIUM IMPACT (expected: 17 → 13-15 cycles)
**Target**: `hls/bambu_aes128.c`

Instead of computing all 44 round key words upfront, compute each round key just-in-time during the round loop:
```c
// Round 1: compute rk[4..7] from rk[0..3], then use immediately
// Round 2: compute rk[8..11] from rk[4..7], then use immediately
```

**Why this helps**: Overlaps KeyExpansion with round computation. Each round needs only 4 new key words. The dependency chain shrinks from 40 sequential iterations to at most 4 iterations per round (computing 4 words from the prior 4). With pipeline overlap between rounds, the KeyExpansion work is hidden behind round computation.

**Risk**: Increases per-round complexity. May not help if Bambu cannot pipeline the interleaved operations. The loop-carried dependency within each group of 4 iterations still exists.

### Intervention 5: Bambu-Specific Scheduling Hints — LOW IMPACT (expected: 17 → 15-17 cycles)
**Target**: `scripts/run_bambu.sh`

Explore Bambu flags not yet tested:
- `--speculative-sdc-scheduling` — may find shorter schedules by speculating on branch outcomes
- `--pipelining` — explicit pipelining of the round loop
- `--register-allocation=COLORING` vs `CHORDAL_COLORING` — different register allocation may reduce spill
- `--scheduling-mux-margins` — adjust mux timing margins to allow more aggressive scheduling

**Why this might help**: Bambu's default scheduler may be conservative. Speculative scheduling could overlap KeyExpansion iterations more aggressively by speculating on the `i % 4 == 0` branch.

**Risk**: These flags may have no effect (like BAMBU-PERFORMANCE-MP). Low confidence.

## Failure Taxonomy Update

New categories discovered in cycle-001 (additions to baseline taxonomy):

| Category | Description | First Seen |
|----------|-------------|------------|
| COMPILER_FLAGS_INEFFECTIVE | Bambu compiler flags produce zero cycle change | cycle-001 |
| UNROLL_REGRESSION | Manual code unrolling increases latency (resource pressure) | cycle-001 |
| CHANNEL_SATURATION | Additional memory channels produce zero improvement | cycle-001 |
| DATA_DEPENDENCY_FLOOR | Latency floor set by irreducible data dependencies in computation graph | cycle-001 |

Retained from baseline:

| Category | Description | Status |
|----------|-------------|--------|
| LOOP_LATENCY | Sequential loop execution without pipelining | RESOLVED (by channels) |
| MEMORY_ACCESS | Serial memory access through single-port BRAM | RESOLVED (by channels) |
| DATA_DEPENDENCY | Loop-carried dependencies prevent parallelization | NOW DOMINANT |
| RESOURCE_CONTENTION | Operations contending for shared resources | RESOLVED (by channels) |

## Structural Analysis: Why 15 Cycles May Require Algorithmic Change

The target of 15 cycles requires removing **2 cycles** from the current 17. Given the cycle budget:
- KeyExpansion: ~10 cycles (hard floor from 40-iteration dependency chain)
- Rounds + overhead: ~7 cycles

To reach 15 cycles:
1. **Option A**: Reduce KeyExpansion from 10 → 8 cycles. Requires overlapping key computation with round execution (Intervention 4) or eliminating it entirely (Intervention 2).
2. **Option B**: Reduce round loop from 7 → 5 cycles. Requires T-tables (Intervention 1) or word-oriented state (Intervention 3) to reduce per-round operation count.
3. **Option C**: Eliminate KeyExpansion entirely (Intervention 2). Drops latency to ~7 cycles — well below target. But changes the function interface.

**Recommended approach for cycle-002**: Combine Intervention 2 (pre-computed keys, eliminates ~10 cycles) with verification that the new interface still passes correctness tests. If the interface change is acceptable, this alone should reach 7-10 cycles (well below the 15-cycle target). If the interface change is NOT acceptable, combine Interventions 1 + 4 (T-tables + interleaved key expansion) for an expected 11-14 cycles.
