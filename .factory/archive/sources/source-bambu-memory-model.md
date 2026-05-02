---
name: Bambu Memory Model — Scalar vs Array Parameters
description: Bambu maps scalar params to wire-level ports (0-cycle access), array/pointer params to external memory (2+ cycles). Critical for pre-computed round key strategy.
type: source
tags:
  - factory
  - source
  - AES-HLS-Agent
  - bambu
  - memory-architecture
project: AES-HLS-Agent
date: 2026-05-02
source: factory-archivist
---

# Bambu Memory Model: Parameter Mapping Rules

## Key Finding

Bambu HLS maps top-level function parameters differently based on type:

| Parameter Type | Hardware Mapping | Access Latency |
|---|---|---|
| **Scalar** (`uint32_t`, `ap_uint<128>`, `int`) | Direct hardware port (wire) | **0 cycles** |
| **Array/Pointer** (`uint8_t rk[176]`, `uint8_t *p`) | External memory interface (bus protocol) | **2+ cycles per access** |
| **Local array** (declared inside function body) | Internal BRAM | **1 cycle per access** |

## Source

Bambu documentation on memory architecture: "builds a hierarchical data-path directly connected to a dual-port BRAM whenever a **local** aggregated data type is used... otherwise, the memories are interconnected to support dynamic resolution of addresses" ([Bambu Memory Architecture](https://panda.deib.polimi.it/?page_id=31)).

## Why This Matters

This explains the cycle-001 failure where a separate KeyExpansion function produced 53-cycle latency (worse than 17-cycle baseline). The pre-expanded key array was treated as external memory. The fix: pass round keys as **individual scalar parameters** (e.g., 11 `ap_uint<128>` values), which Bambu maps to direct wire ports with zero access latency.

## Caveat (from CEO Review)

`ap_uint<128>` is a Vitis HLS type, not natively available in Bambu. For Bambu, use either:
- 44 individual `uint32_t` scalar parameters (4 per round key x 11 keys)
- A Bambu-compatible wide type if available

## Links
- [[AES-HLS-Agent]]
- [[AES-HLS-Agent-002]]
- [Bambu Memory Architecture](https://panda.deib.polimi.it/?page_id=31)
- [Bambu DeepWiki](https://deepwiki.com/ferrandi/PandA-bambu)
