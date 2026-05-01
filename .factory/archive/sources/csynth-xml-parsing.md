---
tags:
  - factory
  - research
  - aes-hls-agent
  - csynth
  - xml-parsing
title: "CSYNTH Report XML Structure and Parsing"
date: 2026-05-01
source: factory-archivist
---

# CSYNTH Report XML Structure and Parsing

## Summary

The CSYNTH report at `<project>/solution1/syn/report/<top_function>_csynth.xml` contains all performance and resource estimates. This note documents the XML structure, XPath references, and parsing caveats.

## XPath Reference

| Metric | XPath |
|--------|-------|
| Target clock (ns) | `./UserAssignments/TargetClockPeriod` |
| Estimated clock (ns) | `./PerformanceEstimates/SummaryOfTimingAnalysis/EstimatedClockPeriod` |
| Best latency (cycles) | `./PerformanceEstimates/SummaryOfOverallLatency/Best-caseLatency` |
| Worst latency (cycles) | `./PerformanceEstimates/SummaryOfOverallLatency/Worst-caseLatency` |
| Min II | `./PerformanceEstimates/SummaryOfOverallLatency/Interval-min` |
| Max II | `./PerformanceEstimates/SummaryOfOverallLatency/Interval-max` |
| LUT | `./AreaEstimates/Resources/LUT` |
| FF | `./AreaEstimates/Resources/FF` |
| BRAM | `./AreaEstimates/Resources/BRAM_18K` |
| DSP | `./AreaEstimates/Resources/DSP` or `./AreaEstimates/Resources/DSP48E` |

## Parsing Caveats

1. **"?" values**: Latency/II fields can contain `"?"` for data-dependent trip counts — parser must return `None`.
2. **DSP48E vs DSP**: Vivado HLS uses `<DSP48E>`, Vitis HLS 2022+ uses `<DSP>`. Normalize to `DSP`.
3. **URAM**: May be absent for older device families — check with `find()`.
4. **Throughput formula**: `throughput_gbps = 128 / (II * clock_period_ns)` (128 = block size in bits).

## Python Parser Pattern

Uses `xml.etree.ElementTree` with `safe_int()` and `safe_float()` helpers for graceful `?`/`None` handling. DSP normalization checks both `DSP` and `DSP48E` tags. Full parser reference in research-impl.md Section 3.

## Links

- [[aes-hls-agent]]
- Research file: `.factory/strategy/research-impl.md` Section 3
