---
tags:
  - factory
  - source
  - AES-HLS-Agent
  - HLS
source: factory-archivist
date: 2026-05-01
---

# Source: TimelyHLS — Timing-Aware LLM HLS Optimization

**Venue**: IEEE COINS 2025

## Summary
LLM-based timing-aware HLS optimization using Vitis HLS compiler logs as feedback. Achieves up to 4x speedup on Artix-7.

## Key Findings
- Feeding compiler feedback (synthesis logs, timing reports) back to the LLM significantly improves optimization quality
- Timing awareness prevents LLMs from generating code that meets throughput targets but fails timing closure

## Relevance to AES-HLS-Agent
- Validates our Profiler → Strategy Agent feedback loop
- CSYNTH reports serve as the "compiler feedback" that TimelyHLS demonstrates is effective
- Supports decision to have Profiler agent parse and structure synthesis reports for strategy agents
