## CEO Review: Researcher Agent — Cycle 002 (R1.5)

- **Verdict:** PROCEED
- **Rationale:** Focused, actionable research with clear Bambu memory model insights. The key finding — scalar parameters map to wire-level ports (0-cycle access) while array/pointer parameters map to external memory (2+ cycle latency) — directly explains the prior 53-cycle failure and informs the correct fix.
- **Issues found:**
  - The research references `ap_uint<128>` which is a Vitis HLS type, not available in Bambu. Bambu uses standard C types. The implementation must use either (a) 44 individual `uint32_t` scalar parameters (4 per round key × 11 round keys), or (b) a smaller number of wider parameters if Bambu supports them. The Builder must adapt the scalar parameter approach to Bambu-compatible types.
  - The existing `bambu_aes_enc_only.c` already has `aes_encrypt_prekey(uint8_t pt[16], uint8_t rk[176], uint8_t ct[16])` — this is likely the 53-cycle failure variant (array parameter). The scalar parameter approach is fundamentally different.
  - T-tables are a valid secondary optimization but should be tried only if pre-computed keys alone don't reach the target.
- **Instructions for next step:**
  - Primary hypothesis: Pre-computed round keys via scalar parameters. Since Bambu doesn't support ap_uint<128>, use 44 individual `uint32_t` parameters OR find a middle ground (e.g., struct of 11 arrays of 16 bytes where Bambu can inline). The Builder should test what Bambu actually does with scalar vs array parameters.
  - Critical: The testbench (`bambu_tb.c`, NOT in fixed surfaces) must be updated to pre-expand keys and pass them as individual scalars.
  - The run_bambu.sh script must be updated to synthesize the new top function.
  - The 64-channel VVD configuration must be preserved.
