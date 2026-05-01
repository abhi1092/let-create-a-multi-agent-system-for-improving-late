"""Evaluator agent — compares optimization results and scores nodes."""

from __future__ import annotations

from typing import Any

from src.search_tree import SearchTree

RESOURCE_WARNING_THRESHOLD = 80.0


class EvaluatorAgent:
    """Compares node metrics against parent/baseline and scores improvements."""

    def evaluate(
        self,
        node_metrics: dict[str, Any],
        parent_metrics: dict[str, Any],
        search_tree: SearchTree,
    ) -> dict[str, Any]:
        """Evaluate an optimization node's metrics against its parent.

        Args:
            node_metrics: Metrics dict for the candidate node.
            parent_metrics: Metrics dict for the parent node.
            search_tree: SearchTree instance for scoring and Pareto checks.

        Returns:
            Dict with verdict, composite_score, metric_deltas,
            pareto_dominated, resource_warning.
        """
        node_score = search_tree.compute_composite_score(node_metrics)
        parent_score = search_tree.compute_composite_score(parent_metrics)
        metric_deltas = self._compute_deltas(node_metrics, parent_metrics)
        verdict = self._determine_verdict(node_score, parent_score)
        pareto_dominated = self._check_pareto_dominated(node_metrics, search_tree)
        resource_warning = self._check_resource_warning(node_metrics)

        return {
            "verdict": verdict,
            "composite_score": node_score,
            "parent_composite_score": parent_score,
            "metric_deltas": metric_deltas,
            "pareto_dominated": pareto_dominated,
            "resource_warning": resource_warning,
        }

    def _compute_deltas(
        self,
        node_metrics: dict[str, Any],
        parent_metrics: dict[str, Any],
    ) -> dict[str, float]:
        deltas: dict[str, float] = {}
        all_keys = set(node_metrics.keys()) | set(parent_metrics.keys())
        for key in all_keys:
            nv = node_metrics.get(key)
            pv = parent_metrics.get(key)
            if isinstance(nv, (int, float)) and isinstance(pv, (int, float)):
                deltas[key] = nv - pv
        return deltas

    def _determine_verdict(self, node_score: float, parent_score: float) -> str:
        diff = node_score - parent_score
        if diff > 0.01:
            return "improvement"
        if diff < -0.01:
            return "regression"
        return "neutral"

    def _check_pareto_dominated(
        self,
        node_metrics: dict[str, Any],
        search_tree: SearchTree,
    ) -> bool:
        """Check if node_metrics is dominated by any Pareto frontier node."""
        objectives = ["latency_cycles", "luts"]
        minimize = {"latency_cycles", "luts"}
        frontier = search_tree.pareto_frontier(
            objectives=objectives, minimize=minimize
        )

        for fn in frontier:
            all_at_least_good = True
            strictly_better_any = False
            for obj in objectives:
                fv = fn.metrics.get(obj, float("inf"))
                nv = node_metrics.get(obj, float("inf"))
                if obj in minimize:
                    if fv > nv:
                        all_at_least_good = False
                        break
                    if fv < nv:
                        strictly_better_any = True
                else:
                    if fv < nv:
                        all_at_least_good = False
                        break
                    if fv > nv:
                        strictly_better_any = True
            if all_at_least_good and strictly_better_any:
                return True
        return False

    def _check_resource_warning(self, node_metrics: dict[str, Any]) -> bool:
        """Return True if any resource utilization exceeds the threshold."""
        utilization = node_metrics.get("utilization")
        if not isinstance(utilization, dict):
            return False
        for val in utilization.values():
            if isinstance(val, (int, float)) and val > RESOURCE_WARNING_THRESHOLD:
                return True
        return False
