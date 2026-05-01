# Distiller Agent Output

- **timestamp:** 2026-05-01T17:40:37Z
- **exit_code:** 0

---

The refined spec is written to `.factory/idea.md`. Here's what changed:

**Strategy-Based Specialist Agents**: The single Optimizer is replaced by 4 specialists — **Pragma Agent** (HLS directive insertion/tuning), **Restructuring Agent** (code-level transformations), **Memory Agent** (array partitioning, BRAM/register selection, data layout), and **Pipeline Agent** (dataflow decomposition, FIFO sizing, task-level parallelism). Each has a clearly bounded domain to keep the search tree interpretable.

**Systematic Tree Search**: The linear optimization loop is replaced by a search tree where the Orchestrator can BRANCH (try multiple strategies from the same baseline), COMPARE (rank children), MERGE (combine successful strategies from sibling branches), and BACKTRACK (prune dead ends). The tree is tracked in `results/search_tree.json` with per-node metrics, and code snapshots are stored in `snapshots/` for any-node restoration.

**Budget**: 50-node tree (up from 15 cycles) at ~$25 total. Per-node cost drops to $0.35 because strategy agents are more focused. Opus is reserved for the Orchestrator's search tree reasoning.
