"""Tests for the orchestrator and analyzer modules."""

from __future__ import annotations

import os
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from src.agents.analyzer import analyze_profiler_report, select_strategies
from src.orchestrator import (
    CONVERGENCE_THRESHOLD,
    CONVERGENCE_WINDOW,
    COST_PER_EVALUATOR,
    COST_PER_PROFILER,
    COST_PER_STRATEGY,
    COST_PER_VALIDATOR,
    Orchestrator,
)
from src.search_tree import NodeStatus, SearchTree
from src.snapshot_manager import SnapshotManager


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

BASELINE_METRICS: dict[str, Any] = {
    "latency_cycles": 130,
    "ii": 10,
    "throughput_gbps": 0.98,
    "luts": 1200,
    "ffs": 900,
    "brams": 2,
    "dsps": 0,
}

IMPROVED_METRICS: dict[str, Any] = {
    "latency_cycles": 45,
    "ii": 5,
    "throughput_gbps": 2.84,
    "luts": 2400,
    "ffs": 1500,
    "brams": 2,
    "dsps": 0,
}

TARGET_MET_METRICS: dict[str, Any] = {
    "latency_cycles": 13,
    "ii": 1,
    "throughput_gbps": 9.85,
    "luts": 8932,
    "ffs": 6120,
    "brams": 0,
    "dsps": 0,
}


def _profiler_report(
    bottleneck_types: list[str] | None = None,
    overall: dict[str, Any] | None = None,
    recommendations: dict[str, Any] | None = None,
) -> dict[str, Any]:
    bots = [{"type": t, "severity": "high"} for t in (bottleneck_types or [])]
    return {
        "overall_metrics": overall or dict(BASELINE_METRICS),
        "bottlenecks": bots,
        "stage_breakdown": {},
        "recommendations": recommendations or {},
    }


def _make_orchestrator(
    tmp_path: str,
    tree: SearchTree | None = None,
    max_nodes: int = 50,
    target_latency: int = 15,
    target_throughput: float = 8.0,
) -> Orchestrator:
    t = tree or SearchTree()
    snap = SnapshotManager(os.path.join(tmp_path, "snapshots"))
    return Orchestrator(
        project_root=tmp_path,
        search_tree=t,
        snapshot_manager=snap,
        target_latency=target_latency,
        target_throughput=target_throughput,
        max_nodes=max_nodes,
    )


# ---------------------------------------------------------------------------
# Analyzer tests
# ---------------------------------------------------------------------------

class TestAnalyzer:
    def test_pragma_from_loop_latency(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=BASELINE_METRICS)
        report = _profiler_report(bottleneck_types=["loop_latency"])
        result = analyze_profiler_report(report, tree, 0)
        assert "pragma" in result

    def test_restructuring_from_non_inlined(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=BASELINE_METRICS)
        report = _profiler_report(bottleneck_types=["non_inlined"])
        result = analyze_profiler_report(report, tree, 0)
        assert "restructuring" in result

    def test_memory_from_port_conflict(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=BASELINE_METRICS)
        report = _profiler_report(bottleneck_types=["memory_port"])
        result = analyze_profiler_report(report, tree, 0)
        assert "memory" in result

    def test_pipeline_from_no_dataflow(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=BASELINE_METRICS)
        report = _profiler_report(bottleneck_types=["no_dataflow"])
        result = analyze_profiler_report(report, tree, 0)
        assert "pipeline" in result

    def test_filters_tried_strategies(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=BASELINE_METRICS)
        tree.add_node(0, "h2", "pragma", metrics=IMPROVED_METRICS)
        report = _profiler_report(bottleneck_types=["loop_latency"])
        result = analyze_profiler_report(report, tree, 0)
        assert "pragma" not in result

    def test_select_strategies_budget(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=BASELINE_METRICS)
        result = select_strategies(0, tree, max_branches=2)
        assert len(result) <= 2
        assert all(s in ("pragma", "restructuring", "memory", "pipeline") for s in result)


# ---------------------------------------------------------------------------
# Orchestrator tests
# ---------------------------------------------------------------------------

class TestOrchestrator:
    @patch("src.orchestrator.run_profiler")
    def test_baseline_creation(self, mock_profiler: MagicMock, tmp_path: Any) -> None:
        """Creates node 0 with metrics from the profiler."""
        mock_profiler.return_value = _profiler_report(overall=BASELINE_METRICS)

        orch = _make_orchestrator(str(tmp_path), max_nodes=1)
        os.makedirs(os.path.join(str(tmp_path), "hls"), exist_ok=True)
        orch._create_baseline()

        assert orch.tree.size == 1
        node = orch.tree.get_node(0)
        assert node is not None
        assert node.strategy_agent == "baseline"
        assert node.metrics.get("latency_cycles") == 130

    def test_select_ucb1_unvisited_first(self) -> None:
        """UCB1 selects unvisited nodes first (infinite UCB score)."""
        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=BASELINE_METRICS)
        tree.add_node(0, "h2", "pragma", metrics=IMPROVED_METRICS)

        tree.get_node(0).visit_count = 5  # type: ignore[union-attr]
        tree.get_node(0).total_reward = 2.0  # type: ignore[union-attr]

        selected = tree.select_ucb1()
        assert selected is not None
        assert selected.node_id == 1

    @patch("src.orchestrator.run_profiler")
    def test_branch_dispatches_agent(
        self, mock_profiler: MagicMock, tmp_path: Any,
    ) -> None:
        """_branch calls the correct strategy agent."""
        mock_profiler.return_value = _profiler_report(overall=BASELINE_METRICS)

        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=BASELINE_METRICS)

        orch = _make_orchestrator(str(tmp_path), tree=tree)
        snap_dir = os.path.join(str(tmp_path), "snapshots", "node_000")
        os.makedirs(snap_dir, exist_ok=True)
        with open(os.path.join(snap_dir, "aes.cpp"), "w") as f:
            f.write("// placeholder")

        with patch("src.orchestrator.Orchestrator._run_strategy_agent") as mock_agent:
            mock_agent.return_value = {
                "hypothesis": "test pragma",
                "modified_files": {"aes.cpp": "// modified"},
                "strategy": "pragma",
            }
            with patch.object(orch._validator, "validate") as mock_val:
                mock_val.return_value = {
                    "csim_pass": True,
                    "csynth_pass": True,
                    "metrics": IMPROVED_METRICS,
                    "errors": [],
                }
                report = _profiler_report()
                node_id = orch._branch(0, "pragma", str(tmp_path), report)

                mock_agent.assert_called_once_with(
                    "pragma", str(tmp_path), report, 0,
                )
                assert node_id is not None
                assert tree.size == 2

    @patch("src.orchestrator.run_profiler")
    def test_terminate_target_met(
        self, mock_profiler: MagicMock, tmp_path: Any,
    ) -> None:
        """Stops when latency <= target and throughput >= target."""
        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=TARGET_MET_METRICS)

        orch = _make_orchestrator(str(tmp_path), tree=tree)
        done, reason = orch._check_termination()
        assert done is True
        assert reason == "target_met"

    def test_terminate_budget_exhausted(self, tmp_path: Any) -> None:
        """Stops at max_nodes."""
        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=BASELINE_METRICS)
        tree.add_node(0, "h2", "pragma", metrics=IMPROVED_METRICS)
        tree.add_node(0, "h3", "memory", metrics=IMPROVED_METRICS)

        orch = _make_orchestrator(str(tmp_path), tree=tree, max_nodes=3)
        done, reason = orch._check_termination()
        assert done is True
        assert reason == "budget_exhausted"

    def test_terminate_convergence(self, tmp_path: Any) -> None:
        """Stops after CONVERGENCE_WINDOW consecutive <5% improvements."""
        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=BASELINE_METRICS)

        orch = _make_orchestrator(str(tmp_path), tree=tree, max_nodes=100)
        orch._recent_improvements = [0.01] * CONVERGENCE_WINDOW

        done, reason = orch._check_termination()
        assert done is True
        assert reason == "convergence"

    def test_no_terminate_below_window(self, tmp_path: Any) -> None:
        """Does not converge with fewer than CONVERGENCE_WINDOW entries."""
        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=BASELINE_METRICS)

        orch = _make_orchestrator(str(tmp_path), tree=tree, max_nodes=100)
        orch._recent_improvements = [0.01] * (CONVERGENCE_WINDOW - 1)

        done, _ = orch._check_termination()
        assert done is False

    @patch("src.orchestrator.run_profiler")
    def test_backtrack_no_improvement(
        self, mock_profiler: MagicMock, tmp_path: Any,
    ) -> None:
        """Prunes subtree when evaluator returns regression."""
        mock_profiler.return_value = _profiler_report(overall=BASELINE_METRICS)

        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=IMPROVED_METRICS)

        orch = _make_orchestrator(str(tmp_path), tree=tree)
        snap_dir = os.path.join(str(tmp_path), "snapshots", "node_000")
        os.makedirs(snap_dir, exist_ok=True)
        with open(os.path.join(snap_dir, "aes.cpp"), "w") as f:
            f.write("// placeholder")

        with patch("src.orchestrator.Orchestrator._run_strategy_agent") as mock_agent:
            mock_agent.return_value = {
                "hypothesis": "bad change",
                "modified_files": {"aes.cpp": "// worse"},
                "strategy": "pragma",
            }
            with patch.object(orch._validator, "validate") as mock_val:
                mock_val.return_value = {
                    "csim_pass": True,
                    "csynth_pass": True,
                    "metrics": BASELINE_METRICS,
                    "errors": [],
                }
                node_id = orch._branch(0, "pragma", str(tmp_path), _profiler_report())

                assert node_id is not None
                node = tree.get_node(node_id)
                assert node is not None
                assert node.status == NodeStatus.PRUNED

    def test_cost_tracking(self, tmp_path: Any) -> None:
        """Accumulates cost correctly."""
        tree = SearchTree()
        tree.add_node(None, "h", "baseline", metrics=BASELINE_METRICS)

        orch = _make_orchestrator(str(tmp_path), tree=tree)
        assert orch.total_cost == 0.0

        orch._total_cost += COST_PER_PROFILER
        orch._total_cost += COST_PER_STRATEGY
        orch._total_cost += COST_PER_VALIDATOR
        orch._total_cost += COST_PER_EVALUATOR

        expected = COST_PER_PROFILER + COST_PER_STRATEGY + COST_PER_VALIDATOR + COST_PER_EVALUATOR
        assert abs(orch.total_cost - expected) < 1e-9

    @patch("src.orchestrator.run_profiler")
    def test_run_exploration_terminates(
        self, mock_profiler: MagicMock, tmp_path: Any,
    ) -> None:
        """run_exploration terminates and returns a summary dict."""
        mock_profiler.return_value = _profiler_report(overall=TARGET_MET_METRICS)

        orch = _make_orchestrator(
            str(tmp_path),
            target_latency=15,
            target_throughput=8.0,
            max_nodes=5,
        )
        os.makedirs(os.path.join(str(tmp_path), "hls"), exist_ok=True)

        result = orch.run_exploration()

        assert "best_node_id" in result
        assert "total_nodes" in result
        assert "total_cost" in result
        assert result["total_nodes"] >= 1
