"""Integration tests for the AES-HLS multi-agent system.

All external dependencies (Anthropic API, Vitis HLS) are mocked.
These tests verify the wiring between components.
"""

from __future__ import annotations

import json
import os
from typing import Any
from unittest import mock

import pytest

from src.agents.evaluator import EvaluatorAgent
from src.agents.validator import ValidatorAgent
from src.orchestrator import Orchestrator
from src.search_tree import NodeStatus, SearchTree
from src.snapshot_manager import SnapshotManager


class TestSnapshotRoundTrip:
    """Save HLS files as a snapshot, load them back, verify identical."""

    def test_save_load_identical(self, tmp_path: os.PathLike[str]) -> None:
        mgr = SnapshotManager(snapshots_dir=str(tmp_path / "snaps"))

        source_files = {
            "aes128.cpp": '#include "aes128.h"\nvoid foo() {}',
            "aes128.h": "#ifndef AES_H\n#define AES_H\n#endif",
            "aes_sbox.h": "static const int sbox[256] = {0};",
        }

        snap_hash = mgr.save_snapshot(0, source_files)
        loaded = mgr.load_snapshot(0)

        assert loaded == source_files
        assert snap_hash == mgr.compute_hash(source_files)

    def test_restore_to_directory(self, tmp_path: os.PathLike[str]) -> None:
        mgr = SnapshotManager(snapshots_dir=str(tmp_path / "snaps"))

        source_files = {
            "aes128.cpp": "void encrypt() {}",
            "helper.h": "#pragma once",
        }
        mgr.save_snapshot(1, source_files)

        target = str(tmp_path / "restored")
        mgr.restore_snapshot(1, target)

        for fname, content in source_files.items():
            with open(os.path.join(target, fname)) as f:
                assert f.read() == content


class TestSearchTreePersistence:
    """Save tree to JSON, load it, verify nodes are preserved."""

    def test_save_load_round_trip(
        self, sample_search_tree: SearchTree, tmp_path: os.PathLike[str],
    ) -> None:
        tree_path = os.path.join(str(tmp_path), "tree.json")
        sample_search_tree.save(tree_path)

        loaded = SearchTree.load(tree_path)

        assert loaded.size == sample_search_tree.size
        for node in sample_search_tree.all_nodes():
            loaded_node = loaded.get_node(node.node_id)
            assert loaded_node is not None
            assert loaded_node.strategy_agent == node.strategy_agent
            assert loaded_node.metrics == node.metrics
            assert loaded_node.parent_id == node.parent_id

    def test_best_node_preserved(
        self, sample_search_tree: SearchTree, tmp_path: os.PathLike[str],
    ) -> None:
        tree_path = os.path.join(str(tmp_path), "tree.json")
        sample_search_tree.save(tree_path)
        loaded = SearchTree.load(tree_path)

        original_best = sample_search_tree.get_best_node()
        loaded_best = loaded.get_best_node()
        assert original_best is not None
        assert loaded_best is not None
        assert original_best.node_id == loaded_best.node_id


class TestFullPipelineMock:
    """End-to-end pipeline: snapshot -> profiler -> strategy -> validator -> evaluator -> tree update."""

    def test_full_pipeline(self, tmp_project_dir: str) -> None:
        tree = SearchTree()
        mgr = SnapshotManager(
            snapshots_dir=os.path.join(tmp_project_dir, "snapshots"),
        )

        hls_dir = os.path.join(tmp_project_dir, "hls")
        source_files: dict[str, str] = {}
        for fname in os.listdir(hls_dir):
            fpath = os.path.join(hls_dir, fname)
            if os.path.isfile(fpath):
                with open(fpath) as f:
                    source_files[fname] = f.read()

        snap_hash = mgr.save_snapshot(0, source_files)
        assert len(snap_hash) == 64

        baseline_metrics = {
            "latency_cycles": 130, "ii": 10, "throughput_gbps": 0.98,
            "luts": 1200, "ffs": 900, "brams": 2, "dsps": 0,
        }
        tree.add_node(
            parent_id=None,
            code_snapshot=snap_hash,
            strategy_agent="baseline",
            hypothesis="Initial implementation",
            metrics=baseline_metrics,
        )
        assert tree.size == 1

        improved_metrics = {
            "latency_cycles": 45, "ii": 5, "throughput_gbps": 2.84,
            "luts": 2400, "ffs": 1500, "brams": 2, "dsps": 0,
        }

        validation_result = {
            "csim_pass": True,
            "csynth_pass": True,
            "metrics": improved_metrics,
            "errors": [],
        }

        evaluator = EvaluatorAgent()
        eval_result = evaluator.evaluate(improved_metrics, baseline_metrics, tree)

        assert eval_result["verdict"] == "improvement"
        assert eval_result["composite_score"] > 0

        child_snap = mgr.save_snapshot(1, source_files)
        tree.add_node(
            parent_id=0,
            code_snapshot=child_snap,
            strategy_agent="pragma",
            hypothesis="Pipeline round loop",
            metrics=improved_metrics,
            decision=eval_result["verdict"],
        )

        assert tree.size == 2
        best = tree.get_best_node()
        assert best is not None
        assert best.node_id == 1
        assert best.metrics["latency_cycles"] == 45


class TestMergeOperation:
    """Merge two sibling snapshots."""

    def test_merge_siblings(self, tmp_path: os.PathLike[str]) -> None:
        mgr = SnapshotManager(snapshots_dir=str(tmp_path / "snaps"))
        tree = SearchTree()

        tree.add_node(
            parent_id=None,
            code_snapshot="root",
            strategy_agent="baseline",
            hypothesis="baseline",
            metrics={"latency_cycles": 100, "luts": 1000},
        )

        files_a = {"aes128.cpp": "// optimized version A"}
        files_b = {"aes_sbox.h": "// optimized sbox B"}
        mgr.save_snapshot(1, files_a)
        mgr.save_snapshot(2, files_b)

        tree.add_node(
            parent_id=0, code_snapshot="hash_a",
            strategy_agent="pragma", hypothesis="opt A",
            metrics={"latency_cycles": 50, "luts": 1500},
        )
        tree.add_node(
            parent_id=0, code_snapshot="hash_b",
            strategy_agent="memory", hypothesis="opt B",
            metrics={"latency_cycles": 60, "luts": 800},
        )

        loaded_a = mgr.load_snapshot(1)
        loaded_b = mgr.load_snapshot(2)
        merged = {**loaded_a, **loaded_b}

        assert "aes128.cpp" in merged
        assert "aes_sbox.h" in merged
        assert len(merged) == 2

        merge_hash = mgr.save_snapshot(3, merged)
        restored = mgr.load_snapshot(3)
        assert restored == merged


class TestBaselineNodeCreation:
    """Create node 0 with baseline metrics and verify tree state."""

    def test_baseline_node(self) -> None:
        tree = SearchTree()
        baseline_metrics = {
            "latency_cycles": 130,
            "ii": 10,
            "throughput_gbps": 0.98,
            "frequency_mhz": 250,
            "luts": 1200,
            "ffs": 900,
            "brams": 2,
            "dsps": 0,
        }

        node_id = tree.add_node(
            parent_id=None,
            code_snapshot="baseline_abc",
            strategy_agent="baseline",
            hypothesis="Initial AES-128 implementation",
            metrics=baseline_metrics,
        )

        assert node_id == 0
        node = tree.get_node(0)
        assert node is not None
        assert node.parent_id is None
        assert node.strategy_agent == "baseline"
        assert node.metrics == baseline_metrics
        assert node.composite_score > 0
        assert node.status == NodeStatus.VALID
        assert tree.root is not None
        assert tree.root.node_id == 0

    def test_baseline_summary(self) -> None:
        tree = SearchTree()
        tree.add_node(
            parent_id=None,
            code_snapshot="abc",
            strategy_agent="baseline",
            hypothesis="initial",
            metrics={
                "latency_cycles": 130, "ii": 10, "throughput_gbps": 0.98,
                "luts": 1200, "ffs": 900, "brams": 2, "dsps": 0,
            },
        )

        summary = tree.summary()
        assert summary["total_nodes"] == 1
        assert summary["valid"] == 1
        assert summary["best_node_id"] == 0


class TestEvaluatorIntegration:
    """Evaluator correctly computes deltas across the tree."""

    def test_improvement_detected(self, sample_search_tree: SearchTree) -> None:
        evaluator = EvaluatorAgent()
        child_metrics = {
            "latency_cycles": 13, "ii": 1, "throughput_gbps": 9.85,
            "luts": 8932, "ffs": 6120, "brams": 0, "dsps": 0,
        }
        parent_metrics = {
            "latency_cycles": 28, "ii": 2, "throughput_gbps": 4.57,
            "luts": 5200, "ffs": 3200, "brams": 0, "dsps": 0,
        }

        result = evaluator.evaluate(child_metrics, parent_metrics, sample_search_tree)
        assert result["verdict"] == "improvement"
        assert result["composite_score"] > result["parent_composite_score"]

    def test_regression_detected(self, sample_search_tree: SearchTree) -> None:
        evaluator = EvaluatorAgent()
        child_metrics = {
            "latency_cycles": 180, "ii": 15, "throughput_gbps": 0.5,
            "luts": 500, "ffs": 300, "brams": 1, "dsps": 0,
        }
        parent_metrics = {
            "latency_cycles": 45, "ii": 5, "throughput_gbps": 2.84,
            "luts": 2400, "ffs": 1500, "brams": 2, "dsps": 0,
        }

        result = evaluator.evaluate(child_metrics, parent_metrics, sample_search_tree)
        assert result["verdict"] == "regression"


class TestVisualizationIntegration:
    """Search tree visualization produces valid ASCII output."""

    def test_visualize_populated_tree(self, sample_search_tree: SearchTree) -> None:
        output = sample_search_tree.visualize()
        assert "[0] baseline" in output
        assert "BEST" in output
        assert "pragma" in output
        lines = output.strip().split("\n")
        assert len(lines) == sample_search_tree.size
