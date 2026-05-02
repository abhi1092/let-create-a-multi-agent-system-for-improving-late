---
name: T-Table AES Optimization for FPGA
description: Merge SubBytes+ShiftRows+MixColumns into 4 lookup tables. Secondary strategy, expected 11-14 cycles alone or 5-7 combined with pre-computed keys.
type: source
tags:
  - factory
  - source
  - AES-HLS-Agent
  - optimization-strategy
  - t-tables
project: AES-HLS-Agent
date: 2026-05-02
source: factory-archivist
---

# T-Table AES Optimization

## Concept

Replace the sequential SubBytes → ShiftRows → MixColumns chain with four 256-entry, 32-bit lookup tables (T0-T3). Each round column computation becomes:

```
e_j = T0[a0,j] ^ T1[a1,j] ^ T2[a2,j] ^ T3[a3,j] ^ roundkey_j
```

16 table lookups + 12 XORs per round, vs. 16 S-box lookups + byte permutation + Galois field arithmetic.

## FPGA Resource Cost

| Resource | Size | FPGA Mapping |
|---|---|---|
| T0-T3 (4 tables) | 4 x 256 x 32-bit = 4 KB | 4-8 BRAMs |
| Final round table | 256 x 8-bit = 256 B | 1 distributed RAM |
| XOR logic | 12 x 32-bit per round | Minimal LUTs |

## Latency Analysis

With 8 BRAMs (dual-ported, each table duplicated once): 16 lookups in 1 cycle per round → 10 rounds = 10 cycles + overhead = **~12-14 cycles**.

Combined with pre-computed keys: **5-7 cycles** (eliminates both KeyExpansion and reduces per-round cost).

## Implementation Notes

- Declare T-tables as `static const` local arrays → Bambu maps to internal BRAM (1-cycle access)
- Final round (no MixColumns) uses S-box directly or a separate table
- Side-channel safe on FPGA (fixed-time memory access, unlike CPU cache timing)

## Priority

**Secondary** — try pre-computed keys first (simpler, higher impact). Add T-tables on top if gap remains.

## Sources
- [AES Wikipedia — T-table optimization](https://en.wikipedia.org/wiki/Advanced_Encryption_Standard)
- [T-box AES on Xilinx FPGA (ResearchGate)](https://www.researchgate.net/publication/284476482)

## Links
- [[AES-HLS-Agent]]
- [[source-precomputed-round-keys]]
- [[source-bambu-memory-model]]
