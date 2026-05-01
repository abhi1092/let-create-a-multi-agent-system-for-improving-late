---
tags:
  - factory
  - strategy
  - AES-HLS-Agent
date: 2026-05-01
source: factory-archivist
---

# Strategy: AES-HLS-Agent — 2026-05-01

## Inception Strategy

### Core Approach
Multi-agent search tree exploration of HLS optimization space for AES-128 ECB on FPGA.

### Why This Architecture
1. **4 strategy agents over 1 generic optimizer**: LIFT (arXiv:2504.21187) demonstrated that pragma-specific optimization outperforms general-purpose by 3.52x over AutoDSE. Specializing agents mirrors this finding — each agent has deep domain knowledge in its optimization category.

2. **Search tree over linear loop**: ACCLAIM showed iterative refinement outperforms parallel sampling, but a single linear path can get stuck. The search tree extends this — still iterative per branch, but can explore multiple promising paths and cross-pollinate via merging.

3. **CSIM as hard correctness gate**: Every node in the search tree must pass CSIM against NIST SP 800-38A test vectors. Correctness is non-negotiable for cryptographic implementations.

4. **No hardware required**: Vitis HLS CSIM + CSYNTH provide correctness verification and performance metrics entirely in software. This enables rapid iteration without FPGA board access.

### Target Metrics
- Latency: 130 cycles → ≤15 cycles (8.7x reduction)
- Throughput: ~1 Gbps → ≥8.0 Gbps (8x improvement)
- Resource utilization: stay under 80% of Alveo U200 capacity

### Risk Assessment
- **Vitis HLS availability**: Linux-only, Docker image is ~300GB. User environment TBD.
- **API cost**: 50-node budget at ~$0.35/node + Orchestrator = ~$25. Manageable.
- **Search tree depth**: Max 8 levels. Deeper = diminishing returns.
- **LLM pragma generation**: LLMs may hallucinate invalid HLS pragmas. Validator catches this via CSYNTH errors.

### Key Research Informing Strategy
| Paper | Key Takeaway | How Applied |
|---|---|---|
| ACCLAIM | Iterative refinement > parallel sampling | Search tree with per-branch iteration |
| LIFT | Pragma-specific agents outperform generic | 4 specialized strategy agents |
| TimelyHLS | Compiler feedback improves LLM suggestions | Profiler feeds CSYNTH reports to agents |
| Vitis Security Lib | Reference AES HLS with `ap_uint<128>` | Architecture template for baseline |
| FPGA AES surveys | Pipelining achieves ~11 cycle latency | Sets target and validates feasibility |

### User Refinements During Ideation
1. Pivoted from CPU optimization to FPGA HLS — fundamentally changed the optimization surface from compiler flags/intrinsics to HLS pragmas and code restructuring
2. Expanded from single Optimizer to 4 strategy agents — each agent specializes in a distinct HLS optimization category
3. Added search tree exploration — enables branching, comparison, merging, and backtracking instead of linear iteration
4. Specified model allocation — Sonnet for specialist agents (cost-efficient), Opus for Orchestrator (complex reasoning)
