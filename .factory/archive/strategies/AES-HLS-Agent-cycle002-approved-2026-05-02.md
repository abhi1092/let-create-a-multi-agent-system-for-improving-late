---
tags:
  - factory
  - strategy
  - AES-HLS-Agent
date: 2026-05-02
source: factory-archivist
cycle: cycle-002
status: CEO-APPROVED
---

# Strategy: AES-HLS-Agent Cycle-002 — CEO Approved Plan (2026-05-02)

## Decision
CEO approved H1 + H2 as a **single combined experiment**. Code changes (H1) are the primary lever; scheduling flags (H2) are included from the start as low-risk additions.

## Context
- Current latency: **17 cycles** (baseline: 71, improvement: 76.1%)
- Target: **15 cycles** (gap: 2 cycles / 11.8%)
- Dominant bottleneck: **KeyExpansion data dependency chain** (~10 of 17 cycles, 59%)
- Memory bottlenecks fully resolved (VVD + 64ch, 128ch = no improvement)
- Prior pre-computed key attempt FAILED: `rk[176]` array param → Bambu treated as external memory → regressed to 53 cycles

## H1: Pre-computed Round Keys via 44 Scalar uint32_t Parameters

**Category:** FIX | **Priority:** HIGH

Eliminate KeyExpansion entirely by passing all 44 round key words as individual `uint32_t` scalar parameters. Bambu maps scalar params to wire-level ports (0-cycle access).

### Interface
```c
void aes_encrypt_scalar_rk(
    uint8_t plaintext[16],
    uint32_t rk0,  uint32_t rk1,  uint32_t rk2,  uint32_t rk3,   // round key 0
    uint32_t rk4,  uint32_t rk5,  uint32_t rk6,  uint32_t rk7,   // round key 1
    ...  // 44 total uint32_t params (11 round keys x 4 words each)
    uint32_t rk40, uint32_t rk41, uint32_t rk42, uint32_t rk43,  // round key 10
    uint8_t ciphertext[16]
)
```

### Critical Constraints
- **44 individual scalars, NOT an array** — array params map to external memory (proven failure: 53 cycles)
- **NOT `ap_uint<128>`** — unsupported by Bambu; use `uint32_t`
- Replace `rk[round * 16 + i]` with byte extraction: `(rkN >> (byte_offset * 8)) & 0xFF`
- Keep `sbox[256]` as local static const (proven to work with 64 channels)
- Keep round loop structure intact (Bambu's loop-based hardware reuse is efficient)
- Copy proven round body from `bambu_aes128.c` (SubBytes, ShiftRows, MixColumns, AddRoundKey)

### Mutable Surfaces
- `hls/bambu_aes_v3.c` (new variant)
- `hls/bambu_tb.c` (testbench pre-expands key, passes 44 args)
- `scripts/run_bambu.sh` (new top function)

### Expected Impact
latency_cycles: **17 → 6-8** (eliminates ~10 KeyExpansion cycles)

## H2: Speculative SDC Scheduling Flags (Combined with H1)

**Category:** EXPLOIT | **Priority:** MEDIUM (applied simultaneously with H1)

### Bambu Flags Added
```bash
--speculative-sdc-scheduling    # ILP-based shorter schedules
--post-rescheduling             # re-optimize after initial scheduling
--memory-ctrl-type=D00          # zero-delay memory controller
```

### Rationale
With KeyExpansion eliminated, remaining ~7 cycles are round loop + setup/output. SDC scheduling targets minor control flow (loop counter, final-round branch). Zero-delay memory controller may shave residual plaintext/ciphertext access latency.

### Expected Impact
latency_cycles: **6-8 → 5-7** (0-1 cycle improvement from flags on top of H1)

## Anti-Patterns (Do NOT Repeat)
- Array parameters for round keys (Bambu → external memory, 53-cycle regression)
- `ap_uint<128>` types (not available in Bambu)
- Manual loop unrolling (87% regression: 71 → 133 cycles)
- Compiler-flag-only approaches (BAMBU-PERFORMANCE-MP = zero improvement)
- More memory channels (128ch = 64ch, channel saturation confirmed)

## CEO Notes
- 44 uint32_t params are verbose but correct for ensuring wire-port mapping
- `plaintext[16]` and `ciphertext[16]` remain as array params (already in 17-cycle baseline)
- H2 flags included from the start since they are just 3 additional Bambu flags (low risk)
- Builder should verify scalar-to-wire mapping works in practice

## Expected Outcome
**latency_cycles: 17 → 6-8 cycles** (well below 15-cycle target)
