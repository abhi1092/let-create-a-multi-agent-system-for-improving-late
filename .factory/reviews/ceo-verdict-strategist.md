## CEO Review: Strategist — Cycle 003 (R2)

- **Verdict:** PROCEED — PLAN APPROVED
- **Rationale:** Two well-scoped hypotheses targeting the ROUND_LOOP_SERIALIZATION bottleneck. H1 (source-level unrolling) is the structural fix with highest expected impact (3-5 cycles). H2 (GCC flag) is a low-effort comparison. Both are within mutable surfaces. Anti-patterns from prior cycles are properly addressed.

- **Surface constraint check:** 
  - H1 modifies: hls/bambu_aes_v4.c (new file), hls/bambu_tb.c, scripts/run_bambu.sh — all mutable surfaces
  - H2 modifies: scripts/run_bambu.sh — mutable surface
  - No fixed surfaces touched

- **Leakage check:** PASS (risk: none — this is pure structural code optimization)

- **Issues found:** None. Strategy is clean and focused.

- **Priority order:** H1 first (source-level unrolling), H2 second (flag-only, conditional on H1 being kept)

- **Key improvement in H1 vs v3:** Eliminates `rk_w[44]` local array entirely, references scalar params directly via `RK_BYTE(rkN, byte)`. This removes the only remaining internal array besides `sbox[256]`.

- **Expected outcome:** latency_cycles 7 → 3-5 cycles (theoretical minimum 3)

- **Instructions for Builder:**
  - Create bambu_aes_v4.c with 9 explicit round blocks + 1 final round block
  - Use RK_BYTE(rkN, byte) with actual scalar param names, NOT via intermediate array
  - Verify correctness via gcc + testbench before any synthesis
  - Update run_bambu.sh to synthesize from v4.c

PLAN APPROVED
