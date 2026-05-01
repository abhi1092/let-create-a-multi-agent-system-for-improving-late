"""Tests for the four strategy agents: Pragma, Restructuring, Memory, Pipeline."""

from __future__ import annotations

import json
import os
from typing import Any
from unittest.mock import patch

import pytest

from src.agents.base import SPECIALIST_MODEL
from src.agents.memory_agent import (
    MEMORY_CONFIG,
    MEMORY_SYSTEM_PROMPT,
    MEMORY_TOOLS,
    WRITE_DIRECTIVES_TOOL,
    _make_memory_executor,
    run_memory,
)
from src.agents.pipeline_agent import (
    PIPELINE_CONFIG,
    PIPELINE_SYSTEM_PROMPT,
    PIPELINE_TOOLS,
    _make_pipeline_executor,
    run_pipeline,
)
from src.agents.pragma_agent import (
    PRAGMA_CONFIG,
    PRAGMA_SYSTEM_PROMPT,
    PRAGMA_TOOLS,
    _make_pragma_executor,
    run_pragma,
)
from src.agents.restructuring_agent import (
    RESTRUCTURING_CONFIG,
    RESTRUCTURING_SYSTEM_PROMPT,
    RESTRUCTURING_TOOLS,
    _make_restructuring_executor,
    run_restructuring,
)
from src.search_tree import SearchTree


# ── Pragma Agent ──────────────────────────────────────────────────────────

class TestPragmaAgentConfig:
    def test_tools_and_model(self) -> None:
        assert PRAGMA_CONFIG.name == "pragma"
        assert PRAGMA_CONFIG.model == SPECIALIST_MODEL
        tool_names = [t["name"] for t in PRAGMA_TOOLS]
        assert "read_file" in tool_names
        assert "write_file" in tool_names
        assert "get_profiler_report" in tool_names

    def test_system_prompt_domain_knowledge(self) -> None:
        assert "PIPELINE" in PRAGMA_SYSTEM_PROMPT
        assert "UNROLL" in PRAGMA_SYSTEM_PROMPT
        assert "ARRAY_PARTITION" in PRAGMA_SYSTEM_PROMPT
        assert "INLINE" in PRAGMA_SYSTEM_PROMPT
        assert "LOOP_MERGE" in PRAGMA_SYSTEM_PROMPT
        assert "LOOP_FLATTEN" in PRAGMA_SYSTEM_PROMPT
        assert "BIND_STORAGE" in PRAGMA_SYSTEM_PROMPT
        assert "BIND_OP" in PRAGMA_SYSTEM_PROMPT
        assert "ALLOCATION" in PRAGMA_SYSTEM_PROMPT
        assert "LATENCY" in PRAGMA_SYSTEM_PROMPT

    def test_domain_isolation_no_code_changes(self) -> None:
        assert "NEVER restructure" in PRAGMA_SYSTEM_PROMPT or "NEVER modify C++ code logic" in PRAGMA_SYSTEM_PROMPT

    def test_no_write_directives_tool(self) -> None:
        tool_names = [t["name"] for t in PRAGMA_TOOLS]
        assert "write_directives" not in tool_names


class TestPragmaAgentRun:
    def test_returns_structured_output(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "snap", "baseline", metrics={"latency_cycles": 130})

        output = json.dumps({
            "hypothesis": "Pipeline round loop to reduce latency",
            "modified_files": {"hls/aes128.cpp": "// modified"},
            "strategy": "pragma",
        })

        with patch("src.agents.pragma_agent.run_agent") as mock_run:
            mock_run.return_value = output
            result = run_pragma(".", {}, tree, 0)

        assert result["strategy"] == "pragma"
        assert "hypothesis" in result

    def test_handles_non_json_response(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "snap", "baseline", metrics={"latency_cycles": 130})

        with patch("src.agents.pragma_agent.run_agent") as mock_run:
            mock_run.return_value = "Could not complete optimization"
            result = run_pragma(".", {}, tree, 0)

        assert result["strategy"] == "pragma"
        assert result["modified_files"] == {}


# ── Restructuring Agent ───────────────────────────────────────────────────

class TestRestructuringAgentConfig:
    def test_tools_and_model(self) -> None:
        assert RESTRUCTURING_CONFIG.name == "restructuring"
        assert RESTRUCTURING_CONFIG.model == SPECIALIST_MODEL
        tool_names = [t["name"] for t in RESTRUCTURING_TOOLS]
        assert "read_file" in tool_names
        assert "write_file" in tool_names
        assert "get_profiler_report" in tool_names

    def test_system_prompt_domain_knowledge(self) -> None:
        assert "Loop Splitting" in RESTRUCTURING_SYSTEM_PROMPT
        assert "Loop Fusion" in RESTRUCTURING_SYSTEM_PROMPT
        assert "Branch Elimination" in RESTRUCTURING_SYSTEM_PROMPT
        assert "Strength Reduction" in RESTRUCTURING_SYSTEM_PROMPT
        assert "Function Inlining" in RESTRUCTURING_SYSTEM_PROMPT

    def test_domain_isolation_no_pragmas(self) -> None:
        assert "NEVER insert" in RESTRUCTURING_SYSTEM_PROMPT
        assert "pragma" in RESTRUCTURING_SYSTEM_PROMPT.lower()

    def test_no_write_directives_tool(self) -> None:
        tool_names = [t["name"] for t in RESTRUCTURING_TOOLS]
        assert "write_directives" not in tool_names


class TestRestructuringAgentRun:
    def test_returns_structured_output(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "snap", "baseline", metrics={"latency_cycles": 130})

        output = json.dumps({
            "hypothesis": "Unroll SubBytes lookups manually",
            "modified_files": {"hls/aes128.cpp": "// restructured"},
            "strategy": "restructuring",
        })

        with patch("src.agents.restructuring_agent.run_agent") as mock_run:
            mock_run.return_value = output
            result = run_restructuring(".", {}, tree, 0)

        assert result["strategy"] == "restructuring"
        assert "hypothesis" in result

    def test_handles_non_json_response(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "snap", "baseline", metrics={"latency_cycles": 130})

        with patch("src.agents.restructuring_agent.run_agent") as mock_run:
            mock_run.return_value = "Failed to restructure"
            result = run_restructuring(".", {}, tree, 0)

        assert result["strategy"] == "restructuring"
        assert result["modified_files"] == {}


# ── Memory Agent ──────────────────────────────────────────────────────────

class TestMemoryAgentConfig:
    def test_tools_and_model(self) -> None:
        assert MEMORY_CONFIG.name == "memory"
        assert MEMORY_CONFIG.model == SPECIALIST_MODEL
        tool_names = [t["name"] for t in MEMORY_TOOLS]
        assert "read_file" in tool_names
        assert "write_file" in tool_names
        assert "get_profiler_report" in tool_names
        assert "write_directives" in tool_names

    def test_system_prompt_domain_knowledge(self) -> None:
        assert "Array Partitioning" in MEMORY_SYSTEM_PROMPT
        assert "BRAM" in MEMORY_SYSTEM_PROMPT
        assert "URAM" in MEMORY_SYSTEM_PROMPT
        assert "LUTRAM" in MEMORY_SYSTEM_PROMPT
        assert "S-box" in MEMORY_SYSTEM_PROMPT
        assert "Dual-Port" in MEMORY_SYSTEM_PROMPT
        assert "BIND_STORAGE" in MEMORY_SYSTEM_PROMPT

    def test_has_write_directives_tool(self) -> None:
        tool_names = [t["name"] for t in MEMORY_TOOLS]
        assert "write_directives" in tool_names
        assert WRITE_DIRECTIVES_TOOL["name"] == "write_directives"


class TestMemoryAgentRun:
    def test_returns_structured_output(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "snap", "baseline", metrics={"latency_cycles": 130})

        output = json.dumps({
            "hypothesis": "Complete partition of S-box for parallel lookups",
            "modified_files": {"hls/aes128.cpp": "// memory optimized"},
            "strategy": "memory",
        })

        with patch("src.agents.memory_agent.run_agent") as mock_run:
            mock_run.return_value = output
            result = run_memory(".", {}, tree, 0)

        assert result["strategy"] == "memory"
        assert "hypothesis" in result

    def test_write_directives_executor(self, tmp_path: Any) -> None:
        executor = _make_memory_executor(str(tmp_path), {})
        os.makedirs(os.path.join(str(tmp_path), "hls"), exist_ok=True)
        result = executor("write_directives", {
            "content": "set_directive_bind_storage -type rom_2p -impl lutram \"SubBytes\" sbox\n"
        })
        assert "directives.tcl" in result
        directives_path = os.path.join(str(tmp_path), "hls", "directives.tcl")
        assert os.path.exists(directives_path)
        with open(directives_path) as f:
            assert "rom_2p" in f.read()


# ── Pipeline Agent ────────────────────────────────────────────────────────

class TestPipelineAgentConfig:
    def test_tools_and_model(self) -> None:
        assert PIPELINE_CONFIG.name == "pipeline"
        assert PIPELINE_CONFIG.model == SPECIALIST_MODEL
        tool_names = [t["name"] for t in PIPELINE_TOOLS]
        assert "read_file" in tool_names
        assert "write_file" in tool_names
        assert "get_profiler_report" in tool_names

    def test_system_prompt_domain_knowledge(self) -> None:
        assert "DATAFLOW" in PIPELINE_SYSTEM_PROMPT
        assert "FIFO" in PIPELINE_SYSTEM_PROMPT
        assert "hls::stream" in PIPELINE_SYSTEM_PROMPT
        assert "Ping-Pong" in PIPELINE_SYSTEM_PROMPT
        assert "multi-stage" in PIPELINE_SYSTEM_PROMPT.lower() or "Multi-Stage" in PIPELINE_SYSTEM_PROMPT

    def test_domain_isolation_no_write_directives(self) -> None:
        tool_names = [t["name"] for t in PIPELINE_TOOLS]
        assert "write_directives" not in tool_names


class TestPipelineAgentRun:
    def test_returns_structured_output(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "snap", "baseline", metrics={"latency_cycles": 130})

        output = json.dumps({
            "hypothesis": "DATAFLOW decomposition to overlap key expansion and encryption",
            "modified_files": {"hls/aes128.cpp": "// pipelined"},
            "strategy": "pipeline",
        })

        with patch("src.agents.pipeline_agent.run_agent") as mock_run:
            mock_run.return_value = output
            result = run_pipeline(".", {}, tree, 0)

        assert result["strategy"] == "pipeline"
        assert "hypothesis" in result

    def test_handles_non_json_response(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "snap", "baseline", metrics={"latency_cycles": 130})

        with patch("src.agents.pipeline_agent.run_agent") as mock_run:
            mock_run.return_value = "No pipeline architecture designed"
            result = run_pipeline(".", {}, tree, 0)

        assert result["strategy"] == "pipeline"
        assert result["modified_files"] == {}
