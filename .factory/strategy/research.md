# Research — Breaking the 7-Cycle Round Loop Floor (Cycle 003)

## Context
- Current latency: **7 cycles** (down from 71 baseline → 17 → 7)
- Target: **15 cycles** — already exceeded by 2.14x
- Current code: `bambu_aes_v3.c` with 44 scalar `uint32_t` round key parameters
- Config: VVD, 64 channels, speculative-sdc-scheduling, post-rescheduling
- Device: xcu280-2Lfsvh2892-VVD, 3.33ns clock (437.93 MHz achieved)
- States: 7, Control steps: 9, FFs: 1345, BRAMs: 8, Area: 24891

## Key Context: 7 Cycles is Already Exceptional

Standard fully-pipelined AES-128 implementations achieve **10 cycles** (one per round). Our 7-cycle result means Bambu's speculative SDC scheduler is chaining operations across round boundaries — processing ~1.43 rounds per cycle on average. This is already sub-round-level performance.

Literature reference: "10 Clock-Periods Pipelined Implementation of AES-128" (MDPI 2020) — 10-cycle latency is considered the baseline for fully unrolled, outer-round-pipelined AES-128 designs.

---

## 1. Full Loop Unrolling (PRIMARY — Expected: 3-5 cycles)

### Rationale
The round loop in `bambu_aes_v3.c` (lines 84-105) iterates 9 times for normal rounds + 1 final round. Even with speculative SDC scheduling, the loop structure constrains Bambu's scheduler:
- Loop counter increment/compare adds control flow
- Back-edge creates a scheduling barrier
- Bambu cannot schedule S-box reads for round N+2 while round N is still in the loop body

### How to Implement
**Option A — Source-level unrolling**: Replace the `for (round = 1; round <= 9; round++)` loop with 9 explicit round blocks. Each block performs SubBytes→ShiftRows→MixColumns→AddRoundKey with compile-time-constant round key indices.

**Option B — Bambu pragma**: Add `#pragma HLS unroll` before the round loop (supported in recent Bambu versions).

**Option C — GCC flag**: Pass `-funroll-loops` via `--extra-gcc-options="-funroll-loops"` in the Bambu invocation.

### Why This Might Work Now (vs. 133-Cycle Regression)
The prior unrolling attempt (cycle-001) REGRESSED to 133 cycles because:
1. KeyExpansion was inline → unrolling exposed 200+ S-box lookups (160 data + 40 key)
2. Massive resource pressure from simultaneous BRAM port demand
3. Bambu's scheduler couldn't handle the flat, wide dataflow graph

Now with scalar round keys:
- KeyExpansion is eliminated → only 160 S-box lookups (10 rounds × 16)
- Round keys arrive on wires (0 BRAM ports needed for keys)
- With 64 memory channels, ⌈160/64⌉ = 3 memory cycles to serve all S-box reads
- All XOR/permutation/MixColumns operations are combinational

### Expected Result
Theoretical minimum: **3 cycles** (memory bandwidth limited by 160 reads / 64 ports)
Realistic target: **3-5 cycles** (scheduler overhead, combinational path delay)

### Risk Assessment
- **Medium risk**: Bambu may struggle with the large flat DAG (160 S-box reads + combinational logic). The scheduler might time out or produce a suboptimal schedule.
- **Mitigation**: Try source-level unrolling first (gives most control), fall back to pragma/flag if issues arise.
- **Area impact**: Moderate increase expected (replicated combinational logic for 10 rounds). With hardware reuse eliminated, area may increase 2-5x.

---

## 2. T-Table Implementation (SECONDARY — Expected: 5-7 cycles)

### Concept
T-tables merge SubBytes + ShiftRows + MixColumns into four 256-entry 32-bit lookup tables. Each round becomes 16 table lookups + 12 XOR operations instead of 16 S-box lookups + byte permutations + Galois field arithmetic.

### Why T-Tables Help at 7 Cycles
The current per-round operations include:
- SubBytes: 16 S-box reads (dominates cycle time)
- ShiftRows: register permutation (0 cycles but adds routing)
- MixColumns: `xtime()` + XOR chain (combinational but extends critical path)
- AddRoundKey: XOR (combinational)

T-tables collapse SubBytes+ShiftRows+MixColumns into a single lookup per byte position. This shortens the combinational critical path within each cycle, potentially allowing Bambu to chain MORE rounds per cycle.

### Memory Requirements
- T0-T3: 4 × 256 × 4 bytes = 4 KB → 4-8 BRAMs (depending on duplication)
- Final round: uses original S-box (no MixColumns) → 1 BRAM
- With 64 channels, each T-table can have up to 16 ports → all 16 lookups per round parallel

### Trade-off
- Increases BRAM usage from 8 to 12-16
- More complex implementation
- May not help if current bottleneck is already memory reads (not combinational delay)

---

## 3. Bambu Optimization Flags (TERTIARY — Expected: 6-7 cycles)

### `--pipelining` (`-p`)
Enables functional pipelining starting from the top function. Can specify initiation interval: `--pipelining=aes_encrypt_scalar_rk=1`.

From Bambu docs: this creates hardware pipeline stages that allow new inputs while previous computations are in-flight. While primarily a throughput optimization, it may cause Bambu to restructure the scheduling for better latency.

### `-funroll-loops` via GCC frontend
Pass through `--extra-gcc-options="-funroll-loops"` to let GCC's frontend unroll the round loop before Bambu's internal IR processing. This is lower-effort than source-level unrolling.

### `--memory-ctrl-type=D00`
Zero-delay memory controller. If any memory access latency is on the critical path, this removes it.

### Flag Combination to Test
```bash
$BAMBU bambu_aes_v3.c \
    --top-fname=aes_encrypt_scalar_rk \
    --device-name="$DEVICE" \
    --clock-period="$CLOCK" \
    --experimental-setup=VVD \
    --channels-number=64 \
    --speculative-sdc-scheduling \
    --post-rescheduling \
    --memory-ctrl-type=D00 \
    --extra-gcc-options="-I/tmp/bambu_include -funroll-loops" \
    -v2
```

---

## 4. Word-Oriented State (LOW PRIORITY — Expected: 6-7 cycles)

Replace `uint8_t s[16]` with `uint32_t s[4]`. Benefits:
- Reduces array size from 16 to 4 elements
- AddRoundKey becomes 4 × 32-bit XOR instead of 16 × 8-bit
- ShiftRows becomes bit-rotation
- Natural alignment with T-table outputs (32-bit words)

Low priority because Bambu likely already optimizes byte arrays into registers at 7 cycles.

---

## 5. Combined Strategy Recommendation

| Priority | Approach | Expected Cycles | Risk | Effort |
|----------|----------|----------------|------|--------|
| 1 | Full loop unroll (source-level) | **3-5** | Medium | Medium |
| 2 | GCC `-funroll-loops` flag | **4-6** | Low | Very Low |
| 3 | T-tables + unroll | **3-4** | High | High |
| 4 | `--pipelining` flag | **6-7** | Low | Very Low |
| 5 | Word-oriented state | **6-7** | Low | Medium |

### Recommended Plan
1. **Primary**: Source-level full unroll of the round loop in `bambu_aes_v3.c`. Create a new variant `bambu_aes_v4.c` with all 10 rounds explicitly written out. Keep the same scalar round key interface.
2. **If unroll alone doesn't reach 3-5 cycles**: Add T-tables on top of the unrolled code.
3. **Low-effort additionals**: Try `-funroll-loops` flag and `--pipelining` flag as separate experiments.

---

## References

- [Bambu HLS Options](https://panda.deib.polimi.it/?page_id=916)
- [Bambu Memory Architecture](https://panda.deib.polimi.it/?page_id=31)
- [10-Cycle Pipelined AES-128 (MDPI 2020)](https://www.mdpi.com/2079-9292/9/10/1665)
- [Fully Pipelined-Loop Unrolled AES (IEEE 2016)](https://ieeexplore.ieee.org/document/7807977)
- [HLS Loop Unrolling Impact (IEEE 2018)](https://ieeexplore.ieee.org/document/8326978)
- [Bambu DeepWiki](https://deepwiki.com/ferrandi/PandA-bambu)
- [AES T-table Optimization](https://en.wikipedia.org/wiki/Advanced_Encryption_Standard)
- [LuT-Based AES MixColumns (MDPI 2025)](https://www.mdpi.com/2079-9292/14/24/4912)
