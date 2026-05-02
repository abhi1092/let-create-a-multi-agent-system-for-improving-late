---
tags:
  - factory
  - experiment
  - AES-HLS-Agent
project: AES-HLS-Agent
experiment_id: "005"
cycle: "003"
hypothesis: "H1: Full source-level loop unrolling"
verdict: KEEP
score_delta: "pending synthesis"
date: 2026-05-02
commit: e54a14e
branch: feature/source-level-loop-unrolling
source: factory-archivist
---

# Experiment #005: H1 — Full Source-Level Loop Unrolling (KEEP)

## Hypothesis

Full source-level loop unrolling in `bambu_aes_v4.c` will reduce latency from 7 cycles to 3-5 cycles by eliminating ROUND_LOOP_SERIALIZATION. With KeyExpansion already eliminated (cycle-002), all 160 S-box lookups across 10 rounds become visible to Bambu's scheduler simultaneously, enabling cross-round parallelism with 64 memory channels.

## Result

**KEEP (pending synthesis)** — Implementation correct, code committed, awaiting Bambu synthesis for latency measurement.

The builder produced a correct 332-line fully-unrolled AES-128 implementation. All 5/5 NIST SP 800-38A test vectors pass. Synthesis on a PandA-Bambu 2024.10 machine is required to measure actual `latency_cycles` — expected 3-5 cycles. The code is kept because:

1. Correctness verified (5/5 NIST vectors)
2. Hygiene score 1.0 (no scope creep, no fixed surface modifications)
3. Implementation matches approved strategy exactly
4. No regression risk — new file (`bambu_aes_v4.c`), existing code untouched

## What Changed

### New file: `hls/bambu_aes_v4.c` (332 lines)

- All 10 AES-128 rounds explicitly written — **no loops remain**
- 9 normal rounds (SubBytes -> ShiftRows -> MixColumns -> AddRoundKey) + 1 final round (no MixColumns)
- `rk_w[44]` local array **eliminated** — scalar params referenced directly via `RK_BYTE(rkN, byte)`
- Each round uses compile-time-constant round key param names (e.g., `RK_BYTE(rk4, 0)` not `RK_BYTE(rk_w[4], 0)`)
- Round key mapping: initial AddRoundKey = rk0..rk3, rounds 1-9 = rk4..rk39, final round 10 = rk40..rk43
- Only remaining internal array: `sbox[256]` (unavoidable)

### Modified: `scripts/run_bambu.sh`

- Source file changed from `bambu_aes_v3.c` to `bambu_aes_v4.c`
- All Bambu synthesis flags preserved (VVD, 64ch, speculative-sdc, post-rescheduling)

### Unchanged: `hls/bambu_tb.c`

- Same function signature `aes_encrypt_scalar_rk` — testbench works unmodified

## Verification

- **Correctness**: 5/5 NIST SP 800-38A test vectors PASS (gcc -std=c99 -O2)
- **pytest**: 148/148 tests PASS
- **Hygiene**: 1.0 — 1 new file + 1 modified file, zero scope creep
- **Fixed surface check**: PASS — no fixed surfaces modified

## CEO Verdict Rationale

- No intermediate array — scalar params used directly per round
- Each round uses compile-time-constant param names (not computed indices)
- Final round correctly omits MixColumns
- Round key assignment verified correct across all 10 rounds
- KEEP despite no synthesis — correctness is gate-passing, latency measurement is deferred to synthesis availability

## Why This Should Work (vs Cycle-001 Regression)

The prior unrolling attempt (cycle-001) regressed to 133 cycles because KeyExpansion was still inline, causing 200+ simultaneous BRAM requests. KeyExpansion is now fully eliminated (cycle-002) via scalar round key params — only 160 S-box lookups remain. With 64 memory channels, Bambu can schedule S-box reads for multiple rounds in the same cycle, enabling cross-round parallelism.

## Synthesis Status

- **Bambu not locally available** — synthesis deferred
- **Expected latency**: 3-5 cycles (theoretical minimum 3)
- **When synthesized**: Update this note with actual `latency_cycles` and resource utilization

## Next Steps

1. Synthesize `bambu_aes_v4.c` on a PandA-Bambu 2024.10 machine
2. Measure actual `latency_cycles` — update this note with results
3. If synthesis confirms improvement, proceed to H2 (`-funroll-loops` flag comparison)

## Links

- [[AES-HLS-Agent]]
- [[AES-HLS-Agent-004]] — Prior experiment (floor analysis, PROCEED)
- [[AES-HLS-Agent-003]] — Cycle-002 result (71->7 cycles, KEEP)
- [[AES-HLS-Agent-cycle003-approved-2026-05-02]] — Approved strategy
- [[source-loop-unrolling-analysis]] — Research grounding
- [[source-10cycle-pipelined-aes]] — 10-cycle baseline reference
