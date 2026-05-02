## CEO Review: Researcher — Cycle 003 (R1.5)

- **Verdict:** PROCEED (CEO-conducted research — Researcher agent timed out at 480s)
- **Rationale:** Research was conducted directly by the CEO via web search. Key findings:
  1. Our 7-cycle result EXCEEDS the standard 10-cycle fully-pipelined AES-128 baseline from literature (MDPI 2020).
  2. Full loop unrolling is the primary optimization path: eliminates loop control overhead and enables Bambu to schedule S-box reads across all 10 rounds globally. Theoretical minimum is 3 cycles (⌈160 S-box reads / 64 channels⌉).
  3. The prior 133-cycle unrolling regression had KeyExpansion as a confound — now eliminated with scalar round keys.
  4. Bambu supports `#pragma HLS unroll` and `-funroll-loops` via GCC frontend. Source-level unrolling gives the most control.
  5. Bambu's `--pipelining` flag is available but primarily for throughput, not latency.
  6. T-tables are a valid secondary optimization to shorten per-round combinational critical path.
- **Issues found:**
  - Agent timeout (Researcher timed out at 480s). Research conducted by CEO instead.
  - The unrolling risk is real: 160 simultaneous S-box reads may overwhelm Bambu's scheduler. Must monitor scheduler runtime and output quality.
- **Instructions for next step:**
  - Strategist should generate hypothesis for full loop unrolling (source-level) in a new `bambu_aes_v4.c` variant.
  - Keep the 44-scalar-uint32_t round key interface from v3.
  - The unrolled code should have 9 explicit round blocks + 1 final round block.
  - Additionally consider a lower-effort flag-only experiment: adding `-funroll-loops` to the existing v3 code.
