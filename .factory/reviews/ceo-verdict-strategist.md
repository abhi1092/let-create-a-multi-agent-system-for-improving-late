## CEO Review: Strategist — Cycle 002

- **Verdict:** PROCEED — PLAN APPROVED
- **Rationale:** Two hypotheses targeting the dominant KeyExpansion data dependency floor. H1 (pre-computed scalar round keys) is the primary intervention that directly eliminates the 10-cycle bottleneck. H2 (scheduling flags) is a low-risk additive optimization. Both are grounded in the failure analysis and research.

- **Surface constraint check:** 
  - H1 modifies: hls/bambu_aes_v3.c (new variant), hls/bambu_tb.c, scripts/run_bambu.sh — all mutable surfaces
  - H2 modifies: scripts/run_bambu.sh — mutable surface
  - No fixed surfaces touched

- **Leakage check:** PASS (risk: none)

- **Issues found:**
  - H1's 44 uint32_t parameters are verbose but correct for ensuring Bambu maps to wire ports. The Builder should verify this works in practice.
  - plaintext[16] and ciphertext[16] are still array params — these are already accounted for in the 17-cycle baseline so should not add latency.
  - H2 depends on H1's code changes. I will implement H1 first and include H2's flags from the start since they are just 3 additional Bambu flags (low risk). This makes them a single combined experiment.

- **Priority order:** H1+H2 combined as a single experiment. The code changes (H1) are the primary lever; the flags (H2) are included from the start as free additions.

- **Expected outcome:** latency_cycles 17 → 6-8 cycles (well below 15-cycle target)

PLAN APPROVED
