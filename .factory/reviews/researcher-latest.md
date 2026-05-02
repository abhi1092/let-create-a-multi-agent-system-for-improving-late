# Researcher Agent Output

- **timestamp:** 2026-05-02T21:17:04Z
- **exit_code:** 0

---

Research report written to `.factory/strategy/research.md`. Here's the summary:

**1. Pre-computed round keys (PRIMARY, expected 6-8 cycles):** Pass 11 `ap_uint<128>` scalar parameters instead of computing KeyExpansion inline. The critical insight: Bambu maps scalar parameters to direct hardware ports (0-cycle access) but maps array/pointer parameters to external memory interfaces (2+ cycle latency). The prior 53-cycle failure happened because the key array was treated as external memory. Using 11 individual scalar ports guarantees wire-level access with no memory overhead.

**2. T-table AES (SECONDARY, expected 11-14 cycles alone, 5-7 combined with #1):** Four 256x32-bit tables merge SubBytes+ShiftRows+MixColumns into 16 lookups + 12 XORs per round. On FPGA with 8 BRAMs (duplicated tables), all 16 lookups complete in 1 cycle per round. Higher implementation complexity and area cost (4-8 BRAMs vs current 1).

**3. Bambu scheduling flags (MARGINAL, expected 0-1 cycle improvement):** `--speculative-sdc-scheduling` reduces control-dominated app latency by 37% per the ICCAD 2015 paper, but AES is data-dominated. `--pipelining` improves throughput, not latency. Worth testing as a free addition, but won't close the gap alone.

**Recommended path:** Pre-computed scalar round keys first — simplest change, highest expected impact, directly eliminates the 10-cycle bottleneck.
