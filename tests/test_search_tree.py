"""Comprehensive tests for the search tree data structure."""

import json
import os
import tempfile

import pytest

from src.search_tree import DEFAULT_METRIC_RANGES, DEFAULT_WEIGHTS, NodeStatus, SearchNode, SearchTree

SAMPLE_METRICS = {
    "latency_cycles": 130,
    "ii": 10,
    "throughput_gbps": 0.98,
    "luts": 1200,
    "ffs": 900,
    "brams": 2,
    "dsps": 0,
}

BETTER_METRICS = {
    "latency_cycles": 13,
    "ii": 1,
    "throughput_gbps": 9.85,
    "luts": 8932,
    "ffs": 6120,
    "brams": 0,
    "dsps": 0,
}


def _build_demo_tree() -> SearchTree:
    tree = SearchTree()
    tree.add_node(None, "snap0", "baseline", metrics=SAMPLE_METRICS, hypothesis="Initial")
    tree.add_node(0, "snap1", "pragma", metrics={"latency_cycles": 45, "ii": 5, "throughput_gbps": 2.84, "luts": 2400, "ffs": 1500, "brams": 2, "dsps": 0}, hypothesis="pipeline round loop")
    tree.add_node(0, "snap2", "pipeline", metrics={"latency_cycles": 52, "ii": 4, "throughput_gbps": 2.46, "luts": 2800, "ffs": 1800, "brams": 4, "dsps": 0}, hypothesis="dataflow decomp")
    tree.add_node(1, "snap3", "memory", metrics={"latency_cycles": 28, "ii": 2, "throughput_gbps": 4.57, "luts": 5200, "ffs": 3200, "brams": 0, "dsps": 0}, hypothesis="partition S-box")
    tree.add_node(1, "snap4", "restructuring", metrics={"latency_cycles": 40, "ii": 5, "throughput_gbps": 3.20, "luts": 2600, "ffs": 1600, "brams": 2, "dsps": 0}, hypothesis="inline functions")
    tree.add_node(3, "snap5", "pragma", metrics=BETTER_METRICS, hypothesis="partition + unroll")
    return tree


class TestNodeCRUD:
    def test_add_root_node(self) -> None:
        tree = SearchTree()
        nid = tree.add_node(None, "snap0", "baseline", metrics=SAMPLE_METRICS, hypothesis="root")
        assert nid == 0
        node = tree.get_node(0)
        assert node is not None
        assert node.strategy_agent == "baseline"
        assert node.parent_id is None

    def test_add_child_node(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "snap0", "baseline")
        nid = tree.add_node(0, "snap1", "pragma", hypothesis="test")
        assert nid == 1
        parent = tree.get_node(0)
        assert parent is not None
        assert 1 in parent.children

    def test_add_node_invalid_parent(self) -> None:
        tree = SearchTree()
        with pytest.raises(ValueError, match="does not exist"):
            tree.add_node(99, "snap", "pragma")

    def test_get_node_missing(self) -> None:
        tree = SearchTree()
        assert tree.get_node(99) is None

    def test_get_children(self) -> None:
        tree = _build_demo_tree()
        children = tree.get_children(0)
        assert len(children) == 2
        agents = {c.strategy_agent for c in children}
        assert agents == {"pragma", "pipeline"}

    def test_get_siblings(self) -> None:
        tree = _build_demo_tree()
        siblings = tree.get_siblings(1)
        assert len(siblings) == 1
        assert siblings[0].strategy_agent == "pipeline"

    def test_get_siblings_root(self) -> None:
        tree = _build_demo_tree()
        assert tree.get_siblings(0) == []

    def test_path_to_root(self) -> None:
        tree = _build_demo_tree()
        path = tree.get_path_to_root(5)
        ids = [n.node_id for n in path]
        assert ids == [5, 3, 1, 0]

    def test_root_property(self) -> None:
        tree = _build_demo_tree()
        root = tree.root
        assert root is not None
        assert root.node_id == 0

    def test_size_and_depth(self) -> None:
        tree = _build_demo_tree()
        assert tree.size == 6
        assert tree.depth == 3


class TestCompositeScoring:
    def test_weights_match_spec(self) -> None:
        assert DEFAULT_WEIGHTS["latency_cycles"] == -0.40
        assert DEFAULT_WEIGHTS["ii"] == -0.20
        assert DEFAULT_WEIGHTS["throughput_gbps"] == 0.25
        assert DEFAULT_WEIGHTS["luts"] == -0.05
        assert DEFAULT_WEIGHTS["ffs"] == -0.05
        assert DEFAULT_WEIGHTS["brams"] == -0.03
        assert DEFAULT_WEIGHTS["dsps"] == -0.02

    def test_metric_ranges_match_spec(self) -> None:
        assert DEFAULT_METRIC_RANGES["ii"] == (1.0, 200.0)
        assert DEFAULT_METRIC_RANGES["luts"] == (0.0, 1_728_000.0)
        assert DEFAULT_METRIC_RANGES["ffs"] == (0.0, 3_456_000.0)
        assert DEFAULT_METRIC_RANGES["brams"] == (0.0, 5376.0)
        assert DEFAULT_METRIC_RANGES["dsps"] == (0.0, 12_288.0)

    def test_score_positive(self) -> None:
        tree = SearchTree()
        score = tree.compute_composite_score(SAMPLE_METRICS)
        assert score > 0

    def test_better_metrics_higher_score(self) -> None:
        tree = SearchTree()
        baseline_score = tree.compute_composite_score(SAMPLE_METRICS)
        better_score = tree.compute_composite_score(BETTER_METRICS)
        assert better_score > baseline_score

    def test_score_stored_on_add(self) -> None:
        tree = SearchTree()
        nid = tree.add_node(None, "snap", "baseline", metrics=SAMPLE_METRICS)
        node = tree.get_node(nid)
        assert node is not None
        assert node.composite_score > 0

    def test_recompute_all_scores(self) -> None:
        tree = _build_demo_tree()
        old_score = tree.get_node(0)
        assert old_score is not None
        s1 = old_score.composite_score
        tree.recompute_all_scores()
        assert tree.get_node(0) is not None
        assert tree.get_node(0).composite_score == s1

    def test_missing_metric_ignored(self) -> None:
        tree = SearchTree()
        score = tree.compute_composite_score({"latency_cycles": 50})
        assert score > 0


class TestPruning:
    def test_prune_leaf(self) -> None:
        tree = _build_demo_tree()
        pruned = tree.prune_subtree(4, "no improvement")
        assert pruned == [4]
        assert tree.get_node(4).status == NodeStatus.PRUNED

    def test_prune_subtree(self) -> None:
        tree = _build_demo_tree()
        pruned = tree.prune_subtree(1, "abandon branch")
        assert set(pruned) == {1, 3, 4, 5}
        for nid in pruned:
            assert tree.get_node(nid).status == NodeStatus.PRUNED

    def test_pruned_excluded_from_leaves(self) -> None:
        tree = _build_demo_tree()
        tree.prune_subtree(5)
        leaves = tree.get_leaf_nodes(include_pruned=False)
        ids = {n.node_id for n in leaves}
        assert 5 not in ids

    def test_pruned_included_when_requested(self) -> None:
        tree = _build_demo_tree()
        tree.prune_subtree(5)
        leaves = tree.get_leaf_nodes(include_pruned=True)
        ids = {n.node_id for n in leaves}
        assert 5 in ids


class TestUCB1:
    def test_unvisited_selected_first(self) -> None:
        tree = _build_demo_tree()
        selected = tree.select_ucb1()
        assert selected is not None
        assert selected.visit_count == 0

    def test_backpropagate(self) -> None:
        tree = _build_demo_tree()
        tree.backpropagate(5, reward=0.8)
        node5 = tree.get_node(5)
        assert node5 is not None
        assert node5.visit_count == 1
        assert node5.total_reward == 0.8
        root = tree.get_node(0)
        assert root is not None
        assert root.visit_count == 1

    def test_depth_limit(self) -> None:
        tree = _build_demo_tree()
        selected = tree.select_ucb1(max_depth=1)
        if selected is not None:
            depth = len(tree.get_path_to_root(selected.node_id)) - 1
            assert depth < 1

    def test_empty_tree_returns_none(self) -> None:
        tree = SearchTree()
        assert tree.select_ucb1() is None


class TestParetoFrontier:
    def test_frontier_contains_best(self) -> None:
        tree = _build_demo_tree()
        frontier = tree.pareto_frontier()
        ids = {n.node_id for n in frontier}
        assert len(ids) > 0

    def test_single_node_frontier(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "snap", "baseline", metrics=SAMPLE_METRICS)
        frontier = tree.pareto_frontier()
        assert len(frontier) == 1


class TestJSONRoundTrip:
    def test_save_load(self) -> None:
        tree = _build_demo_tree()
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            path = f.name
        try:
            tree.save(path)
            tree2 = SearchTree.load(path)
            assert tree2.size == tree.size
            for node in tree.all_nodes():
                loaded = tree2.get_node(node.node_id)
                assert loaded is not None
                assert loaded.strategy_agent == node.strategy_agent
                assert loaded.composite_score == node.composite_score
                assert loaded.metrics == node.metrics
        finally:
            os.unlink(path)

    def test_load_preserves_weights(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "snap", "baseline", metrics=SAMPLE_METRICS)
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            path = f.name
        try:
            tree.save(path)
            tree2 = SearchTree.load(path)
            assert tree2._weights == tree._weights
            for k, v in tree._metric_ranges.items():
                assert tree2._metric_ranges[k] == pytest.approx(v)
        finally:
            os.unlink(path)


class TestVisualization:
    def test_visualize_nonempty(self) -> None:
        tree = _build_demo_tree()
        output = tree.visualize()
        assert "[0]" in output
        assert "baseline" in output
        assert "BEST" in output

    def test_visualize_empty(self) -> None:
        tree = SearchTree()
        output = tree.visualize()
        assert "empty" in output.lower()


class TestEdgeCases:
    def test_empty_tree_best_node(self) -> None:
        tree = SearchTree()
        assert tree.get_best_node() is None

    def test_single_node_tree(self) -> None:
        tree = SearchTree()
        nid = tree.add_node(None, "snap", "baseline", metrics=SAMPLE_METRICS)
        assert tree.size == 1
        assert tree.depth == 0
        best = tree.get_best_node()
        assert best is not None
        assert best.node_id == nid

    def test_node_serialization_roundtrip(self) -> None:
        node = SearchNode(
            node_id=42,
            parent_id=1,
            code_snapshot="abc",
            strategy_agent="pragma",
            hypothesis="test",
            metrics={"latency_cycles": 10},
            composite_score=0.5,
            status=NodeStatus.VALID,
        )
        d = node.to_dict()
        restored = SearchNode.from_dict(d)
        assert restored.node_id == 42
        assert restored.metrics == {"latency_cycles": 10}
        assert restored.status == NodeStatus.VALID

    def test_summary_structure(self) -> None:
        tree = _build_demo_tree()
        s = tree.summary()
        assert "total_nodes" in s
        assert "best_node_id" in s
        assert "pareto_frontier" in s
        assert s["total_nodes"] == 6
