## CEO Review: Builder — Cycle 003, Experiment #2 (H1: Full Loop Unrolling)

- **Verdict:** PROCEED
- **Rationale:** Implementation is correct, within scope, and precisely matches the hypothesis.
  - `bambu_aes_v4.c` (332 lines): All 10 AES rounds explicitly unrolled — 9 normal + 1 final (no MixColumns). No loops at all. `rk_w[44]` local array ELIMINATED — scalar params referenced directly via `RK_BYTE(rkN, byte)`. This is a critical improvement over v3 which packed scalars into a local array.
  - `run_bambu.sh`: Updated source file from v3 to v4. All synthesis flags preserved (VVD, 64ch, speculative-sdc, post-rescheduling).
  - `bambu_tb.c`: Unchanged (same function signature `aes_encrypt_scalar_rk`).

- **Fixed surface check:** PASS — no fixed surfaces modified (only new file + run_bambu.sh)
- **Correctness:** PASS — 5/5 NIST test vectors pass (verified by CEO via `gcc -std=c99 -O2`)
- **Scope:** Clean — 1 new file + 1 modified file, zero scope creep

- **Key design decisions verified:**
  1. No intermediate array — scalar params used directly: `RK_BYTE(rk4, 0)` not `RK_BYTE(rk_w[4], 0)` ✓
  2. Each round uses compile-time-constant param names (not computed indices) ✓
  3. Final round correctly omits MixColumns ✓
  4. Initial AddRoundKey uses rk0..rk3, rounds 1-9 use rk4..rk39, final uses rk40..rk43 ✓

- **Instructions for next step:** Synthesis required to measure actual latency_cycles. Bambu not available locally — synthesis must run on a machine with PandA-Bambu 2024.10.
