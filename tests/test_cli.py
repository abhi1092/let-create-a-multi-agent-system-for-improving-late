"""Tests for the CLI entry point (run.py)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from unittest import mock

import pytest

from run import build_parser, main, validate_api_key, validate_hls_sources


class TestArgumentParsing:
    """All CLI flags parse correctly."""

    def test_defaults(self) -> None:
        parser = build_parser()
        args = parser.parse_args([])
        assert args.max_nodes == 50
        assert args.baseline_only is False
        assert args.resume is False
        assert args.target_device == "xcu200-fsgd2104-2-e"
        assert args.strategy is None
        assert args.from_node is None
        assert args.visualize is False
        assert args.target_latency == 15
        assert args.target_throughput == 8.0

    def test_all_flags(self) -> None:
        parser = build_parser()
        args = parser.parse_args([
            "--max-nodes", "20",
            "--baseline-only",
            "--resume",
            "--target-device", "xc7a35t",
            "--strategy", "pragma",
            "--from-node", "7",
            "--visualize",
            "--target-latency", "10",
            "--target-throughput", "12.5",
        ])
        assert args.max_nodes == 20
        assert args.baseline_only is True
        assert args.resume is True
        assert args.target_device == "xc7a35t"
        assert args.strategy == "pragma"
        assert args.from_node == 7
        assert args.visualize is True
        assert args.target_latency == 10
        assert args.target_throughput == 12.5

    def test_strategy_choices(self) -> None:
        parser = build_parser()
        for strategy in ("pragma", "restructuring", "memory", "pipeline"):
            args = parser.parse_args(["--strategy", strategy])
            assert args.strategy == strategy

    def test_invalid_strategy_rejected(self) -> None:
        parser = build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["--strategy", "invalid"])


class TestHelp:
    """--help prints usage and exits."""

    def test_help_exits_zero(self) -> None:
        with pytest.raises(SystemExit) as exc_info:
            main(["--help"])
        assert exc_info.value.code == 0


class TestValidation:
    """Prerequisite validation."""

    def test_missing_api_key(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True):
            os.environ.pop("ANTHROPIC_API_KEY", None)
            assert validate_api_key() is False

    def test_api_key_present(self) -> None:
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-test-123"}):
            assert validate_api_key() is True

    def test_missing_hls_sources(self, tmp_path: os.PathLike[str]) -> None:
        assert validate_hls_sources(str(tmp_path)) is False

    def test_hls_sources_present(self, tmp_path: os.PathLike[str]) -> None:
        hls_dir = os.path.join(str(tmp_path), "hls")
        os.makedirs(hls_dir)
        for fname in ("aes128.cpp", "aes128.h", "aes_sbox.h"):
            with open(os.path.join(hls_dir, fname), "w") as f:
                f.write("// stub")
        assert validate_hls_sources(str(tmp_path)) is True


class TestBaselineOnly:
    """--baseline-only mode."""

    def test_baseline_missing_hls(self, tmp_path: os.PathLike[str]) -> None:
        with mock.patch("run.os.path.dirname", return_value=str(tmp_path)):
            with mock.patch("run.os.path.abspath", return_value=str(tmp_path / "run.py")):
                rc = main(["--baseline-only"])
        assert rc == 1


class TestVisualize:
    """--visualize mode."""

    def test_visualize_loads_tree(self, tmp_path: os.PathLike[str]) -> None:
        from src.search_tree import SearchTree

        results_dir = os.path.join(str(tmp_path), "results")
        os.makedirs(results_dir)

        tree = SearchTree()
        tree.add_node(
            parent_id=None,
            code_snapshot="abc",
            strategy_agent="baseline",
            hypothesis="initial",
            metrics={"latency_cycles": 100, "throughput_gbps": 1.0},
        )
        tree.add_node(
            parent_id=0,
            code_snapshot="def",
            strategy_agent="pragma",
            hypothesis="test pragma",
            metrics={"latency_cycles": 50, "throughput_gbps": 2.0},
        )
        tree_path = os.path.join(results_dir, "search_tree.json")
        tree.save(tree_path)

        with mock.patch(
            "run.os.path.dirname",
            return_value=str(tmp_path),
        ), mock.patch(
            "run.os.path.abspath",
            return_value=str(tmp_path / "run.py"),
        ):
            rc = main(["--visualize"])
        assert rc == 0

    def test_visualize_missing_tree(self, tmp_path: os.PathLike[str]) -> None:
        with mock.patch(
            "run.os.path.dirname",
            return_value=str(tmp_path),
        ), mock.patch(
            "run.os.path.abspath",
            return_value=str(tmp_path / "run.py"),
        ):
            rc = main(["--visualize"])
        assert rc == 1


class TestExplorationMode:
    """Normal exploration mode validation."""

    def test_exploration_requires_api_key(self, tmp_path: os.PathLike[str]) -> None:
        hls_dir = os.path.join(str(tmp_path), "hls")
        os.makedirs(hls_dir)
        for fname in ("aes128.cpp", "aes128.h", "aes_sbox.h"):
            with open(os.path.join(hls_dir, fname), "w") as f:
                f.write("// stub")

        with mock.patch.dict(os.environ, {}, clear=True), mock.patch(
            "run.os.path.dirname",
            return_value=str(tmp_path),
        ), mock.patch(
            "run.os.path.abspath",
            return_value=str(tmp_path / "run.py"),
        ):
            os.environ.pop("ANTHROPIC_API_KEY", None)
            rc = main([])
        assert rc == 1

    def test_resume_missing_tree(self, tmp_path: os.PathLike[str]) -> None:
        hls_dir = os.path.join(str(tmp_path), "hls")
        os.makedirs(hls_dir)
        for fname in ("aes128.cpp", "aes128.h", "aes_sbox.h"):
            with open(os.path.join(hls_dir, fname), "w") as f:
                f.write("// stub")

        with mock.patch.dict(
            os.environ, {"ANTHROPIC_API_KEY": "sk-test"}
        ), mock.patch(
            "run.os.path.dirname",
            return_value=str(tmp_path),
        ), mock.patch(
            "run.os.path.abspath",
            return_value=str(tmp_path / "run.py"),
        ):
            rc = main(["--resume"])
        assert rc == 1
