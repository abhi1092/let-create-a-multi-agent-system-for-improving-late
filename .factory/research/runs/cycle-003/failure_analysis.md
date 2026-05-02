# Failure Analysis — Cycle 3 (7-Cycle Floor Analysis)

## Summary
- Current latency: **7 cycles** (target: 15 — already exceeded by 2.14x)
- Baseline: 71 cycles → 17 cycles (cycle-001) → 7 cycles (cycle-002)
- Total improvement from baseline: 90.1%
- Remaining optimization headroom: theoretical minimum ~1-3 cycles (fully pipelined, all rounds chained)
- Code: `bambu_aes_v3.c` with 44 scalar `uint32_t` round key parameters
- Config: VVD, 64 channels, speculative-sdc-scheduling, post-rescheduling

## What Was Eliminated in Prior Cycles
1. **Memory bandwidth bottleneck** (cycle-001): RESOLVED via 64 memory channels — all S-box lookups parallel
2. **KeyExpansion dependency chain** (cycle-002): ELIMINATED via scalar round key parameters — 0-cycle wire access
3. **Channel saturation confirmed**: 128ch = 64ch (no benefit from more channels)

## 7-Cycle Budget Analysis

With 7 FSM states and 9 control steps, Bambu is scheduling the entire AES-128 encryption (10 rounds + setup/output) into 7 clock cycles. This implies aggressive operation chaining across round boundaries.

### Per-Round Operations (current code structure)
Each round (1-9) performs:
1. **SubBytes**: 16 independent S-box lookups (`sbox[s[i]]`) — with 64 channels, all 16 can be parallel (~1 memory read cycle)
2. **ShiftRows**: Register permutation — pure combinational (0 extra cycles)
3. **MixColumns**: 4 column operations, each involving `xtime()` (shift + conditional XOR) and 3 XOR operations — combinational logic
4. **AddRoundKey**: 16 XOR with `RK_BYTE(rk_w[...], ...)` — since `rk_w[44]` is initialized from scalar params, Bambu may keep these in registers or treat as constants; byte extraction is combinational

### Critical Path per Round
The critical path within a single round is:
```
S-box memory read (1 cycle) → ShiftRows (wiring) → MixColumns (combinational) → AddRoundKey (XOR)
```
The S-box read dominates. ShiftRows, MixColumns, and AddRoundKey are combinational logic that can be chained after the memory read within the same cycle.

### How 7 Cycles Works (10 Rounds)
With speculative SDC scheduling, Bambu chains operations across round boundaries:
- Round N's AddRoundKey output feeds directly into Round N+1's SubBytes input
- The S-box memory address computation for round N+1 starts in the same cycle as round N's combinational tail
- Net effect: multiple rounds share clock cycles through operation chaining
- Approximate schedule: ~0.7 cycles per round average, with setup and output overlapped

### Remaining Bottleneck: ROUND_LOOP_SERIALIZATION
The fundamental bottleneck is that AES-128 has 10 rounds with data dependencies between them. Round N+1 cannot begin SubBytes until Round N completes AddRoundKey (or at least produces the state bytes that Round N+1 needs). This is an algorithmic constraint of AES itself.

## Failure Distribution

| Category | Description | Impact |
|----------|-------------|--------|
| ROUND_LOOP_SERIALIZATION | 10-round sequential dependency chain | 7 cycles (100% of latency) |
| SBOX_MEMORY_READ | Per-round S-box read latency (1 cycle per read) | Partially hidden by chaining |
| MIXCOLUMNS_COMBINATIONAL | xtime() + XOR chain adds to critical path | Minor — combinational delay |

## Optimization Opportunities

### Opportunity 1: T-Table Implementation — MEDIUM IMPACT (expected: 7 → 4-6 cycles)
**What**: Replace separate SubBytes+ShiftRows+MixColumns with T-table lookups. T-tables merge all three operations into four 256-entry 32-bit lookup tables (T0, T1, T2, T3). Each round becomes:
```c
e_j = T0[s[4j]] ^ T1[s[4j+5 mod 16]] ^ T2[s[4j+10 mod 16]] ^ T3[s[4j+15 mod 16]] ^ rk[j]
```
Each column computes in 4 lookups + 4 XORs instead of 4 sbox lookups + byte permutations + xtime + XORs.

**Why it might help**: T-tables reduce the number of sequential operations per round. Instead of SubBytes→ShiftRows→MixColumns (3 sequential steps, even if individually fast), T-tables do a single lookup per byte position. This shortens the combinational critical path, allowing Bambu to chain more aggressively across rounds. With 64 channels, all 16 T-table lookups per round can be parallel.

**Risk**: T-tables are 4×256×4 = 4096 bytes. With 64 channels, Bambu will distribute across BRAMs. Area may increase. Also, the final round (no MixColumns) needs separate handling (use the original sbox for the last round).

### Opportunity 2: Full Loop Unroll — HIGH IMPACT (expected: 7 → 2-4 cycles)
**What**: Fully unroll the 10-round loop (9 normal + 1 final). With scalar round keys already on wires and no KeyExpansion, the unrolled code is purely combinational logic + S-box lookups. Bambu can then schedule all operations globally rather than being constrained by loop overhead.

**Why it might help**: The round loop introduces FSM overhead (loop counter, branch, back-edge). Unrolling eliminates this. More importantly, Bambu's speculative scheduler can find cross-round chaining opportunities that are invisible within a loop. With 64 channels available, Bambu can potentially schedule S-box reads for multiple rounds in the same cycle by using different memory ports.

**CRITICAL NOTE**: Previous manual unrolling (cycle-001, instance 3) REGRESSED to 133 cycles — but that was WITH KeyExpansion (10 rounds × 16 sbox + 10 key rounds × 4 sbox = 200 sbox lookups). Now with scalar round keys, unrolled code has only 10 × 16 = 160 sbox lookups (no key expansion lookups). The resource pressure is lower. Also, the previous attempt used macro-expanded code in a different code structure — Bambu's handling may differ with the current v3 architecture.

**Risk**: Resource pressure. Even 160 S-box lookups unrolled may overwhelm Bambu's scheduler if it tries to instantiate separate BRAM ports for each. May need to limit unrolling depth (e.g., unroll 2x or 5x instead of full 10x).

### Opportunity 3: Combined T-Table + Full Unroll — HIGH IMPACT (expected: 7 → 1-3 cycles)
**What**: T-tables for the operation merging + full unrolling for global scheduling. This is the maximum optimization — all round operations become table lookups with no loop overhead.

**Why it might help**: Combines the benefits of both. T-tables reduce per-round critical path, unrolling removes loop overhead, and Bambu can globally schedule all 160 T-table lookups (or 128 for T0-T3 + 16 for final sbox) across 64 memory channels.

**Risk**: Highest area cost. 4 T-tables + original sbox = 4KB + 256B of lookup data. Unrolled code expands to ~10× the function size. May hit Bambu scheduler limits.

### Opportunity 4: 32-bit Word-Oriented State — LOW IMPACT (expected: 7 → 5-7 cycles)
**What**: Use `uint32_t s[4]` instead of `uint8_t s[16]`. Pack each column into a 32-bit word.

**Why it might help**: Reduces array size (4 vs 16 elements), which reduces memory operations counted by Bambu's scheduler. ShiftRows becomes bit rotation. MixColumns operates on full words.

**Risk**: May not help much since Bambu likely already optimizes the byte array into registers. The real benefit comes when combined with T-tables.

### Opportunity 5: Scheduling Flags — LOW IMPACT (expected: 7 → 6-7 cycles)
**What**: Try additional Bambu flags: `--pipelining`, `--memory-ctrl-type=D00`, register allocation variants.

**Risk**: Previous flag-only experiments produced minimal or zero improvement. Low confidence.

## Recommended Strategy for Cycle-003

**Priority 1**: Full loop unrolling of the round loop in bambu_aes_v3.c. This is the highest-leverage change because:
- Eliminates the only remaining loop in the synthesis boundary
- With scalar round keys on wires, the unrolled code is purely S-box reads + combinational logic
- Bambu can schedule across all 10 rounds globally
- The prior unrolling failure had KeyExpansion as a confound — that's now eliminated
- Expected: 7 → 2-4 cycles

**Priority 2**: If unrolling alone doesn't achieve significant reduction, combine with T-tables to shorten the per-round critical path.

## Theoretical Minimum Latency

The theoretical minimum for AES-128 on this device with 64 memory channels:
- All 160 S-box reads (10 rounds × 16) can be served by 64 ports → ⌈160/64⌉ = 3 memory read cycles
- All combinational logic (ShiftRows, MixColumns, AddRoundKey) can be chained within read cycles
- Setup (plaintext load) can be overlapped
- Output write can be overlapped
- **Theoretical minimum: 3 cycles** (limited by S-box memory bandwidth)

With T-tables (16 T-table reads per round for 9 rounds + 16 sbox for final = 160 total):
- Same calculation: ⌈160/64⌉ = 3 memory read cycles
- **T-table minimum also 3 cycles** (but with shorter combinational critical path per cycle)

With full unroll + T-tables + aggressive scheduling:
- If Bambu can schedule reads across rounds on different ports: potentially 3 cycles
- If round-to-round dependencies prevent cross-round scheduling: 10 cycles (1 per round)
- Realistic target: **4-5 cycles** with good scheduling
