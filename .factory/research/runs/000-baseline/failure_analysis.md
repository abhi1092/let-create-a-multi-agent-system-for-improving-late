# AES-128 HLS Failure Analysis — Baseline

## Synthesis Summary
- Tool: PandA-Bambu 2024.10
- Device: xcu280-2Lfsvh2892-VVD (UltraScale+)
- Clock: 3.33ns (300 MHz) — meets timing (303 MHz)
- **Latency: 71 cycles** (target: 15 cycles)
- Registers: 297 (lower bound: 81)
- Estimated area: 23,471

## Bottleneck Classification

### B1: Sequential Round Loop — LOOP_LATENCY — HIGH
- Current behavior: The main AES round loop (`for round = 1..9`) executes 9 iterations sequentially. Each iteration contains SubBytes(16 lookups) + ShiftRows + MixColumns(4 column ops) + AddRoundKey. With no pipeline or unroll pragmas, each round takes ~6-7 cycles, totaling ~56-63 cycles for the 9 rounds alone.
- Estimated cycle impact: ~56 cycles (largest contributor)
- Recommended fix: Fully UNROLL the round loop — AES has a fixed 10-round structure, so the loop trip count is known at compile time. Alternatively, PIPELINE with II=1 to overlap rounds.
- Files to modify: hls/bambu_aes128.c (or via directives)

### B2: SubBytes S-box Lookups — MEMORY_ACCESS — HIGH
- Current behavior: SubBytes performs 16 table lookups into a 256-byte S-box array. With a single-port BRAM (1 BRAM observed in baseline), only one lookup can happen per cycle. This serializes 16 lookups across 16 cycles per round.
- Estimated cycle impact: ~16 cycles per round × 10 rounds = ~160 potential cycles (partially hidden by scheduling)
- Recommended fix: ARRAY_PARTITION the S-box completely (256 bytes fits in LUTs as distributed ROM), enabling all 16 lookups to happen in parallel. Or use multiple BRAM ports.
- Files to modify: hls/bambu_aes128.c, hls/bambu_sbox.h

### B3: KeyExpansion — DATA_DEPENDENCY — MEDIUM
- Current behavior: KeyExpansion generates 176 bytes of round keys sequentially before encryption starts. The key expansion loop has 40 iterations (i=4..43) with data dependencies between consecutive iterations.
- Estimated cycle impact: ~10-15 cycles
- Recommended fix: Either pre-compute round keys (separate function call) or inline and allow the scheduler to overlap key generation with early rounds. For single-key scenarios, KeyExpansion can be pipelined.
- Files to modify: hls/bambu_aes128.c

### B4: MixColumns Column Operations — RESOURCE_CONTENTION — LOW
- Current behavior: MixColumns processes 4 columns sequentially (loop c=0..3). Each column does 4 xtime() calls and several XOR operations. The loop is small enough that unrolling should flatten it.
- Estimated cycle impact: ~4 cycles per round
- Recommended fix: UNROLL the MixColumns column loop (4 iterations, well-bounded).
- Files to modify: hls/bambu_aes128.c

### B5: Byte Conversion Overhead — DATA_DEPENDENCY — LOW
- Current behavior: Input/output conversion between plaintext/ciphertext arrays and internal state array requires 16 copy operations each (32 total). These are simple byte copies but add initialization latency.
- Estimated cycle impact: ~2-3 cycles
- Recommended fix: Minimal impact — will be absorbed when other optimizations are applied.
- Files to modify: hls/bambu_aes128.c

## Dominant Bottleneck
**B1 (Sequential Round Loop) + B2 (S-box memory access pattern)** are the dominant bottlenecks. The round loop iterates 9 times without pipelining or unrolling, and each iteration is further bottlenecked by serial S-box lookups through a single BRAM port.

## Optimization Priority Order
1. **UNROLL round loop** — collapse all 10 rounds into a single pipeline (highest impact: ~56 cycles saved)
2. **ARRAY_PARTITION S-box** — enable parallel S-box lookups (high impact: removes memory bottleneck)
3. **UNROLL inner loops** — SubBytes, MixColumns, AddRoundKey loops (medium impact)
4. **Optimize KeyExpansion** — separate or pipeline key generation (medium impact)
5. **PIPELINE the top function** — achieve II=1 for streaming encryption (throughput improvement)

## Estimated Achievable Latency
With full unrolling of the round loop and complete S-box partitioning, the AES-128 encryption should achieve **11-15 cycles** latency. The theoretical minimum is ~11 cycles (1 for initial AddRoundKey + 9 rounds × 1 cycle each + 1 for final round). Achieving the 15-cycle target is realistic with aggressive unrolling and array partitioning.
