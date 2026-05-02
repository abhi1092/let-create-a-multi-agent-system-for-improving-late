# Research Mode — Cycle 003 Session Summary (2026-05-02)

## What was built
- **Experiment #2 (KEEP — pending synthesis):** Full source-level loop unrolling in `bambu_aes_v4.c`
  - All 10 AES-128 rounds explicitly unrolled (9 normal + 1 final, no MixColumns)
  - Eliminated `rk_w[44]` local array — scalar params referenced directly via `RK_BYTE(rkN, byte)`
  - No loops remain in the encryption function
  - 332 lines (vs 117 in v3)
  - Updated `run_bambu.sh` to use v4
  - Branch: `feature/source-level-loop-unrolling`, commit: `e54a14e`

## Correctness verification
- 5/5 NIST SP 800-38A test vectors PASS (gcc Bambu testbench)
- 5/5 NIST test vectors PASS (g++ Vitis testbench)
- 148/148 pytest tests PASS
- Hygiene eval: 1.0 (all dimensions clean)
- No fixed surfaces modified

## What's pending
- **Bambu HLS synthesis** — Required to measure actual latency_cycles. Not available locally.
  - Expected: 7 → 3-5 cycles (theoretical minimum 3 cycles from ⌈160 sbox reads / 64 channels⌉)
  - Run command: `bash scripts/run_bambu.sh` on a machine with PandA-Bambu 2024.10
- **H2 hypothesis** (conditional): `-funroll-loops` GCC flag comparison on v3 code

## Research target trajectory
| Cycle | Latency | Improvement | Optimization |
|-------|---------|-------------|-------------|
| Baseline | 71 | — | Default Bambu |
| Cycle-001 | 17 | -76.1% | VVD + 64 channels |
| Cycle-002 | 7 | -58.8% | Scalar round keys + SDC scheduling |
| Cycle-003 | pending | expected -43% to -57% | Full loop unrolling (this cycle) |

## Notes
- Target (15 cycles) was already exceeded in cycle-002 (7 cycles)
- This cycle pushes for theoretical minimum (3 cycles)
- Agent timeouts: Failure Analyst (2x), Researcher (1x) — analysis conducted by CEO directly
- No remote configured — no PRs created

## Verdict: KEEP (pending Bambu synthesis verification)
All correctness and hygiene gates pass. Latency measurement requires Bambu synthesis on a machine with the tool installed.
