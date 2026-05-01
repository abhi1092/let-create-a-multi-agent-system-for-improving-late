---
tags:
  - factory
  - research
  - aes-hls-agent
project: aes-hls-agent
date: 2026-05-01
source: factory-archivist
---

# Research Findings: AES-HLS Multi-Agent System — 2026-05-01

## CEO Verdict
**PROCEED** — Research deemed thorough and directly actionable across all 9 required areas.

## Key Implementation Decisions

### Architecture
- **ap_uint<128>** for all 128-bit data (not byte arrays) — native XOR, clean synthesis to 128-bit wires
- **Separate helper functions** (SubBytes, ShiftRows, MixColumns, AddRoundKey) each with `#pragma HLS inline` — gives Restructuring and Pipeline agents clear manipulation targets
- **Pre-computed key expansion** into `ap_uint<128> roundKeys[11]` — decouples key schedule from data path, enables key reuse

### Baseline Strategy
- Minimal pragmas in baseline (only `#pragma HLS INTERFACE`) — creates maximum optimization headroom (~130 cycles down to ~11 target)
- S-box as `static const ap_uint<8> sbox[256]` without partition pragma — primary target for Memory Agent optimization

### Agent System
- **Direct Anthropic SDK** (`anthropic.Anthropic()`) with explicit 30-line `run_agent()` loop — no heavyweight framework per spec
- **Model split**: `claude-opus-4-6` for Orchestrator (complex reasoning), `claude-sonnet-4-6` for all specialist agents (cost-efficient at ~$0.35/node)
- **UCB1 selection** with `C = sqrt(2)` and strategy diversity bonus for search tree exploration

### Infrastructure
- **JSON search tree** (not database) — bounded at ≤50 nodes, append-only, human-readable
- **CSYNTH XML parsing** with XPath + normalization for DSP48E/DSP variants and "?" latency values
- **Makefile wrapping Tcl** — agents call HLS tools via `subprocess` through make targets
- **NIST SP 800-38A** test vectors (4 ECB blocks + FIPS 197 Appendix B) fully specified for testbench

### Composite Scoring
Weighted multi-objective: latency (40%), II (20%), throughput (25%), LUT/FF/BRAM/DSP (15% combined). Negative weights for lower-is-better metrics, normalized to [0,1].

## Artifacts Produced During Research
- `src/search_tree.py` — SearchNode, SearchTree with UCB1/Pareto/save-load/visualize
- `eval/score.py` — evaluation harness (starting point, needs Builder refinement)
- Full Tcl template, Makefile, C++ test vector header, Python report parser pattern

## Priority Path Forward (from CEO review)
1. Phase 1: scaffold, baseline AES-128 HLS code, CSIM testbench, Makefile/Tcl, eval harness
2. Phase 2+: Profiler + Pragma Agent first (simplest), then Orchestrator + search tree, then remaining agents
3. CSYNTH report parser is critical infrastructure — needed before any agent can function
