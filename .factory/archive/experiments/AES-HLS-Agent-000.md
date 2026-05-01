---
tags:
  - factory
  - experiment
  - AES-HLS-Agent
  - inception
project: AES-HLS-Agent
experiment_id: 000
verdict: inception
date: 2026-05-01
source: factory-archivist
---

# AES-HLS-Agent — Project Inception

## Concept
A multi-agent system using 4 strategy-specific LLM agents (Pragma, Restructuring, Memory, Pipeline) to explore a search tree of HLS optimizations for AES-128 ECB on Vitis HLS, targeting 10x latency reduction (130 → ≤15 clock cycles).

## Ideation Journey

### Initial Concept
User's original idea: multi-agent system for improving AES latency. Initial research covered CPU-side AES optimization (T-tables, bitslicing, AES-NI, SIMD) and multi-agent code optimization systems (ACCLAIM, PIE, POLO, MARCO).

### Pivot 1: CPU → FPGA HLS
User directed a fundamental shift from CPU optimization to FPGA via High-Level Synthesis. This changed the optimization surface entirely:
- **Before**: compiler flags, intrinsics, assembly-level transforms
- **After**: HLS pragma insertion, code restructuring for synthesis, memory architecture

Follow-up research covered Vitis HLS, Xilinx Security Library, LIFT, TimelyHLS, and FPGA AES performance surveys.

### Pivot 2: Single Optimizer → 4 Strategy Agents
Grounded in LIFT's finding (3.52x speedup from pragma-specific optimization), the single generic Optimizer agent was replaced with:
1. **Pragma Agent** — HLS directive insertion and tuning
2. **Restructuring Agent** — code-level transforms for HLS friendliness
3. **Memory Agent** — memory architecture optimization (partitioning, port conflicts)
4. **Pipeline Agent** — task-level parallelism and dataflow design

### Pivot 3: Linear Loop → Search Tree
Inspired by ACCLAIM's iterative refinement finding but extending it — instead of a single linear optimization path, the Orchestrator manages a search tree:
- **BRANCH**: try multiple strategy agents from the same code state
- **COMPARE**: rank children by composite score
- **MERGE**: combine synergistic optimizations from different branches
- **BACKTRACK**: abandon failing subtrees
- **TERMINATE**: stop when targets met or budget exhausted

## Approved Specification Summary
- **Target**: AES-128 ECB, Alveo U200
- **Agents**: Profiler, Pragma, Restructuring, Memory, Pipeline, Validator, Evaluator, Orchestrator
- **Search budget**: 50 nodes, max depth 8
- **Cost budget**: ~$25 total
- **Models**: Sonnet for specialists, Opus for Orchestrator
- **Correctness gate**: CSIM with NIST SP 800-38A test vectors
- **No hardware required**: CSYNTH reports as ground truth

## Research Sources
- [[source-ACCLAIM]] — iterative refinement > parallel sampling
- [[source-LIFT]] — pragma-specific optimization 3.52x better than general-purpose
- [[source-TimelyHLS]] — compiler feedback loop for LLM HLS optimization
- [[source-Vitis-Security-Library]] — reference AES HLS implementation
- [[source-FPGA-AES-Survey]] — FPGA AES performance landscape and feasibility bounds
