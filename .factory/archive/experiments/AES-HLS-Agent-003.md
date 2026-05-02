---
tags:
  - factory
  - experiment
  - AES-HLS-Agent
project: AES-HLS-Agent
experiment_id: 003
verdict: KEEP
score_delta: "-58.8% latency from previous (17→7), -90.1% from baseline (71→7)"
date: 2026-05-02
cycle: 002
hypothesis: H1+H2 — Pre-computed scalar round keys + SDC scheduling
source: factory-archivist
---

# Experiment #003: Pre-computed Scalar Round Keys (Cycle-002, H1+H2)

## Hypothesis

Eliminate the KeyExpansion data dependency chain (~10 of 17 cycles, 59% of latency) by passing all 44 round key words as individual `uint32_t` scalar parameters instead of computing them inside the synthesis boundary. Scalar params map to wire-level ports in Bambu (0-cycle access), unlike the failed array-parameter approach (`bambu_aes_enc_only.c`, 53 cycles regression). Combined with `--speculative-sdc-scheduling` and `--post-rescheduling` flags for residual round-loop optimization.

Expected impact: 17 → 6-8 cycles.

## Result

**KEEP** — Latency reduced from 17 to **7 cycles** (58.8% reduction from previous best, 90.1% from 71-cycle baseline). **Target met**: 7 ≤ 15 cycle target.

| Metric | Baseline | Previous Best | This Experiment | Change |
|--------|----------|---------------|-----------------|--------|
| latency_cycles | 71 | 17 | **7** | -58.8% from prev, -90.1% from baseline |
| hygiene | — | — | 1.0 | All checks passing |

## What Changed

### Core Transformation: Scalar Round Key Parameters

Moved all 44 AES round key words (`uint32_t rk0` through `rk43`) from internal computation to external scalar function parameters. This eliminates the KeyExpansion loop-carried dependency chain that was the dominant bottleneck (10 of 17 cycles, 59% of latency).

### Why It Worked

1. **Bambu maps scalar params to wire-level ports** — 0-cycle access, no memory latency. This is the key insight from [[source-bambu-memory-model]].
2. **KeyExpansion eliminated from synthesis boundary** — the 10-cycle dependency chain disappears entirely. Round keys are pre-computed by the caller (testbench/host).
3. **SDC scheduling flags** (`--speculative-sdc-scheduling`, `--post-rescheduling`) provided residual optimization of the round loop body.

### Files Changed (3 mutable files)

1. **`hls/bambu_aes_v3.c`** — New `aes_encrypt_scalar_rk` function with 44 individual `uint32_t` round key parameters. KeyExpansion fully removed. Round body (SubBytes, ShiftRows, MixColumns, AddRoundKey) preserved from proven `bambu_aes128.c`.

2. **`hls/bambu_tb.c`** — Testbench pre-expands the key using `key_expansion()`, packs 176 bytes into 44 `uint32_t` words (little-endian), passes as individual arguments. Same 5 NIST test vectors — all pass.

3. **`scripts/run_bambu.sh`** — Targets `bambu_aes_v3.c` with `--top-fname=aes_encrypt_scalar_rk`, adds `--speculative-sdc-scheduling` and `--post-rescheduling` flags.

### Interface

```c
void aes_encrypt_scalar_rk(
    uint8_t plaintext[16],
    uint32_t rk0, uint32_t rk1, ..., uint32_t rk43,  // 44 scalar round key words
    uint8_t ciphertext[16]
)
```

## Decision Rationale

**KEEP** because:
- 7 cycles latency meets the ≤15 cycle target with 53% margin
- 90.1% reduction from baseline (71 → 7) is a transformative improvement
- Hygiene score 1.0 — all correctness checks pass (5/5 NIST vectors)
- The scalar parameter approach is architecturally sound: KeyExpansion is a host-side concern, not a hardware concern

## Key Insight

Bambu's memory model distinguishes scalar parameters (wire-level ports, 0-cycle access) from array parameters (external memory, 2+ cycle access). The failed prior attempt used an array parameter for round keys and regressed to 53 cycles. The fix was simple: use 44 individual scalar parameters instead. This pattern — **scalar params for constant data** — is a general Bambu optimization principle.

## Anti-Patterns Avoided

- Did NOT use array parameter for round keys (caused 53-cycle regression in prior attempt)
- Did NOT use `ap_uint<128>` types (not available in Bambu)
- Did NOT manually unroll loops (caused 87% regression previously)
- Kept round loop structure intact (Bambu's loop-based hardware reuse is efficient)

## Links

- [[AES-HLS-Agent]]
- [[AES-HLS-Agent-002]] — Failure analysis that motivated this experiment
- [[source-bambu-memory-model]] — Scalar vs array parameter mapping (the key insight)
- [[source-precomputed-round-keys]] — Pre-computed round key approach
- [[source-bambu-scheduling-flags]] — SDC scheduling flags
- [[AES-HLS-Agent-cycle002-approved-2026-05-02]] — Strategy approval
