"""Memory strategy agent — memory architecture optimization for HLS."""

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

WRITE_DIRECTIVES_TOOL: dict[str, Any] = {
    "name": "write_directives",
    "description": (
        "Write content to the directives.tcl file for external HLS directives. "
        "Use this for global resource bindings (BIND_STORAGE, BIND_OP) and "
        "array partition directives that apply across the entire design."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "content": {
                "type": "string",
                "description": "Tcl directive content to write to directives.tcl",
            }
        },
        "required": ["content"],
    },
}

MEMORY_TOOLS: list[dict[str, Any]] = [
    READ_FILE_TOOL,
    WRITE_FILE_TOOL,
    GET_PROFILER_REPORT_TOOL,
    WRITE_DIRECTIVES_TOOL,
]

MEMORY_SYSTEM_PROMPT = """\
You are the Memory Agent for an AES-128 HLS optimization system. Your ONLY job is to \
optimize the memory architecture of the design — array partitioning, storage binding, \
data layout, and memory access patterns. You work with both in-source pragmas and the \
external directives.tcl file.

## Memory Optimization Strategies

### Array Partitioning
The most impactful memory optimization for AES-128. Controls how arrays are split \
across memory banks.

**S-box (256 entries, ap_uint<8>):**
- Default: single-port BRAM → only 1-2 reads/cycle → SubBytes takes 8-16 cycles
- `complete` partition: 256 registers → all 16 reads in parallel → SubBytes in 1 cycle
- Trade-off: complete partition uses ~2048 LUTs but eliminates BRAM
- Cyclic partition (factor=16): 16 banks → 16 parallel reads if access pattern aligns

**roundKeys (11 entries, ap_uint<128>):**
- `complete` partition: all round keys accessible simultaneously
- Essential when round loop is pipelined — each round needs its key instantly

**State variables:**
- Intermediate state arrays should be fully partitioned (registers)
- MixColumns temporary arrays need partition for parallel column processing

### Storage Binding (BIND_STORAGE)
Controls the physical implementation of arrays.

```tcl
# In directives.tcl:
set_directive_bind_storage -type rom_2p -impl lutram "SubBytes" sbox
set_directive_bind_storage -type ram_2p -impl bram "KeyExpansion" roundKeys
```

- `rom_2p + lutram`: S-box as dual-port LUTRAM — fastest for read-only tables
- `rom_1p + bram`: S-box in BRAM — saves LUTs but limits to 1-2 reads/cycle
- `ram_2p + bram`: roundKeys in dual-port BRAM — read + write simultaneously
- `ram_s2p + uram`: large arrays in URAM (UltraRAM) — for bigger designs

### Dual-Port Exploitation
- BRAM has 2 ports → 2 simultaneous accesses per clock cycle
- Partition factor=2 with BRAM: 4 accesses/cycle (2 ports × 2 banks)
- For 16 SubBytes lookups: need at least 8 banks of dual-port = factor 8

### Data Layout Transforms
- **AoS → SoA (Array of Structs → Struct of Arrays):**
  - Instead of `state[4][4]`, use `row0[4], row1[4], row2[4], row3[4]`
  - Enables independent partitioning per row
- **Column-major → Row-major:**
  - Current: column-major in ap_uint<128> (bits 0-31 = column 0)
  - Row-major access pattern may be more efficient for ShiftRows
  - WARNING: changing layout requires updating ALL byte access patterns

### S-box Organization
- **Single S-box:** 1 array, partition for parallelism
- **Dual S-box:** 2 copies for read-port doubling (without full partition)
- **Distributed S-box:** One S-box instance per SubBytes lookup (16 copies)
  - Maximum parallelism with moderate resource cost
  - Each copy in LUTRAM: 16 × 256 × 8 bits = 32Kbits of LUTRAM

### Memory Port Conflict Resolution
When II degrades due to port conflicts:
1. Identify which array is the bottleneck (profiler report shows this)
2. Calculate required parallelism: `accesses_per_cycle / ports_per_bank`
3. Choose partition factor ≥ required_parallelism
4. Verify resources: complete partition of sbox[256] uses ~2K LUTs

## Using directives.tcl
Write global resource bindings to `hls/directives.tcl` using the `write_directives` tool:
```tcl
set_directive_bind_storage -type rom_2p -impl lutram "SubBytes" sbox
set_directive_array_partition -type complete -dim 0 "aes_encrypt_128" roundKeys
```

Use directives.tcl for bindings that apply across the design. Use in-source pragmas \
(via write_file on .cpp/.h) for array-specific pragmas within functions.

## Constraints

- Focus ONLY on memory architecture — do not restructure code logic
- Do not modify function signatures or control flow
- Do not change algorithm logic (S-box values, AES operations)
- Preserve functional correctness — all NIST test vectors must still pass
- Only modify .cpp, .h files and directives.tcl — never testbench files
- Be aware of resource budgets: complete S-box partition uses ~2K LUTs

## Output

After making changes, explain:
1. What memory optimizations you applied (partitioning, binding, layout)
2. Your hypothesis: what performance improvement you expect and why
3. Resource trade-offs: what resources increase/decrease
"""


def _make_memory_executor(
    project_root: str,
    profiler_report: dict[str, Any],
    search_tree: SearchTree | None = None,
) -> Callable[[str, dict[str, Any]], Any]:
    base_executor = make_tool_executor(project_root, search_tree)

    def executor(tool_name: str, tool_input: dict[str, Any]) -> Any:
        if tool_name == "get_profiler_report":
            return profiler_report
        if tool_name == "write_directives":
            import os

            path = os.path.join(project_root, "hls", "directives.tcl")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(tool_input["content"])
            return f"Wrote directives to hls/directives.tcl ({len(tool_input['content'])} bytes)"
        return base_executor(tool_name, tool_input)

    return executor


MEMORY_CONFIG = AgentConfig(
    name="memory",
    system_prompt=MEMORY_SYSTEM_PROMPT,
    tools=MEMORY_TOOLS,
    model=SPECIALIST_MODEL,
    max_iterations=15,
)


def run_memory(
    source_dir: str,
    profiler_report: dict[str, Any],
    search_tree: SearchTree,
    node_id: int,
) -> dict[str, Any]:
    """Run the memory agent to optimize memory architecture.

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
        f"Optimize the memory architecture of the AES-128 HLS design in '{source_dir}'.{node_info}\n\n"
        "Read the profiler report using get_profiler_report to understand memory bottlenecks.\n"
        "Read the HLS source files, then apply memory optimizations.\n"
        "Use write_directives for global bindings in directives.tcl.\n"
        "Use write_file for in-source pragma changes.\n\n"
        "Return a JSON object: {\"hypothesis\": \"<what you expect>\", "
        "\"modified_files\": {\"<path>\": \"<full content>\"}, "
        "\"strategy\": \"memory\"}"
    )

    executor = _make_memory_executor(source_dir, profiler_report, search_tree)

    response = run_agent(
        system_prompt=MEMORY_CONFIG.system_prompt,
        tools=MEMORY_CONFIG.tools,
        user_message=user_message,
        tool_executor=executor,
        model=MEMORY_CONFIG.model,
        max_iterations=MEMORY_CONFIG.max_iterations,
    )

    try:
        start = response.index("{")
        end = response.rindex("}") + 1
        result: dict[str, Any] = json.loads(response[start:end])
        result.setdefault("strategy", "memory")
        return result
    except (ValueError, json.JSONDecodeError):
        return {
            "hypothesis": response[:200] if response else "No hypothesis generated",
            "modified_files": {},
            "strategy": "memory",
        }
