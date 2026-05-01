"""
Search tree data structure for HLS optimization exploration.

Manages a tree of optimization nodes where each node represents a code state
produced by a strategy agent. Supports branching, pruning, merging, scoring,
Pareto frontier computation, UCB1-based selection, and ASCII visualization.

No external dependencies beyond Python 3.11+ stdlib.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class NodeStatus(str, Enum):
    """Status of a search tree node."""
    VALID = "valid"
    REJECTED_CSIM = "rejected_csim"
    REJECTED_CSYNTH = "rejected_csynth"
    PRUNED = "pruned"
    MERGED = "merged"


# ---------------------------------------------------------------------------
# SearchNode
# ---------------------------------------------------------------------------

@dataclass
class SearchNode:
    """A single node in the HLS optimization search tree."""

    node_id: int
    parent_id: Optional[int]
    code_snapshot: str                          # hash of HLS source files
    strategy_agent: str                         # pragma | restructuring | memory | pipeline | merge | baseline
    hypothesis: str
    metrics: dict = field(default_factory=dict)
    composite_score: float = 0.0
    status: NodeStatus = NodeStatus.VALID
    children: list[int] = field(default_factory=list)
    decision: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    # --- UCB1 bookkeeping (not persisted in the spec JSON, but useful) ---
    visit_count: int = 0
    total_reward: float = 0.0

    # ------------------------------------------------------------------
    # Serialization helpers
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        """Serialize to a plain dict matching the spec's JSON schema."""
        return {
            "node_id": self.node_id,
            "parent_id": self.parent_id,
            "code_snapshot": self.code_snapshot,
            "strategy_agent": self.strategy_agent,
            "hypothesis": self.hypothesis,
            "metrics": dict(self.metrics),
            "composite_score": self.composite_score,
            "status": self.status.value,
            "children": list(self.children),
            "decision": self.decision,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, d: dict) -> SearchNode:
        """Deserialize from a plain dict."""
        return cls(
            node_id=d["node_id"],
            parent_id=d.get("parent_id"),
            code_snapshot=d.get("code_snapshot", ""),
            strategy_agent=d.get("strategy_agent", ""),
            hypothesis=d.get("hypothesis", ""),
            metrics=d.get("metrics", {}),
            composite_score=d.get("composite_score", 0.0),
            status=NodeStatus(d.get("status", "valid")),
            children=d.get("children", []),
            decision=d.get("decision", ""),
            timestamp=d.get("timestamp", datetime.now(timezone.utc).isoformat()),
        )


# ---------------------------------------------------------------------------
# Default scoring weights
# ---------------------------------------------------------------------------

DEFAULT_WEIGHTS: dict[str, float] = {
    "latency_cycles": -0.40,   # negative = lower is better
    "ii": -0.20,               # negative = lower is better
    "throughput_gbps": 0.25,   # positive = higher is better
    "luts": -0.05,             # negative = lower is better (resource penalty)
    "ffs": -0.03,
    "brams": -0.03,
    "dsps": -0.04,
}

# Reference ranges for normalizing each metric to [0, 1].
# Adjust these to match your target device / expected ranges.
DEFAULT_METRIC_RANGES: dict[str, tuple[float, float]] = {
    "latency_cycles": (1.0, 200.0),
    "ii": (1.0, 50.0),
    "throughput_gbps": (0.1, 20.0),
    "luts": (0.0, 1_200_000.0),      # Alveo U200 ~1.18M LUTs
    "ffs": (0.0, 2_400_000.0),
    "brams": (0.0, 2160.0),
    "dsps": (0.0, 6840.0),
}


# ---------------------------------------------------------------------------
# SearchTree
# ---------------------------------------------------------------------------

class SearchTree:
    """
    Tree of HLS optimization exploration nodes.

    Nodes are stored in a flat dict keyed by node_id for O(1) lookup.
    Parent-child relationships are maintained via parent_id / children fields.
    """

    def __init__(
        self,
        weights: Optional[dict[str, float]] = None,
        metric_ranges: Optional[dict[str, tuple[float, float]]] = None,
    ):
        self._nodes: dict[int, SearchNode] = {}
        self._next_id: int = 0
        self._weights = weights or dict(DEFAULT_WEIGHTS)
        self._metric_ranges = metric_ranges or dict(DEFAULT_METRIC_RANGES)

    # ------------------------------------------------------------------
    # Core CRUD
    # ------------------------------------------------------------------

    def add_node(
        self,
        parent_id: Optional[int],
        code_snapshot: str,
        strategy_agent: str,
        hypothesis: str,
        metrics: Optional[dict] = None,
        status: NodeStatus = NodeStatus.VALID,
        decision: str = "",
    ) -> SearchNode:
        """Create a new node, attach it to its parent, and return it."""
        node_id = self._next_id
        self._next_id += 1

        node = SearchNode(
            node_id=node_id,
            parent_id=parent_id,
            code_snapshot=code_snapshot,
            strategy_agent=strategy_agent,
            hypothesis=hypothesis,
            metrics=metrics or {},
            status=status,
            decision=decision,
        )

        if metrics:
            node.composite_score = self.compute_composite_score(metrics)

        self._nodes[node_id] = node

        # Link to parent
        if parent_id is not None:
            parent = self._nodes.get(parent_id)
            if parent is None:
                raise ValueError(f"Parent node {parent_id} does not exist")
            parent.children.append(node_id)

        return node

    def get_node(self, node_id: int) -> Optional[SearchNode]:
        """Return the node with the given ID, or None."""
        return self._nodes.get(node_id)

    def get_children(self, node_id: int) -> list[SearchNode]:
        """Return direct children of a node."""
        node = self._nodes.get(node_id)
        if node is None:
            return []
        return [self._nodes[cid] for cid in node.children if cid in self._nodes]

    def get_siblings(self, node_id: int) -> list[SearchNode]:
        """Return siblings of a node (other children of the same parent), excluding self."""
        node = self._nodes.get(node_id)
        if node is None or node.parent_id is None:
            return []
        parent = self._nodes[node.parent_id]
        return [
            self._nodes[cid]
            for cid in parent.children
            if cid != node_id and cid in self._nodes
        ]

    def get_path_to_root(self, node_id: int) -> list[SearchNode]:
        """
        Return the path from the given node up to the root (inclusive).
        First element is the given node, last element is the root.
        """
        path: list[SearchNode] = []
        current = self._nodes.get(node_id)
        visited: set[int] = set()  # cycle guard
        while current is not None and current.node_id not in visited:
            visited.add(current.node_id)
            path.append(current)
            if current.parent_id is not None:
                current = self._nodes.get(current.parent_id)
            else:
                break
        return path

    def get_leaf_nodes(self, include_pruned: bool = False) -> list[SearchNode]:
        """Return all leaf nodes (nodes with no children)."""
        leaves = []
        for node in self._nodes.values():
            if len(node.children) == 0:
                rejected = (NodeStatus.PRUNED, NodeStatus.REJECTED_CSIM, NodeStatus.REJECTED_CSYNTH)
                if include_pruned or node.status not in rejected:
                    leaves.append(node)
        return leaves

    def get_best_node(self) -> Optional[SearchNode]:
        """Return the valid node with the highest composite score."""
        valid = [n for n in self._nodes.values() if n.status == NodeStatus.VALID]
        if not valid:
            return None
        return max(valid, key=lambda n: n.composite_score)

    @property
    def root(self) -> Optional[SearchNode]:
        """Return the root node (node with parent_id=None)."""
        for node in self._nodes.values():
            if node.parent_id is None:
                return node
        return None

    @property
    def size(self) -> int:
        return len(self._nodes)

    @property
    def depth(self) -> int:
        """Maximum depth of the tree (root = depth 0)."""
        if not self._nodes:
            return -1
        max_depth = 0
        for node in self._nodes.values():
            d = len(self.get_path_to_root(node.node_id)) - 1
            max_depth = max(max_depth, d)
        return max_depth

    # ------------------------------------------------------------------
    # Pruning
    # ------------------------------------------------------------------

    def prune_subtree(self, node_id: int, reason: str = "") -> list[int]:
        """
        Mark a node and all its descendants as PRUNED.
        Returns the list of pruned node IDs.
        """
        pruned_ids: list[int] = []
        stack = [node_id]
        while stack:
            nid = stack.pop()
            node = self._nodes.get(nid)
            if node is None:
                continue
            node.status = NodeStatus.PRUNED
            if reason and not node.decision:
                node.decision = f"PRUNED: {reason}"
            pruned_ids.append(nid)
            stack.extend(node.children)
        return pruned_ids

    # ------------------------------------------------------------------
    # Composite scoring
    # ------------------------------------------------------------------

    def compute_composite_score(
        self,
        metrics: dict,
        weights: Optional[dict[str, float]] = None,
        metric_ranges: Optional[dict[str, tuple[float, float]]] = None,
    ) -> float:
        """
        Compute a composite score from raw metrics.

        Each metric is normalized to [0, 1] using (value - lo) / (hi - lo),
        then multiplied by its weight. The final score is the sum.

        Weights can be negative (lower-is-better) or positive (higher-is-better).
        The sign is applied *after* normalization so a weight of -0.40 on
        latency_cycles means "lower latency contributes positively to the score."

        Returns a float typically in [-1, 1] but not clamped.
        """
        w = weights or self._weights
        r = metric_ranges or self._metric_ranges
        score = 0.0
        for metric_name, weight in w.items():
            value = metrics.get(metric_name)
            if value is None:
                continue
            lo, hi = r.get(metric_name, (0.0, 1.0))
            if hi == lo:
                normalized = 0.5
            else:
                normalized = max(0.0, min(1.0, (value - lo) / (hi - lo)))
            # For negative weights (lower-is-better): invert so lower value -> higher contribution
            if weight < 0:
                score += abs(weight) * (1.0 - normalized)
            else:
                score += weight * normalized
        return round(score, 6)

    def recompute_all_scores(self) -> None:
        """Recompute composite_score for every node (e.g., after weight changes)."""
        for node in self._nodes.values():
            if node.metrics:
                node.composite_score = self.compute_composite_score(node.metrics)

    # ------------------------------------------------------------------
    # Pareto frontier
    # ------------------------------------------------------------------

    def pareto_frontier(
        self,
        objectives: Optional[list[str]] = None,
        minimize: Optional[set[str]] = None,
    ) -> list[SearchNode]:
        """
        Find the Pareto frontier across valid nodes.

        Args:
            objectives: List of metric keys to consider.
                        Default: ["latency_cycles", "luts"].
            minimize:   Set of objective names where lower is better.
                        Default: {"latency_cycles", "luts"}.

        Returns:
            List of non-dominated SearchNode objects.
        """
        if objectives is None:
            objectives = ["latency_cycles", "luts"]
        if minimize is None:
            minimize = {"latency_cycles", "luts"}

        valid_nodes = [n for n in self._nodes.values() if n.status == NodeStatus.VALID]

        def dominates(a: SearchNode, b: SearchNode) -> bool:
            """True if a dominates b (a is at least as good on all objectives, strictly better on at least one)."""
            dominated_all = True
            strictly_better_any = False
            for obj in objectives:
                va = a.metrics.get(obj, float("inf"))
                vb = b.metrics.get(obj, float("inf"))
                if obj in minimize:
                    if va > vb:
                        dominated_all = False
                        break
                    if va < vb:
                        strictly_better_any = True
                else:
                    if va < vb:
                        dominated_all = False
                        break
                    if va > vb:
                        strictly_better_any = True
            return dominated_all and strictly_better_any

        frontier: list[SearchNode] = []
        for candidate in valid_nodes:
            is_dominated = False
            new_frontier: list[SearchNode] = []
            for existing in frontier:
                if dominates(existing, candidate):
                    is_dominated = True
                    break
                if not dominates(candidate, existing):
                    new_frontier.append(existing)
            if not is_dominated:
                new_frontier.append(candidate)
                frontier = new_frontier
        return frontier

    # ------------------------------------------------------------------
    # SELECT strategy: UCB1 / UCT
    # ------------------------------------------------------------------

    def select_ucb1(
        self,
        exploration_constant: float = 1.41,
        strategy_agents: Optional[list[str]] = None,
        max_depth: int = 8,
    ) -> Optional[SearchNode]:
        """
        Select the most promising leaf node to explore next using UCB1.

        UCB1 score = (mean_reward) + C * sqrt(ln(N_parent) / n_i)

        where:
          - mean_reward = total_reward / visit_count  (exploitation)
          - N_parent = parent's visit_count
          - n_i = this node's visit_count
          - C = exploration_constant (sqrt(2) ~ 1.41 is standard)

        For nodes that haven't been visited yet (visit_count == 0), the UCB1
        score is infinity (always explore unvisited nodes first).

        Additionally considers:
          - Only valid, non-pruned leaf nodes
          - Depth limit: skip nodes at max_depth
          - Untried strategies: bonus for nodes where not all strategy_agents
            have been tried among their children

        Returns the selected leaf node, or None if no expandable node exists.
        """
        candidates = self.get_leaf_nodes(include_pruned=False)
        if not candidates:
            return None

        all_agents = set(strategy_agents or ["pragma", "restructuring", "memory", "pipeline"])

        best_score = -float("inf")
        best_node: Optional[SearchNode] = None

        for node in candidates:
            # Depth check
            depth = len(self.get_path_to_root(node.node_id)) - 1
            if depth >= max_depth:
                continue

            # --- UCB1 calculation ---
            if node.visit_count == 0:
                ucb = float("inf")
            else:
                mean_reward = node.total_reward / node.visit_count
                parent = self._nodes.get(node.parent_id) if node.parent_id is not None else None
                parent_visits = parent.visit_count if parent and parent.visit_count > 0 else 1
                exploration = exploration_constant * math.sqrt(
                    math.log(parent_visits) / node.visit_count
                )
                ucb = mean_reward + exploration

            # --- Untried strategy bonus ---
            # Nodes where fewer strategies have been tried get a bonus
            tried_agents = {
                self._nodes[cid].strategy_agent
                for cid in node.children
                if cid in self._nodes
            }
            untried = all_agents - tried_agents
            strategy_bonus = len(untried) / max(len(all_agents), 1) * 0.5

            final_score = ucb + strategy_bonus

            if final_score > best_score:
                best_score = final_score
                best_node = node

        return best_node

    def backpropagate(self, node_id: int, reward: float) -> None:
        """
        After evaluating a node, propagate the reward up to the root.
        Increments visit_count and accumulates total_reward along the path.
        """
        path = self.get_path_to_root(node_id)
        for node in path:
            node.visit_count += 1
            node.total_reward += reward

    def select_best_score(self) -> Optional[SearchNode]:
        """
        Simple greedy selection: pick the valid leaf with the highest composite_score.
        Useful as a baseline before switching to UCB1.
        """
        candidates = self.get_leaf_nodes(include_pruned=False)
        if not candidates:
            return None
        return max(candidates, key=lambda n: n.composite_score)

    # ------------------------------------------------------------------
    # JSON serialization / deserialization
    # ------------------------------------------------------------------

    def save(self, path: str) -> None:
        """Save the tree to a JSON file."""
        data = {
            "metadata": {
                "total_nodes": len(self._nodes),
                "next_id": self._next_id,
                "weights": self._weights,
                "metric_ranges": {k: list(v) for k, v in self._metric_ranges.items()},
                "saved_at": datetime.now(timezone.utc).isoformat(),
            },
            "nodes": [node.to_dict() for node in self._nodes.values()],
        }
        with open(path, "w") as f:
            json.dump(data, f, indent=2)

    @classmethod
    def load(cls, path: str) -> SearchTree:
        """Load a tree from a JSON file."""
        with open(path, "r") as f:
            data = json.load(f)

        meta = data.get("metadata", {})
        weights = meta.get("weights", None)
        raw_ranges = meta.get("metric_ranges", None)
        metric_ranges = None
        if raw_ranges:
            metric_ranges = {k: tuple(v) for k, v in raw_ranges.items()}

        tree = cls(weights=weights, metric_ranges=metric_ranges)

        for nd in data.get("nodes", []):
            node = SearchNode.from_dict(nd)
            tree._nodes[node.node_id] = node

        tree._next_id = meta.get("next_id", max((n.node_id for n in tree._nodes.values()), default=-1) + 1)
        return tree

    # ------------------------------------------------------------------
    # Summary / statistics
    # ------------------------------------------------------------------

    def summary(self) -> dict:
        """Return a summary dict suitable for results/summary.json."""
        root = self.root
        best = self.get_best_node()
        valid_count = sum(1 for n in self._nodes.values() if n.status == NodeStatus.VALID)
        pruned_count = sum(1 for n in self._nodes.values() if n.status == NodeStatus.PRUNED)
        merged_count = sum(1 for n in self._nodes.values() if n.status == NodeStatus.MERGED)
        rejected_count = sum(
            1 for n in self._nodes.values()
            if n.status in (NodeStatus.REJECTED_CSIM, NodeStatus.REJECTED_CSYNTH)
        )

        best_path = []
        if best:
            best_path = [
                {"node_id": n.node_id, "strategy_agent": n.strategy_agent}
                for n in reversed(self.get_path_to_root(best.node_id))
            ]

        improvement = {}
        if root and best and root.metrics and best.metrics:
            for key in root.metrics:
                rv = root.metrics[key]
                bv = best.metrics.get(key)
                if rv and bv and rv != 0:
                    improvement[key] = round((bv - rv) / abs(rv) * 100, 2)

        pareto = self.pareto_frontier()
        pareto_nodes = [
            {"node_id": n.node_id, "latency_cycles": n.metrics.get("latency_cycles"), "luts": n.metrics.get("luts")}
            for n in pareto
        ]

        return {
            "total_nodes": len(self._nodes),
            "valid": valid_count,
            "pruned": pruned_count,
            "merged": merged_count,
            "rejected": rejected_count,
            "root_metrics": root.metrics if root else {},
            "best_node_id": best.node_id if best else None,
            "best_metrics": best.metrics if best else {},
            "best_composite_score": best.composite_score if best else None,
            "improvement_pct": improvement,
            "best_path": best_path,
            "pareto_frontier": pareto_nodes,
        }

    # ------------------------------------------------------------------
    # ASCII visualization
    # ------------------------------------------------------------------

    def visualize(self, mark_best: bool = True) -> str:
        """
        Render the tree as ASCII art matching the spec's output format.

        Example output:
          [0] baseline (130 cyc, 0.98 Gbps)
          +-- [1] pragma: pipeline round loop (45 cyc) ok
          |   +-- [3] memory: partition S-box (28 cyc) ok
          |   |   +-- [7] pragma: partition + unroll (13 cyc) * BEST
          |   |   \\-- [8] restructuring: unroll rounds (19 cyc) ok
          |   \\-- [4] restructuring: inline functions (40 cyc) x pruned
          \\-- [2] pipeline: dataflow decomp (52 cyc) ok
              \\-- [5] pragma: pipeline stages (22 cyc) ok
        """
        root = self.root
        if root is None:
            return "(empty tree)"

        best = self.get_best_node()
        best_id = best.node_id if best and mark_best else -1
        lines: list[str] = []
        self._vis_recurse(root, "", True, lines, best_id, is_root=True)
        return "\n".join(lines)

    def _vis_recurse(
        self,
        node: SearchNode,
        prefix: str,
        is_last: bool,
        lines: list[str],
        best_id: int,
        is_root: bool = False,
    ) -> None:
        # Build the node label
        latency = node.metrics.get("latency_cycles", "?")
        throughput = node.metrics.get("throughput_gbps")
        tp_str = f", {throughput:.2f} Gbps" if throughput is not None else ""

        # Truncate hypothesis for display
        hyp = node.hypothesis[:40] if node.hypothesis else node.strategy_agent
        label = f"[{node.node_id}] {node.strategy_agent}: {hyp} ({latency} cyc{tp_str})"

        # Status suffix
        if node.node_id == best_id:
            suffix = " * BEST"
        elif node.status == NodeStatus.PRUNED:
            suffix = " x pruned"
        elif node.status == NodeStatus.REJECTED_CSIM:
            suffix = " x csim-fail"
        elif node.status == NodeStatus.REJECTED_CSYNTH:
            suffix = " x csynth-fail"
        elif node.status == NodeStatus.MERGED:
            suffix = " ~ merged"
        else:
            suffix = " ok"

        if is_root:
            connector = ""
            child_prefix = ""
        else:
            connector = "\\-- " if is_last else "+-- "
            child_prefix = "    " if is_last else "|   "

        lines.append(f"{prefix}{connector}{label}{suffix}")

        children = self.get_children(node.node_id)
        for i, child in enumerate(children):
            last = i == len(children) - 1
            self._vis_recurse(child, prefix + child_prefix, last, lines, best_id)

    # ------------------------------------------------------------------
    # Convenience: all nodes iterator
    # ------------------------------------------------------------------

    def all_nodes(self) -> list[SearchNode]:
        """Return all nodes sorted by node_id."""
        return sorted(self._nodes.values(), key=lambda n: n.node_id)

    def valid_nodes(self) -> list[SearchNode]:
        """Return all valid nodes sorted by composite_score descending."""
        return sorted(
            (n for n in self._nodes.values() if n.status == NodeStatus.VALID),
            key=lambda n: n.composite_score,
            reverse=True,
        )


# ---------------------------------------------------------------------------
# Self-test / demo
# ---------------------------------------------------------------------------

def _demo() -> None:
    """Build a small example tree matching the spec's sample output."""
    tree = SearchTree()

    # Root: baseline
    tree.add_node(
        parent_id=None,
        code_snapshot="abc123",
        strategy_agent="baseline",
        hypothesis="Initial AES-128 implementation",
        metrics={"latency_cycles": 130, "ii": 10, "throughput_gbps": 0.98,
                 "frequency_mhz": 250, "luts": 1200, "ffs": 900, "brams": 2, "dsps": 0},
    )

    # Node 1: pragma agent
    tree.add_node(
        parent_id=0,
        code_snapshot="def456",
        strategy_agent="pragma",
        hypothesis="pipeline round loop",
        metrics={"latency_cycles": 45, "ii": 5, "throughput_gbps": 2.84,
                 "frequency_mhz": 250, "luts": 2400, "ffs": 1500, "brams": 2, "dsps": 0},
    )

    # Node 2: pipeline agent
    tree.add_node(
        parent_id=0,
        code_snapshot="ghi789",
        strategy_agent="pipeline",
        hypothesis="dataflow decomp",
        metrics={"latency_cycles": 52, "ii": 4, "throughput_gbps": 2.46,
                 "frequency_mhz": 250, "luts": 2800, "ffs": 1800, "brams": 4, "dsps": 0},
    )

    # Node 3: memory agent (child of 1)
    tree.add_node(
        parent_id=1,
        code_snapshot="jkl012",
        strategy_agent="memory",
        hypothesis="partition S-box",
        metrics={"latency_cycles": 28, "ii": 2, "throughput_gbps": 4.57,
                 "frequency_mhz": 250, "luts": 5200, "ffs": 3200, "brams": 0, "dsps": 0},
    )

    # Node 4: restructuring agent (child of 1) -- will be pruned
    tree.add_node(
        parent_id=1,
        code_snapshot="mno345",
        strategy_agent="restructuring",
        hypothesis="inline functions",
        metrics={"latency_cycles": 40, "ii": 5, "throughput_gbps": 3.20,
                 "frequency_mhz": 250, "luts": 2600, "ffs": 1600, "brams": 2, "dsps": 0},
    )

    # Node 5: pragma agent (child of 2)
    tree.add_node(
        parent_id=2,
        code_snapshot="pqr678",
        strategy_agent="pragma",
        hypothesis="pipeline stages",
        metrics={"latency_cycles": 22, "ii": 1, "throughput_gbps": 5.82,
                 "frequency_mhz": 250, "luts": 6500, "ffs": 4000, "brams": 0, "dsps": 0},
    )

    # Node 6 (not in spec diagram but used for demo): placeholder skip

    # Node 7: pragma agent (child of 3) -- best node
    tree.add_node(
        parent_id=3,
        code_snapshot="stu901",
        strategy_agent="pragma",
        hypothesis="partition + unroll",
        metrics={"latency_cycles": 13, "ii": 1, "throughput_gbps": 9.85,
                 "frequency_mhz": 250, "luts": 8932, "ffs": 6120, "brams": 0, "dsps": 0},
    )

    # Node 8: restructuring agent (child of 3)
    tree.add_node(
        parent_id=3,
        code_snapshot="vwx234",
        strategy_agent="restructuring",
        hypothesis="unroll rounds",
        metrics={"latency_cycles": 19, "ii": 1, "throughput_gbps": 6.74,
                 "frequency_mhz": 250, "luts": 7400, "ffs": 5000, "brams": 0, "dsps": 0},
    )

    # Prune node 4
    tree.prune_subtree(4, reason="No improvement over parent")

    # --- Demo operations ---
    print("=== TREE VISUALIZATION ===")
    print(tree.visualize())
    print()

    print("=== BEST NODE ===")
    best = tree.get_best_node()
    if best:
        print(f"Node {best.node_id}: {best.strategy_agent} | score={best.composite_score:.4f}")
        print(f"  Metrics: {best.metrics}")
    print()

    print("=== PATH TO ROOT (from best) ===")
    if best:
        path = tree.get_path_to_root(best.node_id)
        print(" -> ".join(f"[{n.node_id}] {n.strategy_agent}" for n in path))
    print()

    print("=== LEAF NODES ===")
    for leaf in tree.get_leaf_nodes():
        print(f"  [{leaf.node_id}] {leaf.strategy_agent} score={leaf.composite_score:.4f}")
    print()

    print("=== PARETO FRONTIER (latency vs luts) ===")
    for n in tree.pareto_frontier():
        print(f"  [{n.node_id}] latency={n.metrics.get('latency_cycles')} luts={n.metrics.get('luts')}")
    print()

    print("=== UCB1 SELECT ===")
    selected = tree.select_ucb1()
    if selected:
        print(f"  Selected node [{selected.node_id}] {selected.strategy_agent}")
    print()

    print("=== SIBLINGS of node 3 ===")
    for sib in tree.get_siblings(3):
        print(f"  [{sib.node_id}] {sib.strategy_agent} ({sib.status.value})")
    print()

    print("=== SUMMARY ===")
    import pprint
    pprint.pprint(tree.summary())
    print()

    # Save / load round-trip
    tree.save("/tmp/search_tree_demo.json")
    tree2 = SearchTree.load("/tmp/search_tree_demo.json")
    print("=== ROUND-TRIP: loaded tree visualization ===")
    print(tree2.visualize())


if __name__ == "__main__":
    _demo()
