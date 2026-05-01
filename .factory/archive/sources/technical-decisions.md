---
tags:
  - factory
  - research
  - aes-hls-agent
  - architecture
  - decisions
title: "Key Technical Decisions and Rationale"
date: 2026-05-01
source: factory-archivist
---

# Key Technical Decisions and Rationale

## Summary

10 foundational architecture decisions made during research phase, each with clear rationale tied to the multi-agent HLS optimization workflow.

## Decisions

### 1. Separate KeyExpansion from Encrypt
Pre-compute all 11 round keys. Decouples key schedule from data path, enables key reuse, allows Pipeline Agent to overlap key expansion with encryption.

### 2. ap_uint<128> over byte arrays
Native 128-bit XOR, range access for byte extraction, clean synthesis to 128-bit wires. Universal Xilinx pattern.

### 3. S-box as static const array
`static const ap_uint<8> sbox[256]` — synthesizes to LUTRAM or BRAM. Primary optimization target for Memory Agent via `ARRAY_PARTITION complete`.

### 4. Baseline with minimal pragmas
Only `#pragma HLS INTERFACE` in baseline. Creates maximum optimization headroom (~130 cycles -> ~11 cycles target). Strategy agents have clear space to contribute.

### 5. JSON-based search tree (not database)
Bounded at <=50 nodes, no concurrent access. JSON human-readable for debugging. `shutil.copytree` for snapshots.

### 6. UCB1 for node selection
Standard MCTS selection balancing exploitation/exploration with strategy diversity bonus. No hyperparameter tuning needed beyond C = sqrt(2).

### 7. Direct SDK over agent frameworks
Raw `anthropic.Anthropic()` with ~30-line `run_agent()` loop. No hidden state or magic routing. Per spec requirement.

### 8. Sonnet for specialists, Opus for Orchestrator
Sonnet (~$0.35/node) for focused domain tasks; Opus (~$0.50/decision) for complex search tree reasoning.

### 9. In-source pragmas over directives.tcl
Pragmas co-located with code for readable diffs. directives.tcl available as secondary surface for Memory Agent's global resource bindings.

### 10. Separate helper functions
SubBytes, ShiftRows, MixColumns, AddRoundKey as separate `static void` functions with `#pragma HLS inline`. Gives Restructuring and Pipeline agents clear manipulation targets.

## Links

- [[aes-hls-agent]]
- Research file: `.factory/strategy/research-impl.md` Section 9
