---
tags:
  - factory
  - source
  - AES-HLS-Agent
  - HLS
  - pragma
source: factory-archivist
date: 2026-05-01
---

# Source: LIFT — LLM + GNN for HLS Pragma Insertion

**Paper**: [arXiv:2504.21187](https://arxiv.org/abs/2504.21187)
**Date**: April 2025

## Summary
Combines LLM with Graph Neural Network fine-tuning for HLS pragma insertion. Achieves 3.52x speedup over AutoDSE, 2.16x over HARP, 66x over GPT-4o.

## Key Findings
- Pragma-specific optimization vastly outperforms general-purpose approaches
- GNN fine-tuning on HLS design space helps predict optimal pragma configurations
- General LLMs (GPT-4o) are 66x worse than specialized approaches at HLS pragma insertion

## Relevance to AES-HLS-Agent
- **Primary justification for 4 strategy-specific agents** — specialization beats generalization for HLS optimization
- Our Pragma Agent is directly inspired by this finding
- We don't use GNN fine-tuning but compensate with domain-specific prompting and iterative search tree exploration
