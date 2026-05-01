"""Tests for the evaluator agent."""

from __future__ import annotations

from typing import Any

import pytest

from src.agents.evaluator import RESOURCE_WARNING_THRESHOLD, EvaluatorAgent
from src.search_tree import SearchTree


def _make_tree_with_nodes() -> SearchTree:
    """Create a search tree with baseline and one optimized node."""
    tree = SearchTree()
    tree.add_node(
        parent_id=None,
        code_snapshot="base",
        strategy_agent="baseline",
        metrics={
            "latency_cycles": 130,
            "ii": 10,
            "throughput_gbps": 0.98,
            "luts": 1200,
            "ffs": 900,
            "brams": 2,
            "dsps": 0,
        },
    )
    tree.add_node(
        parent_id=0,
        code_snapshot="opt1",
        strategy_agent="pragma",
        metrics={
            "latency_cycles": 45,
            "ii": 5,
            "throughput_gbps": 2.84,
            "luts": 2400,
            "ffs": 1500,
            "brams": 2,
            "dsps": 0,
        },
    )
    return tree


class TestEvaluatorAgent:
    """Tests for EvaluatorAgent.evaluate()."""

    def test_improvement(self) -> None:
        """Better node_metrics yields verdict=improvement."""
        tree = _make_tree_with_nodes()
        evaluator = EvaluatorAgent()

        parent_metrics = {"latency_cycles": 130, "ii": 10, "luts": 1200, "ffs": 900}
        node_metrics = {"latency_cycles": 45, "ii": 5, "luts": 2400, "ffs": 1500}

        result = evaluator.evaluate(node_metrics, parent_metrics, tree)

        assert result["verdict"] == "improvement"
        assert result["composite_score"] > result["parent_composite_score"]
        assert "latency_cycles" in result["metric_deltas"]
        assert result["metric_deltas"]["latency_cycles"] == 45 - 130

    def test_regression(self) -> None:
        """Worse node_metrics yields verdict=regression."""
        tree = _make_tree_with_nodes()
        evaluator = EvaluatorAgent()

        parent_metrics = {"latency_cycles": 45, "ii": 5, "luts": 2400, "ffs": 1500}
        node_metrics = {"latency_cycles": 130, "ii": 10, "luts": 1200, "ffs": 900}

        result = evaluator.evaluate(node_metrics, parent_metrics, tree)

        assert result["verdict"] == "regression"
        assert result["composite_score"] < result["parent_composite_score"]

    def test_neutral(self) -> None:
        """Identical metrics yields verdict=neutral."""
        tree = _make_tree_with_nodes()
        evaluator = EvaluatorAgent()

        metrics: dict[str, Any] = {
            "latency_cycles": 130,
            "ii": 10,
            "luts": 1200,
            "ffs": 900,
        }
        result = evaluator.evaluate(metrics, metrics, tree)

        assert result["verdict"] == "neutral"
        assert result["composite_score"] == result["parent_composite_score"]

    def test_pareto_dominated(self) -> None:
        """Node dominated by a frontier node yields pareto_dominated=True."""
        tree = _make_tree_with_nodes()
        evaluator = EvaluatorAgent()

        dominated_metrics: dict[str, Any] = {"latency_cycles": 100, "luts": 5000}
        result = evaluator.evaluate(
            dominated_metrics,
            {"latency_cycles": 130, "luts": 1200},
            tree,
        )

        assert result["pareto_dominated"] is True

    def test_resource_warning(self) -> None:
        """Utilization >80% triggers resource_warning=True."""
        tree = _make_tree_with_nodes()
        evaluator = EvaluatorAgent()

        node_metrics: dict[str, Any] = {
            "latency_cycles": 13,
            "ii": 1,
            "luts": 8932,
            "ffs": 6120,
            "utilization": {
                "lut_pct": 85.3,
                "ff_pct": 45.0,
                "bram_pct": 0.0,
                "dsp_pct": 0.0,
            },
        }
        parent_metrics: dict[str, Any] = {
            "latency_cycles": 28,
            "ii": 2,
            "luts": 5200,
            "ffs": 3200,
        }

        result = evaluator.evaluate(node_metrics, parent_metrics, tree)

        assert result["resource_warning"] is True
