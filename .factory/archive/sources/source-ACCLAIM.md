---
tags:
  - factory
  - source
  - AES-HLS-Agent
  - multi-agent
source: factory-archivist
date: 2026-05-01
---

# Source: ACCLAIM — Compiler-LLM Cooperation

**Paper**: [arXiv:2604.04238](https://arxiv.org/abs/2604.04238)
**Code**: [GitHub](https://github.com/amazon-science/acclaim)
**Authors**: Amazon Science, April 2025

## Summary
Multi-level agent system for code optimization. Guiding Agent orchestrates level-specific agents operating at C source, LLVM IR, and x86 assembly. Up to 1.25x speedup over `clang -O3`.

## Key Findings
- **Iterative refinement outperforms parallel sampling** — resources better spent iterating on one solution than trying many independently
- Performance improves with higher compute budget
- Built on AWS Strands Framework using Claude 3.7 Sonnet via Amazon Bedrock
- Each agent run limited to 1 hour
- Evaluated on Project CodeNet C programs

## Relevance to AES-HLS-Agent
- Search tree design is inspired by this finding: per-branch iteration is iterative refinement, while branching enables some parallel exploration
- Architecture pattern: specialization by abstraction level → we specialize by optimization strategy instead
- Direct SDK usage (no heavyweight framework) matches our approach
