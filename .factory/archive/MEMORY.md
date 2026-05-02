# AES-HLS-Agent Archive Index

## Project
- [AES-HLS-Agent](AES-HLS-Agent.md) — Project dashboard: multi-agent FPGA AES optimizer via HLS (7 cycles, TARGET MET, cycle-003 COMPLETE, v4 pending synthesis)

## Experiments
- [AES-HLS-Agent-000](experiments/AES-HLS-Agent-000.md) — Project inception: concept, pivots, approved spec
- [AES-HLS-Agent-001](experiments/AES-HLS-Agent-001.md) — Full 13-phase build: 148 tests, eval 1.0, all phases done
- [AES-HLS-Agent-002](experiments/AES-HLS-Agent-002.md) — Failure analysis: 17-cycle floor, KeyExpansion bottleneck (59%), intervention plan
- [AES-HLS-Agent-003](experiments/AES-HLS-Agent-003.md) — Cycle-002 H1+H2: 44 scalar round keys + SDC flags (KEEP, 71→17→7 cycles, -90.1%)
- [AES-HLS-Agent-005](experiments/AES-HLS-Agent-005.md) — Cycle-003 H1 KEEP: full loop unrolling, bambu_aes_v4.c (332 lines, 5/5 NIST, KEEP pending synthesis)
- [AES-HLS-Agent-004](experiments/AES-HLS-Agent-004.md) — Cycle-003 FA: 7-cycle floor analysis, ROUND_LOOP_SERIALIZATION, full unroll recommended (PROCEED)

## Strategies
- [Inception Strategy](strategies/AES-HLS-Agent-2026-05-01.md) — Architecture rationale: 4 agents, search tree, CSIM gate
- [Research Strategy](strategies/aes-hls-agent-research-2026-05-01.md) — Research findings and priority path
- [Build Plan](strategies/AES-HLS-Agent-build-plan-2026-05-01.md) — CEO-approved 13-phase build plan (B1)
- [Build Complete](strategies/AES-HLS-Agent-build-complete-2026-05-01.md) — All 13 phases implemented, ready for optimization
- [Final Build Summary](strategies/AES-HLS-Agent-final-build-2026-05-01.md) — has_factory transition, factory eval 0.564, score improvement roadmap
- [Cycle-002 Complete](strategies/AES-HLS-Agent-cycle002-complete-2026-05-02.md) — FINAL: 71->7 cycles (90.1%, 10.1x), target met, learnings documented
- [Cycle-002 Approved Plan](strategies/AES-HLS-Agent-cycle002-approved-2026-05-02.md) — CEO APPROVED: 44 scalar uint32_t round keys + SDC flags, target 6-8 cycles
- [Cycle-002 Interventions](strategies/AES-HLS-Agent-cycle002-interventions-2026-05-01.md) — Pre-computed keys (primary), T-tables (secondary), internal-memory constraint
- [Cycle-003 Failure Analysis](strategies/AES-HLS-Agent-cycle003-failure-analysis-2026-05-02.md) — 7-cycle floor: ROUND_LOOP_SERIALIZATION (100%), theoretical min 3 cycles, full unroll recommended
- [Cycle-003 Approved Plan](strategies/AES-HLS-Agent-cycle003-approved-2026-05-02.md) — CEO APPROVED: H1 full loop unrolling + H2 -funroll-loops flag (conditional)
- [Cycle-003 Complete](strategies/AES-HLS-Agent-cycle003-complete-2026-05-02.md) — FINAL: 15 experiments, 3 cycles, 71→7 (expected 3-5), all optimizations stacked

## Sources
- [ACCLAIM](sources/source-ACCLAIM.md) — Iterative refinement outperforms parallel sampling (Amazon Science)
- [LIFT](sources/source-LIFT.md) — Pragma-specific LLM optimization 3.52x over AutoDSE
- [TimelyHLS](sources/source-TimelyHLS.md) — Timing-aware LLM HLS with compiler feedback
- [Vitis Security Library](sources/source-Vitis-Security-Library.md) — Xilinx reference AES HLS implementation
- [FPGA AES Survey](sources/source-FPGA-AES-Survey.md) — FPGA AES performance landscape (57 Mbps–742 Gbps)
- [AES-128 Code Structure](sources/aes128-hls-code-structure.md) — Baseline C++ design with ap_uint<128>
- [Tcl Scripting](sources/tcl-scripting-patterns.md) — Vitis HLS Tcl automation patterns
- [CSYNTH XML Parsing](sources/csynth-xml-parsing.md) — Report parser XPaths and edge cases
- [Anthropic SDK Patterns](sources/anthropic-sdk-agent-patterns.md) — Agentic loop, multi-agent orchestration
- [NIST Test Vectors](sources/nist-test-vectors.md) — AES-128 ECB test vectors (SP 800-38A + FIPS 197)
- [Build System](sources/build-system-patterns.md) — Makefile + Tcl + Python subprocess integration
- [Search Tree Design](sources/search-tree-design.md) — UCB1, composite scoring, SearchNode dataclass
- [Technical Decisions](sources/technical-decisions.md) — 10 foundational architecture decisions
- [Bambu Memory Model](sources/source-bambu-memory-model.md) — Scalar=wire (0 cycles), array=external memory (2+ cycles)
- [Pre-Computed Round Keys](sources/source-precomputed-round-keys.md) — Eliminate 10-cycle KeyExpansion via 11 scalar params (expected 6-8 cycles)
- [T-Table AES](sources/source-ttable-aes.md) — 4 lookup tables merge SubBytes+ShiftRows+MixColumns (secondary, 11-14 cycles)
- [Bambu Scheduling Flags](sources/source-bambu-scheduling-flags.md) — SDC/pipelining flags: 0-1 cycle impact for AES
- [Loop Unrolling Analysis](sources/source-loop-unrolling-analysis.md) — Full unroll primary path 7→3 cycles; prior 133-cycle regression was KeyExpansion confound
- [10-Cycle Pipelined AES](sources/source-10cycle-pipelined-aes.md) — MDPI 2020: 10 cycles is standard baseline; our 7-cycle result exceeds it
