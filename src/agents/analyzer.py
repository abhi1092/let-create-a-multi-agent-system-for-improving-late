"""Strategy selection logic based on profiler bottleneck analysis."""

from __future__ import annotations

from src.search_tree import SearchTree

ALL_STRATEGIES = ["pragma", "restructuring", "memory", "pipeline"]


def analyze_profiler_report(
    report: dict,
    search_tree: SearchTree,
    node_id: int,
) -> list[str]:
    """Recommend strategy agents based on bottleneck types in a profiler report.

    Mapping:
      - High loop latency / II > 1            -> 'pragma'
      - Non-inlined functions / complex flow   -> 'restructuring'
      - Memory port conflicts / high BRAM      -> 'memory'
      - No dataflow / sequential stages        -> 'pipeline'

    Strategies already tried as children of *node_id* are excluded.
    """
    node = search_tree.get_node(node_id)
    tried: set[str] = set()
    if node is not None:
        for child in search_tree.get_children(node_id):
            tried.add(child.strategy_agent)

    suggestions: list[str] = []

    bottlenecks = report.get("bottlenecks", [])
    recommendations = report.get("recommendations", {})
    overall = report.get("overall_metrics", {})

    bottleneck_types = {b.get("type", "").lower() for b in bottlenecks}

    if _should_suggest_pragma(bottleneck_types, overall, recommendations):
        suggestions.append("pragma")

    if _should_suggest_restructuring(bottleneck_types, recommendations):
        suggestions.append("restructuring")

    if _should_suggest_memory(bottleneck_types, overall, recommendations):
        suggestions.append("memory")

    if _should_suggest_pipeline(bottleneck_types, recommendations):
        suggestions.append("pipeline")

    if not suggestions:
        suggestions = list(ALL_STRATEGIES)

    return [s for s in suggestions if s not in tried]


def _should_suggest_pragma(
    types: set[str], overall: dict, recs: dict,
) -> bool:
    if any(t in types for t in ("loop_latency", "loop latency", "ii", "ii_degradation",
                                 "initiation_interval", "initiation interval")):
        return True
    ii = overall.get("ii") or overall.get("initiation_interval")
    if isinstance(ii, (int, float)) and ii > 1:
        return True
    if recs.get("pragma"):
        return True
    return False


def _should_suggest_restructuring(types: set[str], recs: dict) -> bool:
    if any(t in types for t in ("non_inlined", "non-inlined", "non_inlined_functions",
                                 "complex_control_flow", "complex control flow",
                                 "control_flow")):
        return True
    if recs.get("restructuring"):
        return True
    return False


def _should_suggest_memory(
    types: set[str], overall: dict, recs: dict,
) -> bool:
    if any(t in types for t in ("memory_port", "memory port", "memory_port_conflict",
                                 "memory_port_conflicts", "bram", "high_bram",
                                 "resource_distribution")):
        return True
    brams = overall.get("brams")
    if isinstance(brams, (int, float)) and brams > 10:
        return True
    if recs.get("memory"):
        return True
    return False


def _should_suggest_pipeline(types: set[str], recs: dict) -> bool:
    if any(t in types for t in ("no_dataflow", "no dataflow", "sequential",
                                 "sequential_stages", "dataflow")):
        return True
    if recs.get("pipeline"):
        return True
    return False


def select_strategies(
    node_id: int,
    tree: SearchTree,
    max_branches: int = 2,
) -> list[str]:
    """Budget-aware strategy selection.

    Returns up to *max_branches* untried strategies for *node_id*,
    prioritised by the number of untried strategies (diversity first).
    Falls back to all untried strategies when no profiler report is
    available on the node.
    """
    node = tree.get_node(node_id)
    if node is None:
        return []

    tried: set[str] = set()
    for child in tree.get_children(node_id):
        tried.add(child.strategy_agent)

    untried = [s for s in ALL_STRATEGIES if s not in tried]
    return untried[:max_branches]
