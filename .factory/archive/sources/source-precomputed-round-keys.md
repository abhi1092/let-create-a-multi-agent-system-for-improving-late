---
name: Pre-Computed Round Keys Strategy for AES-128
description: Eliminate 10-cycle KeyExpansion by passing 11 scalar round keys as direct hardware ports. Expected 6-8 cycles total latency.
type: source
tags:
  - factory
  - source
  - AES-HLS-Agent
  - optimization-strategy
  - key-expansion
project: AES-HLS-Agent
date: 2026-05-02
source: factory-archivist
---

# Pre-Computed Round Keys — Primary Optimization Strategy

## Concept

Move KeyExpansion outside the synthesis boundary. The top function accepts 11 pre-expanded 128-bit round keys as scalar parameters instead of computing them from the cipher key.

## Why It Works

1. KeyExpansion is a 40-iteration loop with TRUE loop-carried dependency (`rk[i] = rk[i-4] ^ f(rk[i-1])`). This creates a ~10-cycle serial chain that NO pragma, scheduling flag, or memory configuration can break.
2. Scalar parameters map to direct hardware ports (0-cycle access) in Bambu — see [[source-bambu-memory-model]].
3. Eliminates 59% of the 17-cycle latency in one structural change.

## Expected Result

| Component | Before (17 cycles) | After (estimated) |
|---|---|---|
| KeyExpansion | ~10 cycles | **0 cycles** (eliminated) |
| Round loop | ~5-6 cycles | ~5-6 cycles (unchanged) |
| Setup/output | ~1-2 cycles | ~1-2 cycles (possibly less with direct scalar XOR) |
| **Total** | **17 cycles** | **6-8 cycles** |

## Interface Change

```c
void aes_encrypt_128(
    ap_uint<128> plaintext,
    ap_uint<128> rk0, ap_uint<128> rk1, ..., ap_uint<128> rk10,
    ap_uint<128> &ciphertext
);
```

For Bambu (no `ap_uint<128>`): use 44 `uint32_t` scalars or equivalent.

## Trade-offs

- 11 extra 128-bit input ports (1,408 bits of I/O) — acceptable for standalone accelerator
- Testbench must pre-compute round keys — one-time cost per key, amortized over many blocks
- Standard hardware AES interface — this is how real FPGA AES accelerators work

## Prior Failure

A previous attempt used a separate function to compute keys and pass via array parameter. This **increased** latency to 53 cycles because Bambu mapped the array to external memory. The scalar parameter approach avoids this entirely.

## Links
- [[AES-HLS-Agent]]
- [[source-bambu-memory-model]]
- [[AES-HLS-Agent-002]]
