---
tags:
  - factory
  - research
  - aes-hls-agent
  - search-tree
  - mcts
title: "Search Tree Design with UCB1 Selection"
date: 2026-05-01
source: factory-archivist
---

# Search Tree Design with UCB1 Selection

## Summary

MCTS-inspired search tree for HLS optimization space exploration. Already implemented at `src/search_tree.py` during research phase.

## Core Classes

- **`NodeStatus`** enum: `valid`, `rejected_csim`, `rejected_csynth`, `pruned`, `merged`
- **`SearchNode`** dataclass: `node_id`, `parent_id`, `code_snapshot`, `strategy_agent`, `hypothesis`, `metrics`, `composite_score`, `status`, `children`, `decision`, `timestamp`, `visit_count`, `total_reward`
- **`SearchTree`** class: Full CRUD + selection + serialization

## Composite Scoring

Normalized [0,1] with configurable ranges. Negative weights = lower is better.

| Metric | Weight | Direction |
|--------|--------|-----------|
| latency_cycles | -0.40 | Lower better |
| ii | -0.20 | Lower better |
| throughput_gbps | +0.25 | Higher better |
| luts | -0.05 | Lower better |
| ffs | -0.05 | Lower better |
| brams | -0.03 | Lower better |
| dsps | -0.02 | Lower better |

## UCB1 Selection

Standard UCT: `w_i/n_i + C * sqrt(ln(N) / n_i)` with `C = sqrt(2)`. Bonus of 0.5 for untried strategy agents. Unvisited nodes get infinite UCB (explore-first).

## Key Operations

`add_node`, `get_best_node`, `select_ucb1`, `backpropagate`, `prune_subtree`, `pareto_frontier`, `save/load` (JSON), `visualize` (ASCII), `summary`.

## Links

- [[aes-hls-agent]]
- Implemented: `src/search_tree.py`
- Research file: `.factory/strategy/research-impl.md` Section 5
