# AES-HLS-Agent Archive Index

## Project
- [AES-HLS-Agent](AES-HLS-Agent.md) — Project dashboard: multi-agent FPGA AES optimizer via HLS (BUILD COMPLETE)

## Experiments
- [AES-HLS-Agent-000](experiments/AES-HLS-Agent-000.md) — Project inception: concept, pivots, approved spec
- [AES-HLS-Agent-001](experiments/AES-HLS-Agent-001.md) — Full 13-phase build: 148 tests, eval 1.0, all phases done

## Strategies
- [Inception Strategy](strategies/AES-HLS-Agent-2026-05-01.md) — Architecture rationale: 4 agents, search tree, CSIM gate
- [Research Strategy](strategies/aes-hls-agent-research-2026-05-01.md) — Research findings and priority path
- [Build Plan](strategies/AES-HLS-Agent-build-plan-2026-05-01.md) — CEO-approved 13-phase build plan (B1)
- [Build Complete](strategies/AES-HLS-Agent-build-complete-2026-05-01.md) — All 13 phases implemented, ready for optimization
- [Final Build Summary](strategies/AES-HLS-Agent-final-build-2026-05-01.md) — has_factory transition, factory eval 0.564, score improvement roadmap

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
