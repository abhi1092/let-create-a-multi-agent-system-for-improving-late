---
name: Bambu Scheduling Flags — Limited Impact for AES
description: Speculative SDC scheduling and pipelining flags produce 0-1 cycle improvement for data-dominated AES. Marginal strategy only.
type: source
tags:
  - factory
  - source
  - AES-HLS-Agent
  - bambu
  - scheduling
project: AES-HLS-Agent
date: 2026-05-02
source: factory-archivist
---

# Bambu Scheduling Flags Analysis

## Flags Evaluated

### `--speculative-sdc-scheduling` (`-s`)
- Replaces default priority-list scheduler with ILP-based speculative SDC scheduler
- Published: 37% latency reduction for **control-dominated** applications (Lattuada & Ferrandi, ICCAD 2015)
- AES impact: **minimal** — AES is data-dominated, not control-dominated. Only significant control flow is `if (i % 4 == 0)` in KeyExpansion
- Expected: 0-1 cycles

### `--pipelining` (`-p`)
- Enables functional pipelining from top function
- Improves **throughput** (initiation interval), not single-block **latency**
- Our target is latency (17→15 cycles), so pipelining doesn't help directly
- Expected: 0 cycles for latency metric

### Register Allocation Options
- `WEIGHTED_TS`, `COLORING`, `WEIGHTED_COLORING`, `CHORDAL_COLORING`, etc.
- Affects area and critical path, minimal impact on cycle count
- Low priority

### Other Flags
| Flag | Expected Impact |
|---|---|
| `--post-rescheduling` | 0-1 cycles |
| `--memory-ctrl-type=D00` | 0-1 cycles |
| `--distram-threshold=1024` | May help if BRAM access is bottleneck |

## Key Lesson

Bambu optimization is **structural** (memory channels, code shape), not flag-driven. The BAMBU-PERFORMANCE-MP preset in cycle-001 produced exactly 0 improvement. Scheduling flags cannot eliminate a true data dependency floor.

## Sources
- [Bambu HLS Options](https://panda.deib.polimi.it/?page_id=916)
- [Lattuada & Ferrandi, ICCAD 2015](https://dl.acm.org/doi/10.1145/2840819.2840848)

## Links
- [[AES-HLS-Agent]]
- [[AES-HLS-Agent-002]]
