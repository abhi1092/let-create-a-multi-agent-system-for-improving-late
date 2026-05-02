# Research — Breaking the 17-Cycle KeyExpansion Bottleneck

## Context
- Current latency: **17 cycles** (down from 71, via VVD preset + 64 memory channels)
- Target: **15 cycles** (gap: 2 cycles, 11.8%)
- Bottleneck decomposition: KeyExpansion 10 cycles (59%), Round loop 5-6 cycles (29-35%), Setup/output 1-2 cycles (6-12%)
- Tool: PandA-Bambu 2024.10, xcu280-2Lfsvh2892-VVD, 300 MHz

---

## 1. Pre-Computed Round Keys (PRIMARY — Expected: 7-10 cycles)

### The Problem
KeyExpansion has a 40-iteration loop with a true loop-carried dependency: `rk[i*4] = rk[(i-4)*4] ^ temp`. Each iteration depends on the previous iteration's output. This creates a 10-cycle serial chain that cannot be pipelined or unrolled.

### The Solution
Move KeyExpansion outside the synthesis boundary. The top function accepts pre-expanded round keys instead of computing them.

### Critical Implementation Detail: Bambu Memory Model

**Why the prior attempt failed (53 cycles):** A separate function computed keys and passed them via an array. Bambu treats **pointer/array parameters to the top-level function** as external memory interfaces with 2+ cycle access latency (bus protocol overhead). The key array was mapped to external memory, adding latency worse than the original KeyExpansion.

**How Bambu maps parameters:**
- **Scalar parameters** (`ap_uint<128>`, `int`, etc.) → direct hardware ports, 0-cycle access
- **Array/pointer parameters** (`uint8_t rk[176]`) → external memory interface, 2+ cycle latency per access
- **Local arrays** (declared inside function body) → internal BRAM, 1-cycle access

Source: Bambu's memory architecture "builds a hierarchical data-path directly connected to a dual-port BRAM whenever a **local** aggregated data type is used... otherwise, the memories are interconnected to support dynamic resolution of addresses" ([Bambu documentation](https://panda.deib.polimi.it/?page_id=31)).

### Recommended Approach: Scalar Round Key Parameters

Pass each of the 11 round keys as a separate `ap_uint<128>` scalar parameter:

```c
void aes_encrypt_128(
    ap_uint<128> plaintext,
    ap_uint<128> rk0, ap_uint<128> rk1, ap_uint<128> rk2,
    ap_uint<128> rk3, ap_uint<128> rk4, ap_uint<128> rk5,
    ap_uint<128> rk6, ap_uint<128> rk7, ap_uint<128> rk8,
    ap_uint<128> rk9, ap_uint<128> rk10,
    ap_uint<128> &ciphertext
) {
#pragma HLS INTERFACE mode=ap_ctrl_hs port=return
#pragma HLS INTERFACE mode=ap_none port=plaintext
#pragma HLS INTERFACE mode=ap_none port=rk0
// ... ap_none for all rk ports
#pragma HLS INTERFACE mode=ap_vld port=ciphertext
    // Direct use: state ^= rk0, then rounds with rk1..rk10
}
```

**Why this works:**
- Each `ap_uint<128>` is a scalar → mapped to a 128-bit hardware port with `ap_none` interface
- Zero memory access latency — values arrive as wires, not memory reads
- Eliminates all 10 KeyExpansion cycles
- The testbench pre-computes round keys and provides them as direct inputs

**Trade-offs:**
- 11 extra 128-bit input ports (1,408 bits of I/O). Acceptable for a standalone accelerator.
- Testbench must compute KeyExpansion. This is a one-time cost per key, amortized over many blocks.
- Slight increase in routing resources for 11 wide ports.

### Alternative: Array Parameter with ALL_BRAM Policy

If scalar parameters are too verbose, try passing `uint8_t roundkeys[176]` with:
```
--memory-allocation-policy=ALL_BRAM --channels-type=MEM_ACC_NN --channels-number=64
```

This forces Bambu to allocate the array in on-chip BRAM. However, **this is risky** — Bambu may still treat top-level pointer parameters as external interfaces regardless of the memory policy. The scalar approach is safer.

### Expected Cycle Count

Without KeyExpansion (10 cycles eliminated):
- Round loop: 5-6 cycles (possibly lower with direct rk access)
- Setup/output: 1-2 cycles
- **Expected total: 6-8 cycles** (better than the 7-10 estimate, since scalar access removes memory read latency from AddRoundKey too)

---

## 2. T-Table AES (SECONDARY — Expected: 11-14 cycles)

### Concept
Merge SubBytes + ShiftRows + MixColumns into four 256-entry, 32-bit lookup tables (T0-T3). Each round becomes 16 table lookups + 12 XOR operations instead of separate SubBytes (16 S-box lookups), ShiftRows (byte permutation), and MixColumns (Galois field arithmetic).

The T-table for column j of round output is:
```
e_j = T0[a0,j] ^ T1[a1,j] ^ T2[a2,j] ^ T3[a3,j] ^ roundkey_j
```
where `a_i,j` are state bytes after ShiftRows indexing.

The final round (no MixColumns) uses a separate table or just the S-box directly.

Source: [AES Wikipedia — T-table optimization](https://en.wikipedia.org/wiki/Advanced_Encryption_Standard), [ResearchGate — T-box AES on Xilinx FPGA](https://www.researchgate.net/publication/284476482_Implementation_of_T-boxT-1-Box_Based_AES_Design_on_Latest_Xilinx_FPGA)

### FPGA Resource Cost

| Resource | Size | FPGA Mapping |
|----------|------|-------------|
| T0-T3 (4 tables) | 4 × 256 × 32-bit = 4 KB | 4 BRAMs (or 8 with duplication for dual-port) |
| Final round table | 256 × 8-bit = 256 B | 1 distributed RAM or shared BRAM |
| XOR logic | 12 × 32-bit XORs per round | Minimal LUTs |

With Bambu's `ALL_BRAM` policy, the T-tables would be local arrays mapped to internal BRAMs.

### Latency Analysis for FPGA

**Dual-port BRAM constraint:** Each BRAM allows 2 reads per cycle.

| Configuration | BRAMs | Reads/cycle | Cycles/round | Total (10 rounds) |
|---|---|---|---|---|
| 4 tables, no duplication | 4 | 8 | 2 | 20 + overhead |
| 4 tables, duplicated ×2 | 8 | 16 | 1 | 10 + overhead |
| 4 tables, duplicated ×4 | 16 | 32 | 1 (with margin) | 10 + overhead |

With 8 BRAMs (each table duplicated once): 16 lookups in 1 cycle per round → **10 rounds = 10 cycles + setup/output = ~12-14 cycles**.

With pre-computed keys AND T-tables: potentially **10-12 cycles**.

### Implementation Sketch

```c
// T-tables as local const arrays (→ internal BRAM in Bambu)
static const uint32_t Te0[256] = { /* ... */ };
static const uint32_t Te1[256] = { /* ... */ };
static const uint32_t Te2[256] = { /* ... */ };
static const uint32_t Te3[256] = { /* ... */ };

// One round = 4 column computations, each = 4 lookups + 3 XORs
uint32_t s0 = Te0[a0] ^ Te1[a5] ^ Te2[a10] ^ Te3[a15] ^ rk[0];
uint32_t s1 = Te0[a4] ^ Te1[a9] ^ Te2[a14] ^ Te3[a3]  ^ rk[1];
uint32_t s2 = Te0[a8] ^ Te1[a13] ^ Te2[a2] ^ Te3[a7]  ^ rk[2];
uint32_t s3 = Te0[a12] ^ Te1[a1] ^ Te2[a6] ^ Te3[a11] ^ rk[3];
```

### Trade-offs vs Pre-Computed Keys
- T-tables don't eliminate KeyExpansion — they optimize the round operations
- Can be **combined** with pre-computed keys for maximum benefit
- Adds 4-8 BRAMs (currently using 1 BRAM)
- More complex implementation — higher risk of bugs
- Side-channel vulnerability (cache-timing attacks) — not relevant for FPGA where access is fixed-time

### Recommendation
T-tables are a **secondary** optimization. Try pre-computed keys first (simpler, higher expected impact). If the gap isn't closed, add T-tables on top. The combination could reach 7-10 cycles.

---

## 3. Bambu Scheduling Flags

### Current Configuration
VVD preset with 64 memory channels. The VVD preset likely implies:
- `--experimental-setup=VVD` (custom Bambu setup)
- `--channels-type=MEM_ACC_NN --channels-number=64`
- `--memory-allocation-policy=ALL_BRAM`

### `--speculative-sdc-scheduling` (`-s`)

**What it does:** Replaces the default priority list-based scheduler with an ILP-based speculative SDC (System of Difference Constraints) scheduler. Allows code motion and speculation across basic blocks.

**Published result:** "Reduces execution time of control-dominated applications by 37% compared to a commercial tool without increasing area" ([Lattuada & Ferrandi, ICCAD 2015](https://panda.deib.polimi.it/?page_id=916)).

**Relevance to AES:** AES is primarily data-dominated (fixed operations on data), not control-dominated (few branches). The `if (i % 4 == 0)` in KeyExpansion is the only significant control flow. Speculative SDC may help marginally with the round loop control flow, but **unlikely to close a 2-cycle gap** on its own.

**Conservative mode:** `--panda-parameter=enable-conservative-sdc=1` for less aggressive speculation.

**Recommendation:** Worth trying, but expected impact is **0-1 cycles** for AES.

### `--pipelining` (`-p`)

**What it does:** Enables functional pipelining from the top function. Can target specific functions with initiation interval: `--pipelining=aes_encrypt_128=1`.

**Relevance:** Pipelining improves throughput (II) but doesn't reduce single-block latency. Since our target is latency (17→15 cycles), pipelining won't help directly. However, it might allow the scheduler to rearrange operations for better resource utilization.

**Recommendation:** Test `-p` but don't expect latency improvement. It's a throughput optimization.

### Register Allocation Options

Available: `WEIGHTED_TS` (default), `COLORING`, `WEIGHTED_COLORING`, `CHORDAL_COLORING`, `BIPARTITE_MATCHING`, `TTT_CLIQUE_COVERING`, `UNIQUE_BINDING`.

**Relevance:** Register allocation affects area and potentially critical path (timing), but has minimal impact on cycle count for a design that's bottlenecked by data dependencies, not resource conflicts.

**Recommendation:** Low priority. Try `COLORING` or `WEIGHTED_COLORING` if other approaches fall short.

### Other Potentially Useful Flags

| Flag | Effect | Expected Impact |
|------|--------|----------------|
| `--post-rescheduling` | Redistributes resources after initial scheduling | 0-1 cycles |
| `--memory-ctrl-type=D00` | Zero-delay memory controller | 0-1 cycles (if memory access is on critical path) |
| `--distram-threshold=1024` | Force more distributed RAM usage | May help if BRAM access is bottleneck |
| `--shared-input-registers` | Enhanced resource sharing | Marginal |

### Flag Combination to Test

```bash
bambu aes128.cpp --top-fname=aes_encrypt_128 \
  --experimental-setup=VVD \
  --channels-type=MEM_ACC_NN --channels-number=64 \
  --speculative-sdc-scheduling \
  --post-rescheduling \
  --memory-ctrl-type=D00
```

**Expected impact of flags alone: 0-1 cycles.** Scheduling flags cannot eliminate a true data dependency floor.

---

## 4. Combined Strategy Recommendation

### Priority Order

| Priority | Approach | Expected Cycles | Risk | Effort |
|----------|----------|----------------|------|--------|
| 1 | Pre-computed keys (11 scalar `ap_uint<128>`) | **6-8** | Low | Medium |
| 2 | Pre-computed keys + SDC scheduling | **6-7** | Low | Low (flag addition) |
| 3 | Pre-computed keys + T-tables | **5-7** | Medium | High |
| 4 | T-tables alone (no key change) | **11-14** | Medium | High |
| 5 | Scheduling flags alone | **16-17** | Low | Low |

### Recommended Execution Plan

**Step 1: Pre-computed scalar round keys** (highest ROI)
1. Modify `aes_encrypt_128` signature to accept 11 `ap_uint<128>` round keys
2. Remove KeyExpansion from the function body
3. Move `ap_uint128_to_bytes` for key into the round operations directly (operate on `ap_uint<128>` round keys with XOR, avoid byte conversion)
4. Update testbench to pre-compute and provide round keys
5. Synthesize with existing VVD+64ch configuration
6. If result is > 10 cycles, also try `--speculative-sdc-scheduling`

**Step 2 (if needed): T-tables on top of pre-computed keys**
1. Generate T0-T3 tables (can derive from existing S-box)
2. Replace SubBytes+ShiftRows+MixColumns with T-table lookups
3. Declare tables as `static const` local arrays (→ internal BRAM)
4. Synthesize and compare

### Key Insight: Operate on ap_uint<128> Directly

The current code converts `ap_uint<128>` → byte array → operates → converts back. With pre-computed keys, consider operating directly on `ap_uint<128>` using bit manipulation:
- `AddRoundKey`: `state ^= roundkey` (single XOR on 128-bit values)
- `SubBytes`: Extract bytes via `state.range()`, S-box lookup, pack back
- `ShiftRows`: Bit-level rotation within `ap_uint<128>`

This eliminates the byte conversion overhead and may save 1-2 cycles in setup/output.

---

## References

- [Bambu HLS Options](https://panda.deib.polimi.it/?page_id=916) — full flag reference
- [Bambu Memory Architecture](https://panda.deib.polimi.it/?page_id=31) — hierarchical BRAM allocation
- [PandA-Bambu GitHub](https://github.com/ferrandi/PandA-bambu) — source and examples
- [Lattuada & Ferrandi, ICCAD 2015](https://dl.acm.org/doi/10.1145/2840819.2840848) — Speculative SDC scheduling paper
- [AES T-table optimization (Wikipedia)](https://en.wikipedia.org/wiki/Advanced_Encryption_Standard)
- [T-box AES on Xilinx FPGA (ResearchGate)](https://www.researchgate.net/publication/284476482_Implementation_of_T-boxT-1-Box_Based_AES_Design_on_Latest_Xilinx_FPGA)
- [HLS AES-128/192/256 Optimization (ResearchGate)](https://www.researchgate.net/publication/336835049_High-Level_Synthesis_Optimization_of_AES-128192256_Encryption_Algorithms)
- [Xilinx Vitis AES Library](https://xilinx.github.io/Vitis_Libraries/security/2020.1/guide_L1/internals/aes.html)
- [BRAM-based AES-GCM (ePrint 2019/1380)](https://eprint.iacr.org/2019/1380.pdf)
- [Bambu DeepWiki](https://deepwiki.com/ferrandi/PandA-bambu) — memory and scheduling overview
