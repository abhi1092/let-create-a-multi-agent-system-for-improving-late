## CEO Review: Builder — Cycle 002, Experiment #1

- **Verdict:** PROCEED
- **Rationale:** Implementation is correct, within scope, and well-structured.
  - `bambu_aes_v3.c`: New `aes_encrypt_scalar_rk` function with 44 `uint32_t` scalar params. KeyExpansion fully removed from synthesis boundary. Round body correctly copied from proven `bambu_aes128.c`.
  - `bambu_tb.c`: Pre-computes round keys via `key_expansion()`, packs to `uint32_t` words (little-endian), passes as individual arguments. Same test vectors.
  - `scripts/run_bambu.sh`: Points to new source, adds `--speculative-sdc-scheduling --post-rescheduling` flags.
  
- **Fixed surface check:** PASS — no fixed surfaces modified
- **Correctness:** PASS — all 5/5 NIST test vectors pass (verified locally with `gcc -std=c99`)
- **Scope:** Clean — only 3 mutable files changed (bambu_aes_v3.c, bambu_tb.c, run_bambu.sh)

- **Implementation note:** The Builder packed the 44 scalar params into a local `const uint32_t rk_w[44]` array inside the function. This means Bambu will map it to internal BRAM (1-cycle access), not pure wire-level ports. However, the critical KeyExpansion loop-carried dependency chain is eliminated — the array init is 44 independent scalar copies. The actual latency impact will be determined by synthesis.

- **Instructions for next step:** Run Bambu synthesis to measure the actual latency_cycles on the remote machine.
