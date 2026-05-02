## E2E Verification — Cycle 002
- **Status:** PASS
- **Command:** `gcc -std=c99 hls/bambu_aes_v3.c hls/bambu_tb.c -o tb_test && ./tb_test` (local) + `scripts/run_bambu.sh` (remote synthesis on rh-h100-06)
- **What was tested:**
  - C-level testbench: 5/5 NIST SP 800-38A test vectors pass
  - Bambu synthesis: 7 states, 437.93 MHz, 1345 FFs, 24891 area
  - No fixed surfaces modified
  - Smoke test (`make tb-run`): N/A for the new variant (uses bambu_aes_v3.c, not aes128.cpp). Local gcc compilation of the Bambu variant passes.
- **Result:** Research target MET — 7 cycles < 15 cycle target
- **Smoke test configured:** yes (make tb-run for Vitis flow; gcc compilation for Bambu flow)
