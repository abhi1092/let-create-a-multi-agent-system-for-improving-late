# Builder Agent Output

- **timestamp:** 2026-05-02T22:41:34Z
- **exit_code:** 0

---

There's no remote repository configured and no repo URL in the factory config. The commit is ready on branch `feature/source-level-loop-unrolling` but I can't push or open a PR without a remote.

Here's a summary of what was done:

**Created `hls/bambu_aes_v4.c`** — fully unrolled AES-128 encryption with:
- No `rk_w[44]` local array — scalar parameters referenced directly
- All 10 rounds explicitly written (no loops)
- Each round: SubBytes (16 sbox lookups), ShiftRows (byte swaps), MixColumns (4 column ops, rounds 1-9 only), AddRoundKey (16 XORs with specific `rkN` params)
- Final round 10 skips MixColumns and writes directly to ciphertext

**Updated `scripts/run_bambu.sh`** — changed source from `bambu_aes_v3.c` to `bambu_aes_v4.c` (all Bambu flags unchanged).

**Verification**: All 5 NIST test vectors PASS, all 148 pytest tests PASS.

**Commit**: `e54a14e` on branch `feature/source-level-loop-unrolling` — ready to push once a remote is configured.
