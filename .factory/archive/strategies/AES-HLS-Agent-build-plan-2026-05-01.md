---
tags:
  - factory
  - strategy
  - AES-HLS-Agent
date: 2026-05-01
source: factory-archivist
phase: B1
status: CEO-approved
---

# Strategy: AES-HLS-Agent Build Plan — 2026-05-01

## CEO Verdict

**PROCEED — PLAN APPROVED**

The 13-phase plan was reviewed and approved by the CEO. Key feedback:
- Well-structured with clear dependencies, acceptance criteria per phase, and parallelization opportunities
- Phase 1 correctly starts with scaffold + eval harness
- Each phase is one PR's worth of work
- Builder must create mock `ap_int.h` headers in Phase 2 for offline `g++` compilation
- AES byte layout (column-major `ap_uint<128>`) is the highest-risk correctness concern
- NIST test vectors from research report to be used verbatim

## 13-Phase Build Plan

### Dependency Graph

```
Phase 1: Scaffold + Eval
    |
    +-- Phase 2: Baseline AES-128 HLS Code
    |       |
    |       +-- Phase 3: CSIM Testbench + NIST Test Vectors
    |               |
    |               +-- Phase 4: HLS Tcl Scripting + Makefile HLS Targets
    |
    +-- Phase 5: CSYNTH Report Parser (Python)
    |
    +-- Phase 6: Search Tree + Snapshot Manager
    |
    +-- Phase 7: Agent Base Framework
            |
            +-- Phase 8: Profiler Agent
            |       |
            +-- Phase 9: Strategy Agents (Pragma, Restructuring, Memory, Pipeline)
            |       |
            +-- Phase 10: Validator + Evaluator Agents
                    |
                    +-- Phase 11: Orchestrator + Analyzer
                            |
                            +-- Phase 12: CLI Entry Point (run.py)
                                    |
                                    +-- Phase 13: Integration + End-to-End Tests
```

### Phase Summary

| Phase | Files | Key Deliverable | Depends On |
|-------|-------|-----------------|------------|
| 1 | 8-10 | Scaffold, eval harness, CLAUDE.md, pyproject.toml, Makefile | — |
| 2 | 3 | Baseline AES-128 HLS C++ (no optimization pragmas) + mock ap_int.h | 1 |
| 3 | 2 | CSIM testbench + NIST SP 800-38A test vectors (FIXED surface) | 2 |
| 4 | 3 | Vitis HLS Tcl scripting + Makefile HLS targets | 3 |
| 5 | 3 | CSYNTH XML report parser (Python) | 1 |
| 6 | 4 | Search tree refinement + snapshot manager + tests | 1 |
| 7 | 2 | Agent base framework (run_agent loop, tool definitions) | 1 |
| 8 | 2 | Profiler agent | 5, 7 |
| 9 | 5 | Strategy agents: Pragma, Restructuring, Memory, Pipeline | 7 |
| 10 | 4 | Validator + Evaluator agents | 8, 9 |
| 11 | 3 | Orchestrator + Analyzer (search tree navigation, UCB1) | 10 |
| 12 | 2 | CLI entry point (run.py with all flags) | 11 |
| 13 | 4+ | Integration tests, E2E tests, final calibration | 12 |

**Total: ~45 files across 13 phases**

### Parallelization Opportunities

- Phases 2-4 (C++ HLS code) independent from Phases 5-7 (Python infrastructure)
- Phases 5, 6, 7 depend only on Phase 1 and can build in parallel
- Phase 8 needs Phases 5 + 7; Phase 9 needs only Phase 7

### Key Technical Decisions

1. **Python 3.11+** — dataclass features, typing improvements
2. **Direct Anthropic SDK** — no heavyweight agent frameworks
3. **Ruff + mypy** — fast linting, strict type checking
4. **`ap_uint<128>` for all 128-bit data** — native XOR, clean synthesis
5. **Column-major byte layout** — bits [7:0] = s[0][0], bits [15:8] = s[1][0]
6. **Mock `ap_int.h` headers** — enables offline `g++ -fsyntax-only` compilation
7. **CSIM hard gate** — all optimizations must pass NIST test vectors
8. **Claude Sonnet for specialists, Claude Opus for Orchestrator**
9. **50-node search budget, ~$25 total API cost**
10. **Separate KeyExpansion from encrypt** — enables Pipeline Agent overlap

### Risk Factors (from CEO review)

1. **AES correctness**: Column-major byte layout in `ap_uint<128>` is most error-prone
2. **HLS proxy compilation**: `g++ -fsyntax-only` with mock headers is imperfect proxy for Vitis HLS
3. **Agent prompt quality**: Strategy agent prompts must encode deep HLS domain knowledge
4. **Phase count**: 13 phases is high but justified by system complexity

### Deferred Items (Human Intervention Only)

1. Vitis HLS installation (~300GB, Linux/Docker)
2. ANTHROPIC_API_KEY provisioning
3. Physical FPGA deployment (v1 uses CSYNTH reports as ground truth)

### Builder Instructions

1. Start with Phase 1
2. Create mock `ap_int.h` headers in Phase 2
3. Follow column-major AES byte layout exactly per research-impl.md
4. Use NIST test vectors from research report verbatim
5. Testbench files (Phase 3) are FIXED surfaces — never modify to make tests pass

## Links

- [[AES-HLS-Agent]] — project dashboard
- [[AES-HLS-Agent-2026-05-01]] — inception strategy (architecture rationale)
- [[aes-hls-agent-research-2026-05-01]] — research findings and sources
