# Strategist Agent Output

- **timestamp:** 2026-05-02T21:23:12Z
- **exit_code:** 0

---

Strategy written to `.factory/strategy/current.md` with 2 hypotheses:

**H1 (FIX, high priority):** Pre-computed round keys via 44 individual `uint32_t` scalar parameters in a new `bambu_aes_v3.c` variant. Eliminates the entire KeyExpansion dependency chain (~10 of 17 cycles). Scalar params map to wire ports (0-cycle access), avoiding the failed array-parameter approach that regressed to 53 cycles. Expected: 17 → 6-8 cycles.

**H2 (EXPLOIT, medium priority):** Layer speculative SDC scheduling + zero-delay memory controller flags on top of H1 to squeeze 0-1 additional cycles from the round loop. Low-risk flag addition. Expected: 6-8 → 5-7 cycles.
