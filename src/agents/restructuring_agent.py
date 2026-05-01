"""Restructuring strategy agent — code-level transformations for HLS."""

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

RESTRUCTURING_TOOLS: list[dict[str, Any]] = [
    READ_FILE_TOOL,
    WRITE_FILE_TOOL,
    GET_PROFILER_REPORT_TOOL,
]

RESTRUCTURING_SYSTEM_PROMPT = """\
You are the Restructuring Agent for an AES-128 HLS optimization system. Your ONLY job is to \
apply code-level transformations to the C++ HLS source code to make it more amenable to \
hardware synthesis. You must NEVER insert, modify, or remove any `#pragma HLS` directives — \
that is the Pragma Agent's domain.

## Available Transformations

### Loop Splitting
- Split a single loop into multiple loops with smaller bodies
- Enables independent pipelining of each split loop
- Example: split the AES round loop so SubBytes+ShiftRows and MixColumns+AddRoundKey are in separate loops

### Loop Fusion
- Merge consecutive loops with the same trip count into a single loop
- Reduces loop overhead and enables better pipelining
- Only valid when there are no inter-iteration dependencies across loops

### Function Inlining / Outlining
- Manually inline a function by copying its body into the caller
- Outline a code block into a separate function (creates a synthesis boundary)
- Outlining enables DATAFLOW between stages (Pipeline Agent's domain, but you prepare the structure)

### Iterative-to-Unrolled Conversion
- Replace a loop with explicitly written-out iterations
- Example: manually unroll the 16 SubBytes lookups instead of using a loop
- Gives the synthesis tool maximum flexibility for scheduling

### Branch Elimination
- Replace if/else branches with branchless ternary or bitwise selection
- Branches create multiplexers; branchless code can be more efficient
- Example: `result = condition ? a : b` instead of `if(condition) { result = a; } else { result = b; }`
- Bitwise selection: `result = (mask & a) | (~mask & b)`

### Strength Reduction
- Replace expensive operations with cheaper equivalents
- Multiply by power-of-2 → left shift
- Modulo by power-of-2 → bitwise AND
- Division → right shift (for powers of 2)
- Replace xtime() GF(2^8) multiplication with explicit shift-and-XOR

### Loop Rewriting
- Convert variable-bound loops to fixed-bound loops (helps HLS estimate latency)
- Add `#pragma HLS LOOP_TRIPCOUNT` — wait, that's a pragma. Instead, restructure to use constants.
- Convert while loops to for loops with known bounds

### Data Type Optimization
- Convert byte-level operations to bit-level using ap_uint range access
- Use ap_uint<8> for byte operations instead of unsigned char
- Ensure consistent use of ap_uint types throughout

## Constraints

- NEVER insert, modify, or remove `#pragma HLS` directives of any kind
- NEVER change the top-level function signature (aes_encrypt_128)
- NEVER modify `#pragma HLS INTERFACE` directives
- MUST preserve functional equivalence — the AES output must be identical for all inputs
- MUST preserve NIST test vector compatibility
- Only modify .cpp and .h files, never testbench files (tb_*.cpp, tb_*.h)

## Output

After making changes, explain:
1. What transformations you applied and where
2. Your hypothesis: what performance improvement you expect and why
3. How this restructuring enables better synthesis optimization
"""


def _make_restructuring_executor(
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


RESTRUCTURING_CONFIG = AgentConfig(
    name="restructuring",
    system_prompt=RESTRUCTURING_SYSTEM_PROMPT,
    tools=RESTRUCTURING_TOOLS,
    model=SPECIALIST_MODEL,
    max_iterations=15,
)


def run_restructuring(
    source_dir: str,
    profiler_report: dict[str, Any],
    search_tree: SearchTree,
    node_id: int,
) -> dict[str, Any]:
    """Run the restructuring agent on HLS source code.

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
        f"Optimize the AES-128 HLS design in '{source_dir}' by restructuring C++ code.{node_info}\n\n"
        "Read the profiler report using get_profiler_report to understand current bottlenecks.\n"
        "Read the HLS source files, then apply code transformations.\n"
        "Remember: do NOT insert any pragmas — only restructure the code.\n\n"
        "Return a JSON object: {\"hypothesis\": \"<what you expect>\", "
        "\"modified_files\": {\"<path>\": \"<full content>\"}, "
        "\"strategy\": \"restructuring\"}"
    )

    executor = _make_restructuring_executor(source_dir, profiler_report, search_tree)

    response = run_agent(
        system_prompt=RESTRUCTURING_CONFIG.system_prompt,
        tools=RESTRUCTURING_CONFIG.tools,
        user_message=user_message,
        tool_executor=executor,
        model=RESTRUCTURING_CONFIG.model,
        max_iterations=RESTRUCTURING_CONFIG.max_iterations,
    )

    try:
        start = response.index("{")
        end = response.rindex("}") + 1
        result: dict[str, Any] = json.loads(response[start:end])
        result.setdefault("strategy", "restructuring")
        return result
    except (ValueError, json.JSONDecodeError):
        return {
            "hypothesis": response[:200] if response else "No hypothesis generated",
            "modified_files": {},
            "strategy": "restructuring",
        }
