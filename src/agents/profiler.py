"""Profiler agent — runs CSYNTH and identifies performance bottlenecks."""

from __future__ import annotations

import json
from typing import Any, Callable

from src.agents.base import (
    READ_FILE_TOOL,
    RUN_COMMAND_TOOL,
    SPECIALIST_MODEL,
    AgentConfig,
    make_tool_executor,
    run_agent,
)
from src.report_parser import parse_csynth_report
from src.search_tree import SearchTree

PARSE_CSYNTH_REPORT_TOOL: dict[str, Any] = {
    "name": "parse_csynth_report",
    "description": (
        "Parse a Vitis HLS CSYNTH XML report and return structured metrics "
        "including latency, II, throughput, resource utilization, and timing."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "xml_path": {
                "type": "string",
                "description": "Path to the CSYNTH XML report file",
            }
        },
        "required": ["xml_path"],
    },
}

PROFILER_TOOLS: list[dict[str, Any]] = [
    READ_FILE_TOOL,
    RUN_COMMAND_TOOL,
    PARSE_CSYNTH_REPORT_TOOL,
]

PROFILER_SYSTEM_PROMPT = """\
You are the Profiler Agent for an AES-128 HLS optimization system. Your job is to \
analyze CSYNTH synthesis reports and identify performance bottlenecks in the design.

## Your Workflow

1. Run CSYNTH synthesis on the current HLS source code using `run_command` with `make csynth`, \
or read an existing report if synthesis has already been run.
2. Parse the CSYNTH XML report using `parse_csynth_report` to extract structured metrics.
3. Read the HLS source files using `read_file` to understand the code structure.
4. Analyze the metrics and source code to identify bottlenecks.

## Bottleneck Categories

Identify and classify bottlenecks into these categories:

### Loop Latency
- Loops with high iteration counts that are not pipelined (II > 1)
- The AES round loop (10 iterations) is the primary latency contributor
- SubBytes loop (16 S-box lookups) can dominate if not unrolled
- KeyExpansion loop (10 rounds) adds to total latency

### Memory Port Conflicts
- S-box array (256 entries) accessed 16 times per round in SubBytes — causes port conflicts \
if mapped to single-port BRAM
- roundKeys array (11 entries) needs simultaneous access if round loop is pipelined
- Any array with more reads/writes per cycle than available ports

### Initiation Interval (II) Degradation
- II > 1 indicates the pipeline cannot accept new data every cycle
- Common causes: loop-carried dependencies, memory port conflicts, resource contention
- Data dependencies in MixColumns (each column depends on previous computation)

### Non-Inlined Functions
- Functions without `#pragma HLS inline` create separate synthesis modules
- Adds function call overhead and prevents cross-function optimization
- Check SubBytes, ShiftRows, MixColumns, AddRoundKey, KeyExpansion

### Resource Distribution
- Analyze LUT/FF/BRAM/DSP usage across AES stages
- S-box storage dominates BRAM when not partitioned
- MixColumns uses DSPs for GF(2^8) multiplication if not optimized

## Output Format

Provide your analysis as a structured JSON report with:
- `overall_metrics`: latency, II, throughput, clock, resource totals
- `bottlenecks`: list of {location, type, severity (high/medium/low), description, impact}
- `stage_breakdown`: per-stage analysis for SubBytes, ShiftRows, MixColumns, AddRoundKey, KeyExpansion
- `recommendations`: {pragma, restructuring, memory, pipeline} — specific suggestions per domain

Be specific about line numbers, array names, loop labels, and pragma suggestions. \
Vague recommendations are useless — cite exact code locations and quantify expected impact.
"""


def _make_profiler_executor(
    project_root: str,
    search_tree: SearchTree | None = None,
) -> Callable[[str, dict[str, Any]], Any]:
    """Create a tool executor for the profiler agent with parse_csynth_report support."""
    base_executor = make_tool_executor(project_root, search_tree)

    def executor(tool_name: str, tool_input: dict[str, Any]) -> Any:
        if tool_name == "parse_csynth_report":
            import os

            xml_path = tool_input["xml_path"]
            if not os.path.isabs(xml_path):
                xml_path = os.path.join(project_root, xml_path)
            return parse_csynth_report(xml_path)
        return base_executor(tool_name, tool_input)

    return executor


PROFILER_CONFIG = AgentConfig(
    name="profiler",
    system_prompt=PROFILER_SYSTEM_PROMPT,
    tools=PROFILER_TOOLS,
    model=SPECIALIST_MODEL,
    max_iterations=15,
)


def run_profiler(
    source_dir: str,
    search_tree: SearchTree,
    node_id: int,
) -> dict[str, Any]:
    """Run the profiler agent on the HLS source at source_dir.

    Returns a structured dict with overall_metrics, bottlenecks,
    stage_breakdown, and recommendations.
    """
    node = search_tree.get_node(node_id)
    node_info = ""
    if node is not None:
        node_info = (
            f"\nCurrent node: {node_id} (strategy: {node.strategy_agent}, "
            f"hypothesis: {node.hypothesis})"
        )

    user_message = (
        f"Analyze the HLS design in '{source_dir}' for performance bottlenecks.{node_info}\n\n"
        "1. First try to run `make csynth` to generate a fresh synthesis report.\n"
        "   If that fails (Vitis HLS not installed), look for an existing report at "
        "aes_hls_prj/solution1/syn/report/aes_encrypt_128_csynth.xml\n"
        "2. Parse the report with parse_csynth_report.\n"
        "3. Read the HLS source files to understand the code structure.\n"
        "4. Produce a comprehensive bottleneck analysis.\n\n"
        "Return your analysis as a JSON object with keys: "
        "overall_metrics, bottlenecks, stage_breakdown, recommendations."
    )

    executor = _make_profiler_executor(source_dir, search_tree)

    response = run_agent(
        system_prompt=PROFILER_CONFIG.system_prompt,
        tools=PROFILER_CONFIG.tools,
        user_message=user_message,
        tool_executor=executor,
        model=PROFILER_CONFIG.model,
        max_iterations=PROFILER_CONFIG.max_iterations,
    )

    try:
        start = response.index("{")
        end = response.rindex("}") + 1
        parsed: dict[str, Any] = json.loads(response[start:end])
        return parsed
    except (ValueError, json.JSONDecodeError):
        return {
            "overall_metrics": {},
            "bottlenecks": [],
            "stage_breakdown": {},
            "recommendations": {},
            "raw_response": response,
        }
