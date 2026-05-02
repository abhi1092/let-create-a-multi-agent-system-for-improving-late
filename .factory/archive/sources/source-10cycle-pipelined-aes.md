---
tags:
  - factory
  - source
  - AES-HLS-Agent
  - reference
project: AES-HLS-Agent
cycle: 003
date: 2026-05-02
source: factory-archivist
---

# Source: 10-Cycle Pipelined AES-128 Baseline (MDPI 2020)

## Citation

"10 Clock-Periods Pipelined Implementation of AES-128 Encryption", MDPI Electronics, 2020.
[Link](https://www.mdpi.com/2079-9292/9/10/1665)

## Key Finding

10 clock cycles is the standard baseline for fully unrolled, outer-round-pipelined AES-128 implementations (one cycle per round). Our 7-cycle result on Bambu HLS with speculative SDC scheduling already exceeds this baseline — Bambu chains operations across round boundaries, processing ~1.43 rounds per cycle on average.

## Relevance

Establishes that our current 7-cycle result is already sub-standard-pipeline performance. Further improvements (toward the 3-cycle theoretical minimum) would represent genuinely novel territory for AES-128 HLS implementations.

## Links

- [[AES-HLS-Agent]]
- [[source-loop-unrolling-analysis]]
