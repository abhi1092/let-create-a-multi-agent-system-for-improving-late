---
tags:
  - factory
  - research
  - aes-hls-agent
  - hls
  - aes
title: "AES-128 HLS Code Structure from Xilinx Vitis Security Library"
date: 2026-05-01
source: factory-archivist
---

# AES-128 HLS Code Structure (Xilinx Vitis Security Library)

## Summary

The baseline AES-128 design is derived from the Xilinx Vitis Security Library (`xf_security/aes.hpp`, ~1010 lines). It uses a template-specialized class hierarchy: `aesTable` (base with S-box arrays) -> `aesEnc<128>` (10-round encryption) and `aesDec<128>` (decryption).

## Key Design Patterns

1. **Data representation**: `ap_uint<128>` exclusively for state/key — native 128-bit XOR, range access, clean synthesis. Never `uint8_t` arrays.
2. **S-box**: `static const ap_uint<8> sbox[256]` mapped to distributed LUTRAM via `#pragma HLS resource variable=sbox core=ROM_nP_LUTRAM`.
3. **Key schedule**: Separate `KeyExpansion()` pre-computing 11 round keys into `ap_uint<128> roundKeys[11]` with complete array partition.
4. **Round operations**: All `#pragma HLS inline` — SubBytes (16 S-box lookups, unrolled), ShiftRows (explicit bit-range swaps), MixColumns (GF(2^8) xtime helper), AddRoundKey (single 128-bit XOR).
5. **Round loop**: 10 rounds (1-9 with MixColumns, round 10 without). Sequential rounds, parallel inner ops via unroll.
6. **Top-level signature**: `void aes_encrypt_128(ap_uint<128> plaintext, ap_uint<128> key, ap_uint<128> &ciphertext)` with HLS INTERFACE pragmas.

## Baseline Strategy

Baseline uses ONLY `#pragma HLS INTERFACE` and `#pragma HLS inline` — no `pipeline`, `unroll`, `array_partition`, or `resource` pragmas. These are the optimization targets for strategy agents. Expected baseline: ~130 clock cycles latency, ~1 Gbps throughput.

## Byte Layout

Column-major 4x4 state matrix in 128 bits: `Bits [7:0] = s[0][0]`, `Bits [15:8] = s[1][0]`, ..., `Bits [127:120] = s[3][3]`.

## HLS-Incompatible Constructs to Avoid

- No `malloc`/`new`, recursion, STL containers, `try`/`catch`, function pointers, `printf` in synth code, or variable-bound loops.

## Links

- [[aes-hls-agent]]
- Research file: `.factory/strategy/research-impl.md` Section 1
