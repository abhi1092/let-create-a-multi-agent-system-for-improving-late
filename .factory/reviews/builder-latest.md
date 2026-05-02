# Builder Agent Output

- **timestamp:** 2026-05-02T21:30:57Z
- **exit_code:** 0

---

Done. All changes are committed on branch `experiment/1-scalar-round-keys` (commit `eb07f39`).

**What changed:**
- **`hls/bambu_aes_v3.c`** — New `aes_encrypt_scalar_rk` function taking 44 individual `uint32_t` round key parameters instead of computing KeyExpansion internally. Round body (SubBytes, ShiftRows, MixColumns) copied from proven `bambu_aes128.c`. Byte extraction via `(rkN >> (b * 8)) & 0xFF`.
- **`hls/bambu_tb.c`** — Testbench now pre-expands the key using `key_expansion()`, packs 176 bytes into 44 `uint32_t` words (little-endian), and passes them as individual arguments. Same 5 NIST test vectors, all pass.
- **`scripts/run_bambu.sh`** — Targets `bambu_aes_v3.c` with `--top-fname=aes_encrypt_scalar_rk`, adds `--speculative-sdc-scheduling` and `--post-rescheduling` flags.
