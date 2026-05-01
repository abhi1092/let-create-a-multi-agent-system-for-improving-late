---
tags:
  - factory
  - source
  - AES-HLS-Agent
  - FPGA
source: factory-archivist
date: 2026-05-01
---

# Source: FPGA AES Performance Landscape

**Aggregated from**: multiple survey papers and Springer 2025 sources

## Performance Summary

| Architecture | Throughput | Latency | Platform |
|---|---|---|---|
| Iterative/Serial | 57 Mbps – 2.34 Gbps | 13–280 cycles | Various |
| Single pipeline | 12.8 – 79.7 Gbps | 10–12 cycles | Various |
| Sub-pipelined/Fully unrolled | 66 – 108 Gbps | ~1 cycle II | Virtex-7 |
| Multi-core (UltraScale+) | 200 – 742 Gbps | — | Kintex US+ |

## Key Insight
An unoptimized HLS AES (no pragmas) typically achieves ~1-5 Gbps iterative. With full pipelining pragmas it can reach 10+ Gbps. The gap is entirely in HLS pragma insertion and code restructuring — exactly our optimization target.

## Relevance to AES-HLS-Agent
- Sets feasibility bounds: latency ≤15 cycles is conservative vs. state-of-art 10-12 cycles
- Throughput ≥8.0 Gbps is achievable with pipelining + array partitioning
- Confirms the optimization space (pragmas + restructuring) is the right lever for HLS
