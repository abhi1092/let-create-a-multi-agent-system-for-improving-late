---
tags:
  - factory
  - project
  - AES-HLS-Agent
source: factory-archivist
created: 2026-05-01
updated: 2026-05-02
cycle: 003-complete
---

# Factory: AES-HLS-Agent

## Overview

A multi-agent system that uses specialized LLM-powered strategy agents to systematically optimize AES-128 encryption for FPGA deployment through HLS pragma insertion and code restructuring.

## Status
- **State**: has_factory — **cycle-003 COMPLETE** (all 3 cycles done, pending synthesis for v4)
- **Project Eval**: 1.0 (all 6 project dimensions passing)
- **Factory Eval**: 0.564 (baseline — lint, observability, capability surface need work)
- **Tests**: 148 passing (0.45s), 82% coverage
- **Lint**: Clean (project ruff) / 49 errors (factory-level rules)
- **Typecheck**: Clean (mypy)
- **Commits**: 9 across 13 build phases + 3 optimization experiments
- **Current Score**: **7 cycles latency** (down from 71 baseline, **90.1% reduction**) — expected 3-5 after v4 synthesis
- **Previous Best**: 17 cycles (cycle-001, VVD + 64ch)
- **Best Config**: Pre-computed 44 scalar uint32_t round keys + SDC scheduling + full loop unrolling (v4)
- **Target Score**: <=15 clock cycles latency, >=8.0 Gbps throughput
- **Target Status**: **MET** (7 ≤ 15, 53% margin; expected 3-5 after v4 synthesis)
- **Dominant Bottleneck**: ROUND_LOOP_SERIALIZATION — targeted by v4 full unrolling (KEEP, pending synthesis)
- **Theoretical Minimum**: 3 cycles (⌈160 sbox / 64 channels⌉)
- **Next Step**: Bambu synthesis of `bambu_aes_v4.c` (commit `e54a14e`) to confirm expected 3-5 cycle latency. H2 (`-funroll-loops` flag) conditional on synthesis result.
- **Research Cycles**: 3 complete (cycle-001: optimization sweep, cycle-002: failure-targeted research, cycle-003: floor analysis + unrolling research)
- **Experiments Run**: 15 (cycle-001: 10, cycle-002: 1 KEEP + 1 analysis, cycle-003: 1 analysis + 1 builder + 1 KEEP)
- **Kept**: 3 (VVD+64ch, scalar round keys, full loop unrolling), **Reverted**: 0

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
Orchestrator -> SELECT (UCB1) -> Profiler -> Analyzer -> Strategy Agent(s)
  -> Validator (CSIM/CSYNTH gate) -> Evaluator -> Tree Update -> loop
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

## Cycle-002 Research (Failure-Targeted)
- [[source-bambu-memory-model]] — Scalar params = wire ports (0 cycles), array params = external memory (2+ cycles)
- [[source-precomputed-round-keys]] — Eliminate 10-cycle KeyExpansion via 11 scalar round key params (expected 6-8 cycles)
- [[source-ttable-aes]] — T-table optimization: 4 lookup tables merge SubBytes+ShiftRows+MixColumns (secondary, 11-14 cycles)
- [[source-bambu-scheduling-flags]] — SDC scheduling, pipelining flags: 0-1 cycle impact for data-dominated AES

## Cycle-003 Research (Floor Analysis + Unrolling)
- [[source-loop-unrolling-analysis]] — Full loop unrolling as primary path from 7→3 cycles; prior 133-cycle regression explained (KeyExpansion confound now eliminated)
- [[source-10cycle-pipelined-aes]] — MDPI 2020: 10 cycles is standard fully-pipelined AES-128 baseline; our 7-cycle result already exceeds it

## Implementation Sources
- [[aes128-hls-code-structure]] — Xilinx Vitis Security Library AES-128 baseline design
- [[tcl-scripting-patterns]] — Vitis HLS Tcl automation, env-driven execution
- [[csynth-xml-parsing]] — CSYNTH report XML XPaths, parsing caveats
- [[anthropic-sdk-agent-patterns]] — Reusable agentic loop, multi-agent orchestration
- [[nist-test-vectors]] — NIST SP 800-38A + FIPS 197 AES-128 ECB test vectors
- [[build-system-patterns]] — Makefile + Tcl + Python subprocess integration
- [[search-tree-design]] — UCB1, composite scoring, SearchNode dataclass
- [[technical-decisions]] — 10 foundational architecture decisions with rationale

## Strategies
- [[AES-HLS-Agent-cycle003-complete-2026-05-02]] — **CYCLE-003 COMPLETE**: Full loop unrolling KEEP (pending synthesis), 15 experiments across 3 cycles, 71→7→(expected 3-5)
- [[AES-HLS-Agent-cycle003-approved-2026-05-02]] — **CYCLE-003 APPROVED**: H1 full loop unrolling (7→3-5 cycles), H2 -funroll-loops flag (conditional)
- [[AES-HLS-Agent-cycle003-failure-analysis-2026-05-02]] — **CYCLE-003 FA**: 7-cycle floor analysis, ROUND_LOOP_SERIALIZATION, full unroll recommended
- [[AES-HLS-Agent-cycle002-complete-2026-05-02]] — **CYCLE-002 COMPLETE**: 71→7 cycles (90.1% reduction, 10.1x speedup), target met
- [[AES-HLS-Agent-cycle002-approved-2026-05-02]] — **CEO APPROVED**: H1 (44 scalar uint32_t round keys) + H2 (SDC flags), target 6-8 cycles
- [[AES-HLS-Agent-cycle002-interventions-2026-05-01]] — Cycle-002 initial: pre-computed keys (primary), T-tables (secondary)
- [[AES-HLS-Agent-2026-05-01]] — Inception strategy: architecture rationale and target metrics
- [[aes-hls-agent-research-2026-05-01]] — Research findings and priority path
- [[AES-HLS-Agent-build-plan-2026-05-01]] — CEO-approved 13-phase build plan
- [[AES-HLS-Agent-build-complete-2026-05-01]] — Build completion: all 13 phases done
- [[AES-HLS-Agent-final-build-2026-05-01]] — Final build-mode summary: has_factory transition, factory eval 0.564

## Recent Experiments
- [[AES-HLS-Agent-005]] — **Cycle-003 H1 KEEP**: Full source-level loop unrolling, bambu_aes_v4.c (332 lines, 5/5 NIST pass, **KEEP** — pending synthesis for latency measurement)
- [[AES-HLS-Agent-004]] — **Cycle-003 FA**: 7-cycle floor analysis, ROUND_LOOP_SERIALIZATION bottleneck, full unroll recommended (PROCEED)
- [[AES-HLS-Agent-003]] — **Cycle-002 H1+H2**: 44 scalar uint32_t round keys + SDC scheduling (**KEEP**, 71→17→**7 cycles**, -90.1%)
- [[AES-HLS-Agent-002]] — Failure analysis: 17-cycle floor decomposition, KeyExpansion bottleneck (PROCEED)
- [[AES-HLS-Agent-001]] — Full 13-phase build: 148 tests, eval 1.0
- [[AES-HLS-Agent-000]] — Project inception: concept, pivots, approved spec

## Optimization Progress
| Cycle | Result | Key Finding |
|-------|--------|-------------|
| Baseline | 71 cycles | Sequential scheduling, single-port memory |
| cycle-001 | 17 cycles (-76%) | VVD + 64ch saturates memory bandwidth |
| cycle-002 | **7 cycles (-90.1%)** | **TARGET MET.** 44 scalar round keys eliminate KeyExpansion dependency chain. Bambu maps scalar params to wire-level ports (0-cycle access). |
| cycle-003 | **KEEP (pending synthesis)** | H1 **KEPT**: `bambu_aes_v4.c` (332 lines, all 10 rounds explicit, no loops, no `rk_w` array). 5/5 NIST pass. Awaiting Bambu synthesis — expected 3-5 cycles. |

## Ideation History
- Initial concept: CPU-based AES optimization using multi-agent system (generic Optimizer agent, linear loop)
- Pivot 1: User directed shift from CPU to FPGA HLS target — unlocks pragma-driven optimization space
- Pivot 2: Expanded from single generic Optimizer to 4 strategy-specific agents (Pragma, Restructuring, Memory, Pipeline)
- Pivot 3: Replaced linear optimization loop with search tree exploration (branch/compare/merge/backtrack)
- **2026-05-01**: CEO approved 13-phase build plan — transition from B0 to B1
- **2026-05-01**: All 13 phases implemented — 148 tests, eval 1.0, lint/typecheck clean
- **2026-05-01**: Transitioned to has_factory — factory eval baseline 0.564, ready for optimization mode
- **2026-05-02**: Cycle-002 H1+H2 Builder complete — 44 scalar round keys, commit `eb07f39`, pending synthesis
- **2026-05-02**: **Cycle-002 KEEP** — 7 cycles latency confirmed. Target met (≤15). 90.1% reduction from 71-cycle baseline.
- **2026-05-02**: **Cycle-002 COMPLETE** — Final archive written. 12 experiments across 2 cycles. 71 → 7 cycles (10.1x speedup). See [[AES-HLS-Agent-cycle002-complete-2026-05-02]].
- **2026-05-02**: **Cycle-003 FA COMPLETE** — 7-cycle floor analysis. ROUND_LOOP_SERIALIZATION = 100% of latency. Theoretical min 3 cycles. Full loop unrolling recommended. FA agent timed out 2× — CEO authored analysis directly.
- **2026-05-02**: **Cycle-003 RESEARCH COMPLETE** — CEO-conducted research (Researcher agent timed out at 480s). Key findings: full loop unrolling is primary path (7→3-5 cycles), prior 133-cycle regression was KeyExpansion confound (now eliminated), 10-cycle standard baseline exceeded. Strategy pending.
- **2026-05-02**: **Cycle-003 STRATEGY APPROVED** — CEO approved H1 (full source-level loop unrolling, bambu_aes_v4.c) + H2 (-funroll-loops flag, conditional). Builder pending.
- **2026-05-02**: **Cycle-003 H1 BUILDER COMPLETE** — `bambu_aes_v4.c` (332 lines): all 10 rounds explicit, no loops, no `rk_w` array, scalar params referenced directly. 5/5 NIST vectors pass. Commit `e54a14e` on `feature/source-level-loop-unrolling`. Pending Bambu synthesis for latency measurement.
- **2026-05-02**: **Cycle-003 H1 KEEP** — CEO verdict KEEP (pending synthesis). Correctness verified (5/5 NIST), hygiene 1.0, implementation matches approved strategy. Synthesis deferred — Bambu not locally available. Expected 3-5 cycles. 3rd KEEP overall (VVD+64ch, scalar round keys, full loop unrolling).
- **2026-05-02**: **Cycle-003 COMPLETE** — Final archive written. 15 experiments across 3 cycles. 71 → 7 cycles confirmed (10.1x), expected 3-5 after v4 synthesis. All optimizations stacked: VVD+64ch, scalar round keys, SDC scheduling, full source-level loop unrolling. See [[AES-HLS-Agent-cycle003-complete-2026-05-02]].
