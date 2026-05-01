"""Reusable agent infrastructure for HLS optimization agents."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from typing import Any, Callable

import anthropic

ORCHESTRATOR_MODEL = "claude-opus-4-6"
SPECIALIST_MODEL = "claude-sonnet-4-6"


@dataclass
class AgentConfig:
    """Configuration for an agent instance."""

    name: str
    system_prompt: str
    tools: list[dict[str, Any]]
    model: str = SPECIALIST_MODEL
    max_iterations: int = 20


# ---------------------------------------------------------------------------
# Common tool definitions
# ---------------------------------------------------------------------------

READ_FILE_TOOL: dict[str, Any] = {
    "name": "read_file",
    "description": "Read the contents of a file relative to the project root.",
    "input_schema": {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the file relative to project root",
            }
        },
        "required": ["path"],
    },
}

WRITE_FILE_TOOL: dict[str, Any] = {
    "name": "write_file",
    "description": "Write content to a file relative to the project root.",
    "input_schema": {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the file relative to project root",
            },
            "content": {
                "type": "string",
                "description": "Content to write to the file",
            },
        },
        "required": ["path", "content"],
    },
}

READ_DIRECTORY_TOOL: dict[str, Any] = {
    "name": "read_directory",
    "description": "List files in a directory relative to the project root.",
    "input_schema": {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the directory relative to project root",
            }
        },
        "required": ["path"],
    },
}

RUN_COMMAND_TOOL: dict[str, Any] = {
    "name": "run_command",
    "description": "Execute a shell command in the project root directory.",
    "input_schema": {
        "type": "object",
        "properties": {
            "cmd": {
                "type": "string",
                "description": "Shell command to execute",
            },
            "timeout": {
                "type": "integer",
                "description": "Timeout in seconds (default 120)",
            },
        },
        "required": ["cmd"],
    },
}

GET_SEARCH_TREE_NODE_TOOL: dict[str, Any] = {
    "name": "get_search_tree_node",
    "description": "Get a node from the search tree by ID.",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_id": {
                "type": "integer",
                "description": "ID of the node to retrieve",
            }
        },
        "required": ["node_id"],
    },
}

GET_SEARCH_TREE_SUMMARY_TOOL: dict[str, Any] = {
    "name": "get_search_tree_summary",
    "description": "Get summary statistics of the search tree.",
    "input_schema": {
        "type": "object",
        "properties": {},
    },
}

COMMON_TOOLS: list[dict[str, Any]] = [
    READ_FILE_TOOL,
    WRITE_FILE_TOOL,
    READ_DIRECTORY_TOOL,
    RUN_COMMAND_TOOL,
    GET_SEARCH_TREE_NODE_TOOL,
    GET_SEARCH_TREE_SUMMARY_TOOL,
]


# ---------------------------------------------------------------------------
# Tool executor factory
# ---------------------------------------------------------------------------

def make_tool_executor(
    project_root: str,
    search_tree: Any | None = None,
) -> Callable[[str, dict[str, Any]], Any]:
    """Create a tool executor closure bound to a project root and search tree."""

    def executor(tool_name: str, tool_input: dict[str, Any]) -> Any:
        if tool_name == "read_file":
            path = os.path.join(project_root, tool_input["path"])
            with open(path) as f:
                return f.read()

        if tool_name == "write_file":
            path = os.path.join(project_root, tool_input["path"])
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(tool_input["content"])
            return f"Wrote {len(tool_input['content'])} bytes to {tool_input['path']}"

        if tool_name == "read_directory":
            path = os.path.join(project_root, tool_input["path"])
            return sorted(os.listdir(path))

        if tool_name == "run_command":
            timeout = tool_input.get("timeout", 120)
            result = subprocess.run(
                tool_input["cmd"],
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=project_root,
            )
            return {
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }

        if tool_name == "get_search_tree_node":
            if search_tree is None:
                return {"error": "No search tree available"}
            node = search_tree.get_node(tool_input["node_id"])
            if node is None:
                return {"error": f"Node {tool_input['node_id']} not found"}
            return node.to_dict()

        if tool_name == "get_search_tree_summary":
            if search_tree is None:
                return {"error": "No search tree available"}
            return search_tree.summary()

        raise ValueError(f"Unknown tool: {tool_name}")

    return executor


# ---------------------------------------------------------------------------
# Agent runner
# ---------------------------------------------------------------------------

def run_agent(
    system_prompt: str,
    tools: list[dict[str, Any]],
    user_message: str,
    tool_executor: Callable[[str, dict[str, Any]], Any],
    model: str = SPECIALIST_MODEL,
    max_iterations: int = 20,
) -> str:
    """Run a generic tool-use agent loop.

    Sends the user_message to the model with the given system prompt and tools.
    Processes tool calls via tool_executor until the model produces a final text
    response or max_iterations is reached.
    """
    client = anthropic.Anthropic()
    messages: list[dict[str, Any]] = [{"role": "user", "content": user_message}]

    for _ in range(max_iterations):
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            system=system_prompt,
            tools=tools,  # type: ignore[arg-type]
            messages=messages,  # type: ignore[arg-type]
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            return "\n".join(
                b.text for b in response.content if hasattr(b, "text")
            )

        tool_results: list[dict[str, Any]] = []
        for block in response.content:
            if block.type == "tool_use":
                try:
                    result = tool_executor(block.name, block.input)
                    content = (
                        json.dumps(result) if not isinstance(result, str) else result
                    )
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": content,
                        }
                    )
                except Exception as e:
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": f"Error: {e}",
                            "is_error": True,
                        }
                    )
        messages.append({"role": "user", "content": tool_results})

    return "Error: max iterations reached."
