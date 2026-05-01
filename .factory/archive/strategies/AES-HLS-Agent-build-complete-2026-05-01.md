---
tags:
  - factory
  - strategy
  - AES-HLS-Agent
date: 2026-05-01
source: factory-archivist
---

# Strategy: AES-HLS-Agent — Build Complete (2026-05-01)

## Build Summary

All 13 phases of the CEO-approved build plan have been implemented. The system is feature-complete and ready for optimization runs with Vitis HLS.

## What Was Built

### Core Infrastructure (Phases 1, 5-7)
- Project scaffold with eval harness scoring 6 dimensions
- CSYNTH XML report parser with XPath-based extraction
- Search tree with UCB1 node selection, Pareto frontiers, composite scoring
- Snapshot manager for per-node code isolation
- Agent base framework with reusable agentic loop and tool definitions

### HLS Target (Phases 2-4)
- AES-128 ECB encryption in HLS-compatible C++ using `ap_uint<128>`
- Column-major byte layout, no optimization pragmas in baseline
- CSIM testbench validating against 5 NIST SP 800-38A test vectors
- Tcl automation for CSIM, CSYNTH, and CoSim flows
- Mock `ap_int.h` for offline compilation without Vitis HLS

### Agent System (Phases 8-11)
- **Profiler**: Runs CSYNTH, identifies bottlenecks, produces structured reports
- **Pragma Agent**: Inserts/tunes HLS pragmas (PIPELINE, UNROLL, ARRAY_PARTITION)
- **Restructuring Agent**: Code transforms (loop splitting, strength reduction)
- **Memory Agent**: Memory architecture (partitioning, BRAM/URAM/register selection)
- **Pipeline Agent**: Task parallelism (DATAFLOW, FIFO sizing)
- **Validator**: Hard correctness gate (CSIM + CSYNTH must both pass)
- **Evaluator**: Metric comparison, composite scoring, regression detection
- **Analyzer**: Maps bottleneck profiles to strategy agent recommendations
- **Orchestrator**: Main loop — UCB1 select → profile → analyze → dispatch → validate → evaluate → update tree

### Interface (Phases 12-13)
- CLI with modes: full search, baseline-only, resume, visualize, single-strategy
- 148 integration + unit tests (all mocked, no HLS/API required)

## Confidence Assessment
- **Code correctness**: High — 148 tests, lint clean, typecheck clean
- **Agent quality**: Unknown until tested with real Vitis HLS and Claude API
- **Optimization effectiveness**: Unknown until search tree exploration begins
- **Cost model**: Estimated ~$25 for 50-node budget with Sonnet agents + Opus orchestrator

## Transition Plan
The system is ready for B1 → B2 transition (build → optimize):
1. Set up Vitis HLS environment with target device (xcu200)
2. Run baseline CSYNTH to establish initial metrics
3. Begin search tree exploration with `python run.py --max-nodes 5` (conservative start)
4. Evaluate agent suggestions and tree quality before scaling to full 50-node budget
