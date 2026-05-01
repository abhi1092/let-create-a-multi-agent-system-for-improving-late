"""Orchestrator — main exploration loop for HLS optimization search tree."""

from __future__ import annotations

import logging
import os
from typing import Any

from src.agents.analyzer import analyze_profiler_report, select_strategies
from src.agents.evaluator import EvaluatorAgent
from src.agents.profiler import run_profiler
from src.agents.validator import ValidatorAgent
from src.search_tree import NodeStatus, SearchTree
from src.snapshot_manager import SnapshotManager

logger = logging.getLogger(__name__)

COST_PER_PROFILER = 0.05
COST_PER_STRATEGY = 0.10
COST_PER_VALIDATOR = 0.02
COST_PER_EVALUATOR = 0.01

CONVERGENCE_WINDOW = 5
CONVERGENCE_THRESHOLD = 0.05


class Orchestrator:
    """Deterministic orchestration loop that drives the multi-agent search.

    No LLM calls happen here — strategy agents make those internally.
    The orchestrator uses UCB1 selection, analyzer recommendations, and
    evaluator verdicts to navigate the search tree.
    """

    def __init__(
        self,
        project_root: str,
        search_tree: SearchTree,
        snapshot_manager: SnapshotManager,
        target_latency: int = 15,
        target_throughput: float = 8.0,
        max_nodes: int = 50,
    ) -> None:
        self.project_root = project_root
        self.tree = search_tree
        self.snapshots = snapshot_manager
        self.target_latency = target_latency
        self.target_throughput = target_throughput
        self.max_nodes = max_nodes

        self._validator = ValidatorAgent()
        self._evaluator = EvaluatorAgent()
        self._total_cost = 0.0
        self._recent_improvements: list[float] = []

    @property
    def total_cost(self) -> float:
        return self._total_cost

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------

    def run_exploration(self) -> dict[str, Any]:
        """Execute the full explore-branch-evaluate loop.

        Returns a summary dict with best node, path from root, and stats.
        """
        self._create_baseline()

        while True:
            done, reason = self._check_termination()
            if done:
                logger.info("Termination: %s", reason)
                break

            leaf = self.tree.select_ucb1()
            if leaf is None:
                logger.info("Termination: no expandable leaf")
                break

            source_dir = self._prepare_source(leaf.node_id)
            profiler_report = run_profiler(source_dir, self.tree, leaf.node_id)
            self._total_cost += COST_PER_PROFILER

            strategies = analyze_profiler_report(
                profiler_report, self.tree, leaf.node_id,
            )
            if not strategies:
                strategies = select_strategies(leaf.node_id, self.tree, max_branches=2)
            strategies = strategies[:2]

            for strategy in strategies:
                if self.tree.size >= self.max_nodes:
                    break
                self._branch(leaf.node_id, strategy, source_dir, profiler_report)

        best = self.tree.get_best_node()
        best_path: list[dict[str, Any]] = []
        if best is not None:
            best_path = [
                {"node_id": n.node_id, "strategy_agent": n.strategy_agent}
                for n in reversed(self.tree.get_path_to_root(best.node_id))
            ]

        return {
            "best_node_id": best.node_id if best else None,
            "best_metrics": best.metrics if best else {},
            "best_path": best_path,
            "total_nodes": self.tree.size,
            "total_cost": round(self._total_cost, 4),
            "tree_summary": self.tree.summary(),
        }

    # ------------------------------------------------------------------
    # Baseline
    # ------------------------------------------------------------------

    def _create_baseline(self) -> None:
        hls_dir = os.path.join(self.project_root, "hls")
        source_files: dict[str, str] = {}
        if os.path.isdir(hls_dir):
            for fname in os.listdir(hls_dir):
                fpath = os.path.join(hls_dir, fname)
                if os.path.isfile(fpath):
                    with open(fpath) as f:
                        source_files[fname] = f.read()

        snapshot_hash = self.snapshots.save_snapshot(0, source_files) if source_files else "empty"

        profiler_report = run_profiler(self.project_root, self.tree, 0)
        self._total_cost += COST_PER_PROFILER

        metrics = profiler_report.get("overall_metrics", {})
        self.tree.add_node(
            parent_id=None,
            code_snapshot=snapshot_hash,
            strategy_agent="baseline",
            hypothesis="Initial AES-128 implementation",
            metrics=metrics,
        )

    # ------------------------------------------------------------------
    # Branch
    # ------------------------------------------------------------------

    def _branch(
        self,
        parent_id: int,
        strategy: str,
        source_dir: str,
        profiler_report: dict[str, Any],
    ) -> int | None:
        """Run a strategy agent, validate, evaluate, and add node."""
        agent_result = self._run_strategy_agent(
            strategy, source_dir, profiler_report, parent_id,
        )
        self._total_cost += COST_PER_STRATEGY

        modified_files = agent_result.get("modified_files", {})
        hypothesis = agent_result.get("hypothesis", strategy)

        node_id = self.tree.size
        snapshot_hash = (
            self.snapshots.save_snapshot(node_id, modified_files)
            if modified_files
            else "empty"
        )

        work_dir = self._prepare_source(parent_id)
        for fname, content in modified_files.items():
            fpath = os.path.join(work_dir, fname)
            os.makedirs(os.path.dirname(fpath), exist_ok=True)
            with open(fpath, "w") as f:
                f.write(content)

        validation = self._validator.validate(work_dir)
        self._total_cost += COST_PER_VALIDATOR

        if not validation["csim_pass"]:
            new_id = self.tree.add_node(
                parent_id=parent_id,
                code_snapshot=snapshot_hash,
                strategy_agent=strategy,
                hypothesis=hypothesis,
                status=NodeStatus.REJECTED_CSIM,
                decision="CSIM failed",
            )
            self.tree.backpropagate(new_id, 0.0)
            return new_id

        if not validation["csynth_pass"]:
            new_id = self.tree.add_node(
                parent_id=parent_id,
                code_snapshot=snapshot_hash,
                strategy_agent=strategy,
                hypothesis=hypothesis,
                status=NodeStatus.REJECTED_CSYNTH,
                decision="CSYNTH failed",
            )
            self.tree.backpropagate(new_id, 0.0)
            return new_id

        node_metrics = validation.get("metrics", {})
        parent_node = self.tree.get_node(parent_id)
        parent_metrics = parent_node.metrics if parent_node else {}

        eval_result = self._evaluator.evaluate(node_metrics, parent_metrics, self.tree)
        self._total_cost += COST_PER_EVALUATOR

        new_id = self.tree.add_node(
            parent_id=parent_id,
            code_snapshot=snapshot_hash,
            strategy_agent=strategy,
            hypothesis=hypothesis,
            metrics=node_metrics,
            decision=eval_result["verdict"],
        )

        reward = eval_result["composite_score"]
        self.tree.backpropagate(new_id, reward)

        improvement = 0.0
        parent_score = eval_result.get("parent_composite_score", 0.0)
        if parent_score > 0:
            improvement = (reward - parent_score) / parent_score
        self._recent_improvements.append(improvement)

        if eval_result["verdict"] == "regression":
            self.tree.prune_subtree(new_id, reason="Regression vs parent")

        return new_id

    # ------------------------------------------------------------------
    # Strategy agent dispatch
    # ------------------------------------------------------------------

    def _run_strategy_agent(
        self,
        strategy: str,
        source_dir: str,
        profiler_report: dict[str, Any],
        node_id: int,
    ) -> dict[str, Any]:
        from src.agents.memory_agent import run_memory
        from src.agents.pipeline_agent import run_pipeline
        from src.agents.pragma_agent import run_pragma
        from src.agents.restructuring_agent import run_restructuring

        dispatch = {
            "pragma": run_pragma,
            "restructuring": run_restructuring,
            "memory": run_memory,
            "pipeline": run_pipeline,
        }
        runner = dispatch.get(strategy)
        if runner is None:
            return {"hypothesis": f"unknown strategy: {strategy}", "modified_files": {}}
        return runner(source_dir, profiler_report, self.tree, node_id)

    # ------------------------------------------------------------------
    # Termination
    # ------------------------------------------------------------------

    def _check_termination(self) -> tuple[bool, str]:
        """Check all four termination conditions."""
        best = self.tree.get_best_node()
        if best is not None:
            latency = best.metrics.get("latency_cycles")
            throughput = best.metrics.get("throughput_gbps")
            if (
                isinstance(latency, (int, float))
                and latency <= self.target_latency
                and isinstance(throughput, (int, float))
                and throughput >= self.target_throughput
            ):
                return True, "target_met"

        if self.tree.size >= self.max_nodes:
            return True, "budget_exhausted"

        if not self.tree.get_leaf_nodes(include_pruned=False):
            return True, "all_leaves_pruned"

        if len(self._recent_improvements) >= CONVERGENCE_WINDOW:
            window = self._recent_improvements[-CONVERGENCE_WINDOW:]
            if all(abs(imp) < CONVERGENCE_THRESHOLD for imp in window):
                return True, "convergence"

        return False, ""

    # ------------------------------------------------------------------
    # Source preparation
    # ------------------------------------------------------------------

    def _prepare_source(self, node_id: int) -> str:
        """Restore a node's snapshot into a temporary working directory."""
        work_dir = os.path.join(self.project_root, ".orchwork", f"node_{node_id}")
        try:
            self.snapshots.restore_snapshot(node_id, work_dir)
        except FileNotFoundError:
            os.makedirs(work_dir, exist_ok=True)
        return work_dir

    # ------------------------------------------------------------------
    # Merge (experimental)
    # ------------------------------------------------------------------

    def _try_merge(self, node_a_id: int, node_b_id: int) -> int | None:
        """Attempt to merge two sibling snapshots.

        Combines modified files from both nodes. If validation passes,
        a new MERGED node is added. Returns the new node id or None.
        """
        node_a = self.tree.get_node(node_a_id)
        node_b = self.tree.get_node(node_b_id)
        if node_a is None or node_b is None:
            return None
        if node_a.parent_id != node_b.parent_id:
            return None

        try:
            files_a = self.snapshots.load_snapshot(node_a_id)
            files_b = self.snapshots.load_snapshot(node_b_id)
        except FileNotFoundError:
            return None

        merged_files = {**files_a, **files_b}
        merge_node_id = self.tree.size
        snapshot_hash = self.snapshots.save_snapshot(merge_node_id, merged_files)

        work_dir = self._prepare_source(merge_node_id)
        validation = self._validator.validate(work_dir)
        self._total_cost += COST_PER_VALIDATOR

        if not validation["csim_pass"] or not validation["csynth_pass"]:
            return None

        parent_id = node_a.parent_id
        metrics = validation.get("metrics", {})
        new_id = self.tree.add_node(
            parent_id=parent_id,
            code_snapshot=snapshot_hash,
            strategy_agent="merge",
            hypothesis=f"merge of nodes {node_a_id} and {node_b_id}",
            metrics=metrics,
        )

        node_a.status = NodeStatus.MERGED
        node_b.status = NodeStatus.MERGED
        return new_id
