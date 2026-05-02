## Research Strategy — Cycle 3 — 2026-05-02

### Observations
- Current latency: **7 cycles** (target: 15, exceeded by 2.14x; baseline: 71)
- Trajectory: 71 → 17 (cycle-001, -76%) → 7 (cycle-002, -59%) — total 90.1% reduction
- Code: `bambu_aes_v3.c` with 44 scalar `uint32_t` round key parameters (wire ports)
- Config: VVD, 64 channels, speculative-sdc-scheduling, post-rescheduling
- Device: xcu280-2Lfsvh2892-VVD, 3.33ns clock (437.93 MHz), 7 FSM states, 9 control steps
- Resources: 1345 FFs, 8 BRAMs, area 24891
- Dominant bottleneck: **ROUND_LOOP_SERIALIZATION** — 10 AES rounds with sequential data dependencies scheduled into 7 FSM states via speculative SDC chaining (~1.43 rounds/cycle average)
- Theoretical minimum: **3 cycles** (⌈160 S-box reads / 64 channels⌉ = 3 memory read cycles; all other operations are combinational)
- Our 7-cycle result already exceeds the standard 10-cycle fully-pipelined AES-128 from literature (MDPI 2020)
- Prior unrolling attempt (cycle-001) REGRESSED to 133 cycles — BUT that was WITH KeyExpansion inline (200+ S-box lookups). KeyExpansion is now eliminated via scalar params, leaving only 160 S-box lookups

### Prior Cycle Eliminations
1. **Memory bandwidth bottleneck** (cycle-001): RESOLVED — 64 channels, all S-box lookups parallel
2. **KeyExpansion dependency chain** (cycle-002): ELIMINATED — scalar round key wire ports, 0-cycle access
3. **Channel saturation** (cycle-002): Confirmed 128ch = 64ch, no benefit from more channels

### Anti-patterns to Avoid
- **Array parameters for round keys** — Bambu maps to external memory (53 cycles regression). ALREADY FIXED with scalar params.
- **Manual unrolling WITH KeyExpansion** — Caused 87% regression (71 → 133 cycles) due to 200+ simultaneous BRAM requests. KeyExpansion confound is now gone — only 160 S-box lookups remain.
- **Compiler-flag-only approaches in isolation** — Zero improvement from BAMBU-PERFORMANCE-MP in cycle-001. Flags are supplementary, not structural.
- **More memory channels** — 128ch = 64ch. Saturation confirmed.

### Hypotheses

#### H1: Full source-level loop unrolling of the AES round loop
- **Category:** FIX
- **Failure mode:** ROUND_LOOP_SERIALIZATION — round loop control flow (counter, branch, back-edge) constrains Bambu's global scheduling
- **Mutable surface:** `hls/bambu_aes_v4.c` (new file), `hls/bambu_tb.c`, `scripts/run_bambu.sh`
- **What:** Create `bambu_aes_v4.c` with the round loop fully unrolled: 9 explicit normal-round blocks (SubBytes→ShiftRows→MixColumns→AddRoundKey) + 1 final-round block (SubBytes→ShiftRows→AddRoundKey, no MixColumns). Keep the identical 44-scalar-`uint32_t` round key interface from v3. Each round block uses compile-time-constant round key indices (e.g., round 1 uses `rk4..rk7`, round 2 uses `rk8..rk11`, etc.) instead of `rk_w[round*4 + i/4]`. Eliminate the `rk_w[44]` local array — reference scalar parameters directly via `RK_BYTE(rkN, byte)`. Update `run_bambu.sh` to synthesize from `bambu_aes_v4.c`. Testbench unchanged (same function signature).

  Concrete structure:
  ```c
  void aes_encrypt_scalar_rk(uint8_t plaintext[16], uint32_t rk0..rk43, uint8_t ciphertext[16]) {
      // Initial AddRoundKey: s[i] = plaintext[i] ^ RK_BYTE(rk0..rk3, i%4)
      // Round 1: SubBytes → ShiftRows → MixColumns → AddRoundKey(rk4..rk7)
      // Round 2: SubBytes → ShiftRows → MixColumns → AddRoundKey(rk8..rk11)
      // ...
      // Round 9: SubBytes → ShiftRows → MixColumns → AddRoundKey(rk36..rk39)
      // Final:   SubBytes → ShiftRows → AddRoundKey(rk40..rk43) → ciphertext
  }
  ```

- **Why:** The round loop's FSM structure (counter increment, comparison, back-edge) creates scheduling barriers that prevent Bambu from globally scheduling S-box reads across non-adjacent rounds. With unrolling, Bambu sees a flat DAG of 160 S-box reads + combinational logic. With 64 memory channels, it can schedule S-box reads for multiple rounds in the same cycle using different ports. The v3 architecture already has round keys on wires — unrolling eliminates the ONLY remaining loop in the synthesis boundary. The cycle-001 unrolling failure (133 cycles) had KeyExpansion as a confound adding 40 extra S-box lookups and massive BRAM pressure — now fully eliminated. Eliminating the `rk_w[44]` local array (replaced by direct scalar references) removes the only remaining internal array besides `sbox[256]`, further simplifying Bambu's memory allocation.
- **Expected impact:** latency_cycles 7 → 3-5 (theoretical minimum 3 cycles from ⌈160/64⌉; realistic 3-5 accounting for combinational critical path delay and scheduler overhead)
- **Priority:** high

#### H2: GCC `-funroll-loops` flag on existing v3 code
- **Category:** EXPLOIT
- **Failure mode:** ROUND_LOOP_SERIALIZATION — same bottleneck, different approach
- **Mutable surface:** `scripts/run_bambu.sh`
- **What:** Add `-funroll-loops` to the `--extra-gcc-options` flag in the Bambu invocation for the existing `bambu_aes_v3.c` (not v4). This lets GCC's frontend unroll the round loop before Bambu's internal IR processing, requiring zero source code changes. Updated invocation:
  ```bash
  $BAMBU bambu_aes_v3.c \
      --top-fname=aes_encrypt_scalar_rk \
      --device-name="$DEVICE" \
      --clock-period="$CLOCK" \
      --experimental-setup=VVD \
      --channels-number="$CHANNELS" \
      --speculative-sdc-scheduling \
      --post-rescheduling \
      --extra-gcc-options="-I/tmp/bambu_include -funroll-loops" \
      -v2
  ```
- **Why:** This is a low-effort comparison point for H1. If GCC's frontend unrolling achieves similar results to source-level unrolling, it validates the approach with minimal code complexity. If it underperforms, it confirms that source-level control (H1) is necessary for optimal scheduling. The research report ranks this as the second-lowest effort approach (after flags alone) with expected 4-6 cycle result. CEO directive specifies this as secondary to H1.
- **Expected impact:** latency_cycles 7 → 4-6 (GCC may unroll less aggressively than source-level, or Bambu's IR may re-loop the code)
- **Priority:** medium (run only if H1 is kept, as a comparison data point)
