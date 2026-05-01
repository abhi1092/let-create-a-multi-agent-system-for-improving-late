"""Pragma strategy agent — inserts and tunes HLS pragmas."""

from __future__ import annotations

import json
from typing import Any, Callable

from src.agents.base import (
    READ_FILE_TOOL,
    SPECIALIST_MODEL,
    WRITE_FILE_TOOL,
    AgentConfig,
    make_tool_executor,
    run_agent,
)
from src.search_tree import SearchTree

GET_PROFILER_REPORT_TOOL: dict[str, Any] = {
    "name": "get_profiler_report",
    "description": (
        "Retrieve the most recent profiler report for the current node. "
        "Returns structured metrics, bottlenecks, and recommendations."
    ),
    "input_schema": {
        "type": "object",
        "properties": {},
    },
}

PRAGMA_TOOLS: list[dict[str, Any]] = [
    READ_FILE_TOOL,
    WRITE_FILE_TOOL,
    GET_PROFILER_REPORT_TOOL,
]

PRAGMA_SYSTEM_PROMPT = """\
You are the Pragma Agent for an AES-128 HLS optimization system. Your ONLY job is to \
insert, modify, or remove HLS pragmas in the C++ source code. You must NEVER restructure \
the code itself — no moving lines, renaming variables, changing control flow, or modifying \
algorithm logic. Only pragma directives.

## Available HLS Pragmas

### PIPELINE
```cpp
#pragma HLS PIPELINE II=<target_ii>
```
- Pipelines a loop or function so iterations overlap
- II (Initiation Interval): cycles between new inputs. II=1 is ideal (one input/cycle)
- Place inside the loop body or at the top of a function
- PIPELINE on an outer loop implies UNROLL of all inner loops

### UNROLL
```cpp
#pragma HLS UNROLL factor=<N>
```
- Replicates loop body N times (or fully if factor omitted)
- Full unroll: `#pragma HLS UNROLL` — converts loop to parallel hardware
- Partial unroll: `#pragma HLS UNROLL factor=4` — N copies executing in parallel
- Trade-off: more resources (LUTs, FFs) for lower latency

### ARRAY_PARTITION
```cpp
#pragma HLS ARRAY_PARTITION variable=<name> type=<cyclic|block|complete> dim=<D> factor=<F>
```
- `complete`: splits array into individual registers — maximum parallelism, maximum resources
- `cyclic factor=F`: interleaves elements across F banks — good for strided access
- `block factor=F`: contiguous chunks across F banks — good for sequential access
- `dim=1`: partition along first dimension; `dim=0` partitions all dimensions
- Critical for S-box (256 entries, 16 parallel lookups needed) and roundKeys (11 entries)

### INLINE
```cpp
#pragma HLS INLINE off
#pragma HLS INLINE recursive
```
- `INLINE` or `INLINE recursive`: merge function into caller — removes call overhead
- `INLINE off`: prevent inlining — creates a separate synthesis module (needed for DATAFLOW)

### LOOP_MERGE
```cpp
#pragma HLS LOOP_MERGE
```
- Merges consecutive loops with same trip count into a single loop
- Reduces total latency by eliminating loop overhead

### LOOP_FLATTEN
```cpp
#pragma HLS LOOP_FLATTEN
```
- Flattens nested loops into a single loop — improves pipelining
- Only works when inner loop bounds are constants

### BIND_STORAGE
```cpp
#pragma HLS BIND_STORAGE variable=<name> type=<ram_1p|ram_2p|rom_1p|rom_2p|ram_s2p> impl=<bram|uram|lutram>
```
- Controls memory implementation: BRAM (block RAM), URAM (ultra RAM), LUTRAM (distributed)
- `rom_2p` with `impl=lutram`: S-box as dual-port LUTRAM for parallel reads
- `ram_2p`: dual-port RAM for arrays needing simultaneous read+write

### BIND_OP
```cpp
#pragma HLS BIND_OP variable=<name> op=<mul|add|sub> impl=<dsp|fabric>
```
- Routes operations to DSP slices or fabric (LUT) logic
- `impl=fabric`: forces LUT-based implementation (saves DSPs)

### ALLOCATION
```cpp
#pragma HLS ALLOCATION function instances=<name> limit=<N>
```
- Limits hardware instances of a function or operation
- Reduces resources at the cost of latency (time-multiplexing)

### LATENCY
```cpp
#pragma HLS LATENCY min=<M> max=<N>
```
- Sets latency constraints on a region of code
- Useful for balancing pipeline stages

## Pragma Interaction Rules

1. PIPELINE on outer loop → inner loops are automatically fully unrolled
2. ARRAY_PARTITION complete → eliminates BRAM, uses registers — needed for full unroll
3. UNROLL + ARRAY_PARTITION must match: unrolling 16 S-box lookups needs partition factor >= 16
4. PIPELINE II=1 + memory port conflict → II degrades; fix with ARRAY_PARTITION
5. INLINE off + DATAFLOW: functions must NOT be inlined for DATAFLOW to work
6. LOOP_FLATTEN requires constant inner bounds and no logic between loops

## Constraints

- NEVER modify C++ code logic — only insert `#pragma HLS` directives
- NEVER change variable names, types, function signatures, or control flow
- NEVER add, remove, or reorder statements (except pragmas)
- Preserve existing `#pragma HLS INTERFACE` directives (required for synthesis)
- Place pragmas at the correct scope (inside the loop/function they target)
- When modifying pragmas, replace the old pragma line, don't duplicate

## Output

After making changes, explain:
1. What pragmas you inserted/modified and where
2. Your hypothesis: what performance improvement you expect and why
3. Expected resource impact (more LUTs? fewer BRAMs? etc.)
"""


def _make_pragma_executor(
    project_root: str,
    profiler_report: dict[str, Any],
    search_tree: SearchTree | None = None,
) -> Callable[[str, dict[str, Any]], Any]:
    base_executor = make_tool_executor(project_root, search_tree)

    def executor(tool_name: str, tool_input: dict[str, Any]) -> Any:
        if tool_name == "get_profiler_report":
            return profiler_report
        return base_executor(tool_name, tool_input)

    return executor


PRAGMA_CONFIG = AgentConfig(
    name="pragma",
    system_prompt=PRAGMA_SYSTEM_PROMPT,
    tools=PRAGMA_TOOLS,
    model=SPECIALIST_MODEL,
    max_iterations=15,
)


def run_pragma(
    source_dir: str,
    profiler_report: dict[str, Any],
    search_tree: SearchTree,
    node_id: int,
) -> dict[str, Any]:
    """Run the pragma agent to optimize HLS code with pragma insertions.

    Returns: {hypothesis, modified_files, strategy}
    """
    node = search_tree.get_node(node_id)
    node_info = ""
    if node is not None:
        node_info = (
            f"\nCurrent node: {node_id} (parent: {node.parent_id}, "
            f"strategy: {node.strategy_agent})"
        )

    user_message = (
        f"Optimize the AES-128 HLS design in '{source_dir}' by inserting HLS pragmas.{node_info}\n\n"
        "Read the profiler report using get_profiler_report to understand current bottlenecks.\n"
        "Read the HLS source files, then insert appropriate pragmas.\n\n"
        "Return a JSON object: {\"hypothesis\": \"<what you expect>\", "
        "\"modified_files\": {\"<path>\": \"<full content>\"}, "
        "\"strategy\": \"pragma\"}"
    )

    executor = _make_pragma_executor(source_dir, profiler_report, search_tree)

    response = run_agent(
        system_prompt=PRAGMA_CONFIG.system_prompt,
        tools=PRAGMA_CONFIG.tools,
        user_message=user_message,
        tool_executor=executor,
        model=PRAGMA_CONFIG.model,
        max_iterations=PRAGMA_CONFIG.max_iterations,
    )

    try:
        start = response.index("{")
        end = response.rindex("}") + 1
        result: dict[str, Any] = json.loads(response[start:end])
        result.setdefault("strategy", "pragma")
        return result
    except (ValueError, json.JSONDecodeError):
        return {
            "hypothesis": response[:200] if response else "No hypothesis generated",
            "modified_files": {},
            "strategy": "pragma",
        }
