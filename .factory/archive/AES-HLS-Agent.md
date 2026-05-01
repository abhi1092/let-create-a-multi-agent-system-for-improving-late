---
tags:
  - factory
  - project
  - AES-HLS-Agent
source: factory-archivist
created: 2026-05-01
updated: 2026-05-01
---

# Factory: AES-HLS-Agent

## Overview

A multi-agent system that uses specialized LLM-powered strategy agents to systematically optimize AES-128 encryption for FPGA deployment through HLS pragma insertion and code restructuring.

## Status
- **State**: has_factory — build complete, transitioned to optimization mode
- **Project Eval**: 1.0 (all 6 project dimensions passing)
- **Factory Eval**: 0.564 (baseline — lint, observability, capability surface need work)
- **Tests**: 148 passing (0.45s), 82% coverage
- **Lint**: Clean (project ruff) / 49 errors (factory-level rules)
- **Typecheck**: Clean (mypy)
- **Commits**: 8 across 13 build phases
- **Current Score**: Baseline TBD (~130 clock cycles latency, ~1 Gbps throughput)
- **Target Score**: ≤15 clock cycles latency, ≥8.0 Gbps throughput (10x improvement)
- **Experiments Run**: 0 (build complete, optimization phase next)
- **Kept**: 0, **Reverted**: 0

## Build Plan Progress

| Phase | Description | Status | Commit |
|-------|-------------|--------|--------|
| 1 | Scaffold + Eval Harness | Done | bbb2698 |
| 2 | Baseline AES-128 HLS Code | Done | ffb05cf |
| 3 | CSIM Testbench + NIST Vectors | Done | 8b2b9b1 |
| 4 | HLS Tcl Scripting + Makefile | Done | 8b2b9b1 |
| 5 | CSYNTH Report Parser | Done | 809bfe8 |
| 6 | Search Tree + Snapshot Manager | Done | 809bfe8 |
| 7 | Agent Base Framework | Done | 809bfe8 |
| 8 | Profiler Agent | Done | 4001fe5 |
| 9 | Strategy Agents (4x) | Done | 4001fe5 |
| 10 | Validator + Evaluator | Done | 9b69c04 |
| 11 | Orchestrator + Analyzer | Done | fbe300d |
| 12 | CLI Entry Point | Done | 2a6226e |
| 13 | Integration + E2E Tests | Done | 2a6226e |

## Eval Dimensions (all passing)

| Dimension | Weight | Status |
|-----------|--------|--------|
| python_tests | 0.25 | 148/148 passing |
| python_typecheck | 0.15 | Clean |
| python_lint | 0.10 | Clean |
| hls_compile | 0.20 | Compiles |
| search_tree_integrity | 0.15 | Passing |
| report_parser | 0.15 | Passing |

## Architecture

4 strategy-specific agents explore a search tree of HLS optimizations:

| Agent | Specialty |
|---|---|
| **Pragma Agent** | HLS directive insertion & tuning (PIPELINE, UNROLL, ARRAY_PARTITION, etc.) |
| **Restructuring Agent** | Code-level transforms (loop splitting/fusion, function inlining, round unrolling) |
| **Memory Agent** | Memory architecture (array partitioning, BRAM/URAM/register selection, port conflicts) |
| **Pipeline Agent** | Task-level parallelism (DATAFLOW, FIFO sizing, multi-stage pipelines) |

Supporting agents: Profiler, Validator (CSIM gate), Evaluator (CSYNTH metrics), Orchestrator (search tree management via Claude Opus).

### Flow
```
Orchestrator → SELECT (UCB1) → Profiler → Analyzer → Strategy Agent(s)
  → Validator (CSIM/CSYNTH gate) → Evaluator → Tree Update → loop
```

## Tech Stack
- **Orchestration**: Python 3.11+ with Anthropic SDK (direct tool use, no framework)
- **HLS Target**: AMD/Xilinx Vitis HLS (CSIM + CSYNTH, no hardware needed)
- **AES Implementation**: Custom AES-128 ECB in HLS-compatible C/C++ with `ap_uint<128>`
- **Target Device**: Xilinx xcu200-fsgd2104-2-e (Alveo U200)
- **Search Budget**: 50 nodes, ~$25 total API cost
- **Models**: Claude Opus for Orchestrator, Claude Sonnet for all other agents

## Key Design Decisions
- Search tree exploration (branch/compare/merge/backtrack) over linear iteration — extends ACCLAIM's iterative refinement
- Strategy-specific agents over generic optimizer — grounded in LIFT's 3.52x improvement finding
- Correctness is a hard gate: all optimizations must pass CSIM against NIST SP 800-38A test vectors
- Claude Sonnet for specialist agents, Claude Opus for Orchestrator
- Code snapshots decouple exploration from linear file history
- Mock `ap_int.h` headers enable offline compilation without Vitis HLS

## File Inventory (implemented)

```
run.py                          # CLI entry point (argparse)
src/orchestrator.py             # Orchestrator — main exploration loop
src/search_tree.py              # Search tree (UCB1, Pareto, scoring)
src/report_parser.py            # CSYNTH XML report parser
src/snapshot_manager.py         # Code snapshot manager
src/agents/base.py              # Agent loop, tool defs, model constants
src/agents/profiler.py          # Profiler agent
src/agents/pragma_agent.py      # Pragma strategy agent
src/agents/restructuring_agent.py  # Restructuring strategy agent
src/agents/memory_agent.py      # Memory strategy agent
src/agents/pipeline_agent.py    # Pipeline strategy agent
src/agents/validator.py         # Validator agent (CSIM/CSYNTH gate)
src/agents/evaluator.py         # Evaluator agent
src/agents/analyzer.py          # Strategy selector
hls/aes128.cpp                  # AES-128 encryption kernel
hls/aes128.h                    # Types, constants, declarations
hls/aes_sbox.h                  # S-box lookup tables
hls/tb_aes128.cpp               # CSIM testbench (NIST vectors)
hls/tb_test_vectors.h           # NIST test vectors
hls/run_hls.tcl                 # Vitis HLS automation
hls/directives.tcl              # External directives file
```

## Research Grounding
- [[source-ACCLAIM]] — iterative refinement > parallel sampling
- [[source-LIFT]] — pragma-specific optimization outperforms general-purpose by 3.52x
- [[source-TimelyHLS]] — LLM + compiler feedback loop for HLS
- [[source-Vitis-Security-Library]] — reference AES HLS implementation
- [[source-FPGA-AES-Survey]] — performance landscape for AES on FPGA

## Implementation Sources
- [[aes128-hls-code-structure]] — Xilinx Vitis Security Library AES-128 baseline design
- [[tcl-scripting-patterns]] — Vitis HLS Tcl automation, env-driven execution
- [[csynth-xml-parsing]] — CSYNTH report XML XPaths, parsing caveats
- [[anthropic-sdk-agent-patterns]] — Reusable agentic loop, multi-agent orchestration
- [[nist-test-vectors]] — NIST SP 800-38A + FIPS 197 AES-128 ECB test vectors
- [[build-system-patterns]] — Makefile + Tcl + Python subprocess integration
- [[search-tree-design]] — UCB1 selection, composite scoring, SearchNode dataclass
- [[technical-decisions]] — 10 foundational architecture decisions with rationale

## Strategies
- [[AES-HLS-Agent-2026-05-01]] — Inception strategy: architecture rationale and target metrics
- [[aes-hls-agent-research-2026-05-01]] — Research findings and priority path
- [[AES-HLS-Agent-build-plan-2026-05-01]] — CEO-approved 13-phase build plan
- [[AES-HLS-Agent-build-complete-2026-05-01]] — Build completion: all 13 phases done
- [[AES-HLS-Agent-final-build-2026-05-01]] — Final build-mode summary: has_factory transition, factory eval 0.564

## Recent Experiments
_No optimization experiments yet — build complete, optimization phase next._

## Ideation History
- Initial concept: CPU-based AES optimization using multi-agent system (generic Optimizer agent, linear loop)
- Pivot 1: User directed shift from CPU to FPGA HLS target — unlocks pragma-driven optimization space
- Pivot 2: Expanded from single generic Optimizer to 4 strategy-specific agents (Pragma, Restructuring, Memory, Pipeline)
- Pivot 3: Replaced linear optimization loop with search tree exploration (branch/compare/merge/backtrack)
- **2026-05-01**: CEO approved 13-phase build plan — transition from B0 to B1
- **2026-05-01**: All 13 phases implemented — 148 tests, eval 1.0, lint/typecheck clean
- **2026-05-01**: Transitioned to has_factory — factory eval baseline 0.564, ready for optimization mode
