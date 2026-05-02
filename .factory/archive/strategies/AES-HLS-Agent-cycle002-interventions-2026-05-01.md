---
tags:
  - factory
  - strategy
  - AES-HLS-Agent
date: 2026-05-01
source: factory-archivist
cycle: cycle-002
---

# Strategy: AES-HLS-Agent Cycle-002 Interventions — 2026-05-01

## Context
After cycle-001 achieved 71 to 17 cycles (76% reduction), failure analysis revealed a data-dependency floor in KeyExpansion consuming 59% of latency. Target: 15 cycles (current gap: 2 cycles / 11.8%).

## Primary Strategy: Pre-computed Round Keys (Intervention 2)
**Expected result: 17 to 7-10 cycles**

Change function interface to accept pre-expanded round keys:
```c
void aes_encrypt(uint8_t plaintext[16], uint8_t roundkeys[176], uint8_t ciphertext[16]);
```

Eliminates the entire KeyExpansion serial chain (~10 cycles). This is the standard hardware AES interface — keys are expanded once and reused for millions of blocks.

### Critical Implementation Constraint
Round keys MUST be a direct function parameter (internal memory). A prior attempt using a separate KeyExpansion function that writes to a shared array forced Bambu to treat it as external memory, regressing to 53 cycles. The difference:
- **Correct**: `roundkeys[176]` as parameter → Bambu allocates as internal BRAM
- **Wrong**: Separate function writes to array → Bambu treats as external memory port

### Testbench Changes Required
- `hls/bambu_tb.c` (NOT in fixed_surfaces — modifiable)
- Pre-expand key in testbench, pass expanded keys to encrypt function
- Verify all NIST test vectors still pass

## Secondary Strategy: T-Table AES (Intervention 1)
**Expected result: if combined with Intervention 2, potentially sub-7 cycles**

Replace byte-oriented SubBytes+ShiftRows+MixColumns with T-table lookups. Each round reduces to 16 table lookups + 16 XORs. Cost: 4KB additional area (4 tables x 256 entries x 32 bits).

## Deprioritized
- Word-oriented state (medium impact, complex)
- Interleaved key expansion (medium impact, risky)
- Bambu scheduling flags (low confidence — flags have been ineffective historically)

## Decision Rationale
Pre-computed keys is both the highest-impact intervention and the lowest-risk change. It follows standard hardware AES practice and has a clear implementation path. The failure analyst's caution about internal vs external memory is the key insight that prevents repeating the 53-cycle regression.
