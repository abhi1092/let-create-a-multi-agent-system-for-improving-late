---
tags:
  - factory
  - source
  - AES-HLS-Agent
  - research
project: AES-HLS-Agent
cycle: 003
date: 2026-05-02
source: factory-archivist
---

# Source: Full Loop Unrolling Analysis (Cycle-003)

## Context

CEO-conducted research (Researcher agent timed out at 480s). Analyzing the path from 7 cycles to the theoretical 3-cycle minimum for AES-128 on Bambu HLS.

## Key Findings

### 1. Full Loop Unrolling Is the Primary Path

The round loop (`for round = 1..9` + final round) is the sole remaining bottleneck at 7 cycles. Unrolling eliminates:
- Loop counter increment/compare control flow
- Back-edge scheduling barrier
- Prevents Bambu from scheduling S-box reads for round N+2 during round N

### 2. Prior Unrolling Regression Explained

Cycle-001 attempted unrolling and REGRESSED to 133 cycles because:
- KeyExpansion was inline — unrolling exposed 200+ S-box lookups (160 data + 40 key)
- Massive BRAM port contention from simultaneous reads
- Bambu's scheduler overwhelmed by flat, wide dataflow graph

With scalar round keys (v3 architecture), the confound is eliminated:
- Only 160 S-box lookups (not 200)
- Round keys arrive on wires (0 BRAM port pressure)
- 64 memory channels: ceil(160/64) = 3 memory cycles minimum

### 3. Implementation Options

| Option | Description | Effort | Control |
|--------|-------------|--------|---------|
| Source-level unrolling | 9 explicit round blocks in C | Medium | Highest |
| `#pragma HLS unroll` | Bambu-supported pragma | Low | Medium |
| `-funroll-loops` GCC flag | Via `--extra-gcc-options` | Very Low | Lowest |

Recommendation: Source-level unrolling first (most control), flag fallback if issues arise.

### 4. Theoretical Minimum

- 160 S-box reads / 64 channels = **3 memory cycles**
- All XOR/permutation/MixColumns are combinational (0 extra cycles)
- Realistic target: **3-5 cycles** (scheduler overhead, combinational path delay)

### 5. Risk Assessment

- **Medium risk**: Bambu may struggle with large flat DAG (160 concurrent S-box reads)
- Mitigation: Source-level unrolling gives most control; can structure reads per round
- Area impact: Moderate increase (replicated combinational logic, ~2-5x area)

## External References

- [10-Cycle Pipelined AES-128 (MDPI 2020)](https://www.mdpi.com/2079-9292/9/10/1665) — 10 cycles is the standard fully-pipelined baseline; our 7-cycle result already exceeds it
- [Fully Pipelined-Loop Unrolled AES (IEEE 2016)](https://ieeexplore.ieee.org/document/7807977) — Loop unrolling + pipelining for AES
- [HLS Loop Unrolling Impact (IEEE 2018)](https://ieeexplore.ieee.org/document/8326978) — Empirical study of unrolling effects in HLS
- [Bambu HLS Options](https://panda.deib.polimi.it/?page_id=916) — `--pipelining`, `-funroll-loops`, `--memory-ctrl-type`

## Links

- [[AES-HLS-Agent]]
- [[AES-HLS-Agent-004]] — Cycle-003 failure analysis
- [[source-bambu-memory-model]] — Scalar params = wire ports
- [[source-precomputed-round-keys]] — Eliminated KeyExpansion confound
