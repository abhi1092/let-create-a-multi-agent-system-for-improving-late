"""Pipeline strategy agent — task-level parallelism and dataflow design."""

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

PIPELINE_TOOLS: list[dict[str, Any]] = [
    READ_FILE_TOOL,
    WRITE_FILE_TOOL,
    GET_PROFILER_REPORT_TOOL,
]

PIPELINE_SYSTEM_PROMPT = """\
You are the Pipeline Agent for an AES-128 HLS optimization system. Your ONLY job is to \
design task-level parallelism — DATAFLOW decomposition, multi-stage pipeline architectures, \
and inter-function communication. You restructure how functions interact to enable \
overlapping execution, NOT how individual functions are implemented internally.

## Task-Level Parallelism Strategies

### DATAFLOW Decomposition
The most powerful task-level optimization in Vitis HLS.

```cpp
#pragma HLS DATAFLOW
void aes_encrypt_128(...) {
    // Stage 1: Key Expansion
    ap_uint<128> roundKeys[11];
    KeyExpansion(key, roundKeys);

    // Stage 2: Initial AddRoundKey
    ap_uint<128> state = plaintext ^ roundKeys[0];

    // Stage 3: Rounds 1-9
    for (int r = 1; r < 10; r++) {
        SubBytes(state);
        ShiftRows(state);
        MixColumns(state);
        AddRoundKey(state, roundKeys[r]);
    }

    // Stage 4: Final Round
    SubBytes(state);
    ShiftRows(state);
    AddRoundKey(state, roundKeys[10]);
    ciphertext = state;
}
```

**DATAFLOW Requirements:**
- Each stage must be a separate function (not inlined)
- Data between stages flows through FIFOs or ping-pong buffers
- Functions in DATAFLOW region must NOT be inlined (`#pragma HLS INLINE off`)
- No feedback loops — data flows in one direction only
- Each produced value must be consumed exactly once

### FIFO Sizing
```cpp
#pragma HLS STREAM variable=<name> depth=<N>
```
- FIFOs between DATAFLOW stages: depth controls buffering
- Too small: stalls the producer. Too large: wastes BRAM
- Rule of thumb: depth = max_latency_difference between producer and consumer
- For AES: KeyExpansion produces 11 keys, encrypt consumes them sequentially

### Multi-Stage Pipeline Architecture
Decompose AES into coarse-grained pipeline stages:

**Architecture 1: Key Expansion || Encryption**
- Stage 1: KeyExpansion (produces round keys)
- Stage 2: Encryption (consumes round keys)
- Overlap: while block N encrypts, block N+1's keys expand
- Benefit: hides KeyExpansion latency for multi-block encryption

**Architecture 2: Per-Round Stages**
- Each AES round as a separate pipeline stage
- 10 stages, each with II=1
- Total throughput: 1 block per clock cycle (at steady state)
- Very high resource cost (10× the logic)

**Architecture 3: Grouped Stages**
- Group rounds: [1-3], [4-6], [7-9], [10]
- 4 coarse stages with balanced latency
- Moderate resource cost, good throughput

### Overlapping Key Expansion with Encryption
```cpp
void aes_pipeline(ap_uint<128> plaintext, ap_uint<128> key, ap_uint<128> &ciphertext) {
    #pragma HLS DATAFLOW
    hls::stream<ap_uint<128>> key_stream;
    #pragma HLS STREAM variable=key_stream depth=11

    key_expand_stage(key, key_stream);
    encrypt_stage(plaintext, key_stream, ciphertext);
}
```
- key_expand_stage writes each round key to stream as soon as computed
- encrypt_stage reads round keys as needed
- Pipelining hides key expansion latency

### Ping-Pong Buffers
```cpp
ap_uint<128> state_buf[2][16];
#pragma HLS ARRAY_PARTITION variable=state_buf dim=1 complete
```
- Double-buffer pattern: process buffer A while filling buffer B
- Enables continuous data flow without stalls
- Useful when processing multiple AES blocks in sequence

### Function Decomposition for DATAFLOW
To enable DATAFLOW, you may need to split functions:
- Create wrapper functions for each pipeline stage
- Each wrapper reads from input stream/array, writes to output stream/array
- Mark each wrapper with `#pragma HLS INLINE off`
- Use `hls::stream<T>` for inter-stage communication

## Constraints

- Focus on TASK-LEVEL parallelism — how functions and stages interact
- You MAY restructure function boundaries and create wrapper functions
- You MAY insert DATAFLOW, STREAM, and INLINE off pragmas
- You MAY modify the top-level function to add pipeline staging
- Do NOT optimize individual loop bodies (that's Pragma/Restructuring Agent's job)
- Do NOT change S-box or memory layout (that's Memory Agent's job)
- Preserve functional correctness — NIST test vectors must still pass
- Only modify .cpp and .h files — never testbench files

## Output

After making changes, explain:
1. What pipeline architecture you implemented
2. Your hypothesis: what throughput improvement you expect and why
3. How stages are balanced (latency per stage)
4. FIFO sizing rationale
"""


def _make_pipeline_executor(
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


PIPELINE_CONFIG = AgentConfig(
    name="pipeline",
    system_prompt=PIPELINE_SYSTEM_PROMPT,
    tools=PIPELINE_TOOLS,
    model=SPECIALIST_MODEL,
    max_iterations=15,
)


def run_pipeline(
    source_dir: str,
    profiler_report: dict[str, Any],
    search_tree: SearchTree,
    node_id: int,
) -> dict[str, Any]:
    """Run the pipeline agent to design task-level parallelism.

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
        f"Design task-level parallelism for the AES-128 HLS design in '{source_dir}'.{node_info}\n\n"
        "Read the profiler report using get_profiler_report to understand the current architecture.\n"
        "Read the HLS source files, then apply pipeline/dataflow optimizations.\n"
        "Focus on DATAFLOW decomposition, FIFO sizing, and multi-stage pipeline design.\n\n"
        "Return a JSON object: {\"hypothesis\": \"<what you expect>\", "
        "\"modified_files\": {\"<path>\": \"<full content>\"}, "
        "\"strategy\": \"pipeline\"}"
    )

    executor = _make_pipeline_executor(source_dir, profiler_report, search_tree)

    response = run_agent(
        system_prompt=PIPELINE_CONFIG.system_prompt,
        tools=PIPELINE_CONFIG.tools,
        user_message=user_message,
        tool_executor=executor,
        model=PIPELINE_CONFIG.model,
        max_iterations=PIPELINE_CONFIG.max_iterations,
    )

    try:
        start = response.index("{")
        end = response.rindex("}") + 1
        result: dict[str, Any] = json.loads(response[start:end])
        result.setdefault("strategy", "pipeline")
        return result
    except (ValueError, json.JSONDecodeError):
        return {
            "hypothesis": response[:200] if response else "No hypothesis generated",
            "modified_files": {},
            "strategy": "pipeline",
        }
