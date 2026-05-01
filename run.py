#!/usr/bin/env python3
"""CLI entry point for the AES-HLS multi-agent optimization system."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from typing import Any

from src.orchestrator import Orchestrator
from src.search_tree import SearchTree
from src.snapshot_manager import SnapshotManager

VALID_STRATEGIES = ("pragma", "restructuring", "memory", "pipeline")

HLS_REQUIRED_FILES = ("hls/aes128.cpp", "hls/aes128.h", "hls/aes_sbox.h")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="AES-HLS multi-agent optimization system",
    )
    parser.add_argument(
        "--max-nodes",
        type=int,
        default=50,
        help="Maximum search tree nodes (default: 50)",
    )
    parser.add_argument(
        "--baseline-only",
        action="store_true",
        help="Compile and run testbench only, then exit",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from existing results/search_tree.json",
    )
    parser.add_argument(
        "--target-device",
        type=str,
        default="xcu200-fsgd2104-2-e",
        help="FPGA target device (default: xcu200-fsgd2104-2-e)",
    )
    parser.add_argument(
        "--strategy",
        type=str,
        choices=VALID_STRATEGIES,
        default=None,
        help="Run only one strategy agent",
    )
    parser.add_argument(
        "--from-node",
        type=int,
        default=None,
        help="Branch from a specific node in existing tree",
    )
    parser.add_argument(
        "--visualize",
        action="store_true",
        help="Print search tree as ASCII art and exit",
    )
    parser.add_argument(
        "--target-latency",
        type=int,
        default=15,
        help="Target latency in cycles (default: 15)",
    )
    parser.add_argument(
        "--target-throughput",
        type=float,
        default=8.0,
        help="Target throughput in Gbps (default: 8.0)",
    )
    return parser


def validate_hls_sources(project_root: str) -> bool:
    for rel_path in HLS_REQUIRED_FILES:
        if not os.path.isfile(os.path.join(project_root, rel_path)):
            print(f"Error: required HLS file not found: {rel_path}", file=sys.stderr)
            return False
    return True


def validate_api_key() -> bool:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "Error: ANTHROPIC_API_KEY environment variable is not set.\n"
            "Set it with: export ANTHROPIC_API_KEY='sk-ant-...'",
            file=sys.stderr,
        )
        return False
    return True


def run_baseline(project_root: str) -> int:
    print("=== Baseline Mode: Compile and run testbench ===")
    if not validate_hls_sources(project_root):
        return 1

    print("\nCompiling testbench with g++...")
    compile_result = subprocess.run(
        ["make", "tb-compile"],
        capture_output=True,
        text=True,
        cwd=project_root,
    )
    if compile_result.returncode != 0:
        print(f"Compilation failed:\n{compile_result.stderr}", file=sys.stderr)
        return 1
    print("Compilation: OK")

    print("\nRunning testbench...")
    run_result = subprocess.run(
        ["./tb_test"],
        capture_output=True,
        text=True,
        cwd=project_root,
    )
    print(run_result.stdout)
    if run_result.returncode != 0:
        print("Testbench: FAIL", file=sys.stderr)
        if run_result.stderr:
            print(run_result.stderr, file=sys.stderr)
        return 1
    print("Testbench: PASS")
    return 0


def run_visualize(project_root: str) -> int:
    tree_path = os.path.join(project_root, "results", "search_tree.json")
    if not os.path.isfile(tree_path):
        print(f"Error: search tree not found at {tree_path}", file=sys.stderr)
        return 1

    tree = SearchTree.load(tree_path)
    print(tree.visualize())
    return 0


def format_node_output(node_data: dict[str, Any]) -> str:
    """Format a single node's results for terminal display."""
    node_id = node_data.get("node_id", "?")
    parent_id = node_data.get("parent_id", "?")
    strategy = node_data.get("strategy_agent", "unknown")
    hypothesis = node_data.get("hypothesis", "")
    metrics = node_data.get("metrics", {})
    decision = node_data.get("decision", "")
    score = node_data.get("composite_score", 0.0)
    parent_score = node_data.get("parent_score", 0.0)

    latency = metrics.get("latency_cycles", "?")
    ii = metrics.get("ii", "?")
    freq = metrics.get("frequency_mhz", "?")
    throughput = metrics.get("throughput_gbps", "?")
    luts = metrics.get("luts", "?")
    ffs = metrics.get("ffs", "?")
    brams = metrics.get("brams", "?")
    dsps = metrics.get("dsps", "?")

    lines = [
        f"Node {node_id} (parent: {parent_id}) | Strategy: {strategy}",
    ]
    if hypothesis:
        lines.append(f"  Hypothesis: {hypothesis}")
    lines.append(f"  CSYNTH:  latency={latency} cycles, II={ii}, freq={freq} MHz")
    lines.append(f"  Throughput: {throughput} Gbps")
    lines.append(f"  Resources: LUT {luts} | FF {ffs} | BRAM {brams} | DSP {dsps}")
    lines.append(f"  Score: {score:.4f} (parent: {parent_score:.4f})")
    if decision:
        lines.append(f"  Decision: {decision}")
    return "\n".join(lines)


def run_exploration(args: argparse.Namespace, project_root: str) -> int:
    if not validate_api_key():
        return 1
    if not validate_hls_sources(project_root):
        return 1

    tree: SearchTree
    if args.resume:
        tree_path = os.path.join(project_root, "results", "search_tree.json")
        if not os.path.isfile(tree_path):
            print(f"Error: cannot resume — {tree_path} not found", file=sys.stderr)
            return 1
        tree = SearchTree.load(tree_path)
        print(f"Resumed search tree with {tree.size} existing nodes")
    else:
        tree = SearchTree()

    snapshot_mgr = SnapshotManager(
        snapshots_dir=os.path.join(project_root, "snapshots"),
    )

    orchestrator = Orchestrator(
        project_root=project_root,
        search_tree=tree,
        snapshot_manager=snapshot_mgr,
        target_latency=args.target_latency,
        target_throughput=args.target_throughput,
        max_nodes=args.max_nodes,
    )

    print(
        f"Starting exploration (max_nodes={args.max_nodes}, "
        f"target_latency={args.target_latency}, "
        f"target_throughput={args.target_throughput})"
    )
    print()

    summary = orchestrator.run_exploration()

    print("\n=== Exploration Complete ===")
    print(f"Total nodes explored: {summary['total_nodes']}")
    print(f"Total cost: ${summary['total_cost']:.4f}")

    if summary["best_node_id"] is not None:
        print(f"\nBest node: {summary['best_node_id']}")
        best_metrics = summary.get("best_metrics", {})
        print(f"  Latency: {best_metrics.get('latency_cycles', '?')} cycles")
        print(f"  Throughput: {best_metrics.get('throughput_gbps', '?')} Gbps")
        print("\nBest path:")
        for step in summary.get("best_path", []):
            print(f"  -> [{step['node_id']}] {step['strategy_agent']}")

    results_dir = os.path.join(project_root, "results")
    os.makedirs(results_dir, exist_ok=True)

    tree_path = os.path.join(results_dir, "search_tree.json")
    tree.save(tree_path)
    print(f"\nSearch tree saved to {tree_path}")

    summary_path = os.path.join(results_dir, "summary.json")
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Summary saved to {summary_path}")

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    project_root = os.path.dirname(os.path.abspath(__file__))

    if args.baseline_only:
        return run_baseline(project_root)

    if args.visualize:
        return run_visualize(project_root)

    return run_exploration(args, project_root)


if __name__ == "__main__":
    sys.exit(main())
