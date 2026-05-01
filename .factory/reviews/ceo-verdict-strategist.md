## CEO Review: Strategy (Research Mode — Cycle 1)
- **Verdict:** PROCEED — PLAN APPROVED
- **Rationale:** Two hypotheses in priority order. H1 (compiler flags) is low-effort with clear expected impact. H2 (manual unroll + S-box duplication) targets the dominant bottleneck with high expected impact. Both stay within mutable surfaces and are grounded in the failure analysis.
- **Issues found:** None. Hypothesis count (2) is within the 1-3 limit for research mode.
- **Surface constraint check:** H1 modifies only scripts/run_bambu.sh. H2 modifies only hls/bambu_aes128.c. Both are mutable surfaces. No fixed surfaces touched.
- **Priority order:** H1 first (quick win), then H2 (builds on H1 results).
