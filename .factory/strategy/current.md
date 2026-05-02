## Research Strategy — Cycle 2 — 2026-05-02

### Observations
- Current latency: **17 cycles** (target: 15, baseline: 71, improvement: 76.1%)
- Gap to target: 2 cycles (11.8%)
- Dominant bottleneck: **KeyExpansion data dependency chain** (~10 of 17 cycles, 59%)
- All memory-bound bottlenecks RESOLVED by VVD + 64-channel configuration
- 128 channels produced zero improvement over 64 — confirms data-dependency floor, not memory bandwidth
- Prior pre-computed key attempt (array parameter via `aes_encrypt_prekey` in `bambu_aes_enc_only.c`) REGRESSED to 53 cycles — Bambu treated `rk[176]` array parameter as external memory with 2+ cycle access latency per read
- Researcher confirmed: Bambu maps scalar parameters to wire-level ports (0-cycle access), array/pointer parameters to external memory interfaces
- CEO directive: use individual scalar `uint32_t` parameters for round keys, NOT `ap_uint<128>` (unsupported by Bambu)

### Pattern
The optimization curve has hit a data-dependency wall. Memory optimizations are exhausted (channel saturation confirmed). The remaining 10 KeyExpansion cycles are a true loop-carried dependency (RAW hazard) — no amount of memory bandwidth or scheduling flags can break it. The only path forward is to eliminate KeyExpansion from the synthesis boundary entirely by pre-computing round keys externally and passing them as direct scalar wire inputs.

### Anti-patterns to Avoid
- **Array parameters for round keys** — Bambu maps these to external memory (2+ cycle latency). The existing `bambu_aes_enc_only.c` with `rk[176]` demonstrates this failure (53 cycles, worse than the 17-cycle baseline with inline KeyExpansion).
- **`ap_uint<128>` types** — Not available in Bambu. Must use standard C scalar types (`uint32_t`, `uint64_t`).
- **Manual loop unrolling** — Caused 87% regression (71 → 133 cycles) due to resource pressure. Bambu's loop-based hardware reuse is more efficient.
- **Compiler-flag-only approaches** — BAMBU-PERFORMANCE-MP produced zero improvement. Bambu optimization is structural, not flag-driven.
- **More memory channels** — 128ch = 64ch. Channel saturation confirmed.

### Hypotheses

#### H1: Pre-computed round keys via 44 individual uint32_t scalar parameters
- **Category:** FIX
- **Failure mode:** DATA_DEPENDENCY_FLOOR (KeyExpansion serial chain, ~10 of 17 cycles)
- **Mutable surface:** `hls/bambu_aes_v3.c` (new variant), `hls/bambu_tb.c`, `scripts/run_bambu.sh`
- **What:** Create a new AES encrypt function (`aes_encrypt_scalar_rk`) that accepts all 44 round key words as individual `uint32_t` scalar parameters instead of computing KeyExpansion internally. Each AES-128 round key is 4 × `uint32_t` (128 bits), and there are 11 round keys (initial key + 10 rounds) = 44 parameters total. The testbench (`bambu_tb.c`) pre-expands the key using the standard KeyExpansion algorithm and passes each word as a separate argument. The `run_bambu.sh` script is updated to synthesize the new top function from the new source file.
  
  Concrete interface:
  ```c
  void aes_encrypt_scalar_rk(
      uint8_t plaintext[16],
      uint32_t rk0,  uint32_t rk1,  uint32_t rk2,  uint32_t rk3,   // round key 0 (initial)
      uint32_t rk4,  uint32_t rk5,  uint32_t rk6,  uint32_t rk7,   // round key 1
      uint32_t rk8,  uint32_t rk9,  uint32_t rk10, uint32_t rk11,  // round key 2
      uint32_t rk12, uint32_t rk13, uint32_t rk14, uint32_t rk15,  // round key 3
      uint32_t rk16, uint32_t rk17, uint32_t rk18, uint32_t rk19,  // round key 4
      uint32_t rk20, uint32_t rk21, uint32_t rk22, uint32_t rk23,  // round key 5
      uint32_t rk24, uint32_t rk25, uint32_t rk26, uint32_t rk27,  // round key 6
      uint32_t rk28, uint32_t rk29, uint32_t rk30, uint32_t rk31,  // round key 7
      uint32_t rk32, uint32_t rk33, uint32_t rk34, uint32_t rk35,  // round key 8
      uint32_t rk36, uint32_t rk37, uint32_t rk38, uint32_t rk39,  // round key 9
      uint32_t rk40, uint32_t rk41, uint32_t rk42, uint32_t rk43,  // round key 10 (final)
      uint8_t ciphertext[16]
  )
  ```
  
  Inside the function, AddRoundKey for each round extracts 4 bytes from the corresponding `uint32_t` parameter and XORs with state bytes. No `rk[]` array — all round key data arrives on wires at cycle 0.
  
  Key implementation details:
  1. Copy the round body (SubBytes, ShiftRows, MixColumns, AddRoundKey) from the proven `bambu_aes128.c` — this code is correct and produces 17 cycles
  2. Replace `rk[round * 16 + i]` array accesses with byte extraction from the scalar parameters: `(rkN >> (byte_offset * 8)) & 0xFF`
  3. Keep `sbox[256]` as a local static const array (Bambu maps this to internal BRAM — already proven to work with 64 channels)
  4. Keep the round loop structure intact (Bambu's loop-based hardware reuse is efficient)
  5. Testbench implements KeyExpansion and calls the new function with 44 individual `uint32_t` arguments
  
- **Why:** KeyExpansion's 40-iteration loop-carried dependency chain creates a ~10 cycle serial floor that cannot be pipelined, unrolled, or parallelized. It accounts for 59% of the current 17-cycle latency. By moving KeyExpansion outside the synthesis boundary, we eliminate this entire dependency chain. Scalar parameters map to direct wire ports in Bambu (0-cycle access), unlike the failed array-parameter approach (`bambu_aes_enc_only.c`, 53 cycles) where Bambu treated `rk[176]` as external memory. This is the standard interface for hardware AES accelerators — keys are expanded once and reused for millions of blocks.
- **Expected impact:** latency_cycles 17 → 6-8 (eliminates ~10 KeyExpansion cycles; remaining cycles are round loop ~5-6 + setup/output ~1-2, potentially reduced further since AddRoundKey now reads from wires instead of BRAM)
- **Priority:** high

#### H2: Pre-computed round keys + speculative SDC scheduling
- **Category:** EXPLOIT
- **Failure mode:** DATA_DEPENDENCY_FLOOR (residual round-loop scheduling after KeyExpansion elimination)
- **Mutable surface:** `scripts/run_bambu.sh` (flag addition on top of H1)
- **What:** After H1 eliminates KeyExpansion, add `--speculative-sdc-scheduling` and `--post-rescheduling` flags to the Bambu invocation. With KeyExpansion gone, the remaining ~7 cycles are the round loop + setup/output. SDC scheduling uses ILP-based optimization to find shorter schedules by speculating across basic blocks. The round loop has minor control flow (loop counter, final-round branch) that SDC scheduling may be able to overlap more aggressively. Also try `--memory-ctrl-type=D00` (zero-delay memory controller) to shave off any residual memory access latency on plaintext/ciphertext arrays.
  
  Updated Bambu invocation:
  ```bash
  $BAMBU bambu_aes_v3.c \
      --top-fname=aes_encrypt_scalar_rk \
      --device-name="$DEVICE" \
      --clock-period="$CLOCK" \
      --experimental-setup=VVD \
      --channels-number="$CHANNELS" \
      --speculative-sdc-scheduling \
      --post-rescheduling \
      --memory-ctrl-type=D00 \
      --extra-gcc-options="-I/tmp/bambu_include" \
      -v2
  ```
  
- **Why:** Researcher reports that speculative SDC scheduling "reduces execution time of control-dominated applications by 37%" (Lattuada & Ferrandi, ICCAD 2015). While AES is data-dominated, the round loop's control flow (loop counter comparison, final-round branching) is a minor scheduling target. With KeyExpansion eliminated, even a 1-cycle improvement in the round loop is meaningful (14% of remaining latency). The zero-delay memory controller may also help with plaintext/ciphertext access. This is a low-risk, low-effort flag change on top of H1's code changes.
- **Expected impact:** latency_cycles 6-8 → 5-7 (0-1 cycle improvement from scheduling flags, applied after H1's structural change)
- **Priority:** medium (depends on H1 results; only worth trying if H1 achieves 7+ cycles)
