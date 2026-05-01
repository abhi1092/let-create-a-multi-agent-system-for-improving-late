"""Tests for the profiler agent."""

from __future__ import annotations

import json
import os
import tempfile
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from src.agents.base import SPECIALIST_MODEL
from src.agents.profiler import (
    PARSE_CSYNTH_REPORT_TOOL,
    PROFILER_CONFIG,
    PROFILER_SYSTEM_PROMPT,
    PROFILER_TOOLS,
    _make_profiler_executor,
    run_profiler,
)
from src.search_tree import SearchTree

SAMPLE_CSYNTH_XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<profile>
  <UserAssignments>
    <Part>xcu200-fsgd2104-2-e</Part>
    <TargetClockPeriod>3.33</TargetClockPeriod>
  </UserAssignments>
  <PerformanceEstimates>
    <SummaryOfTimingAnalysis>
      <EstimatedClockPeriod>3.621</EstimatedClockPeriod>
    </SummaryOfTimingAnalysis>
    <SummaryOfOverallLatency>
      <Best-caseLatency>10</Best-caseLatency>
      <Average-caseLatency>15</Average-caseLatency>
      <Worst-caseLatency>130</Worst-caseLatency>
      <Interval-min>11</Interval-min>
      <Interval-max>131</Interval-max>
    </SummaryOfOverallLatency>
  </PerformanceEstimates>
  <AreaEstimates>
    <Resources>
      <BRAM_18K>4</BRAM_18K>
      <DSP>0</DSP>
      <FF>1234</FF>
      <LUT>567</LUT>
      <URAM>0</URAM>
    </Resources>
    <AvailableResources>
      <BRAM_18K>5376</BRAM_18K>
      <DSP>12288</DSP>
      <FF>3456000</FF>
      <LUT>1728000</LUT>
      <URAM>1280</URAM>
    </AvailableResources>
  </AreaEstimates>
</profile>
"""


class TestProfilerConfig:
    def test_config_name_and_model(self) -> None:
        assert PROFILER_CONFIG.name == "profiler"
        assert PROFILER_CONFIG.model == SPECIALIST_MODEL

    def test_tools_include_parse_csynth(self) -> None:
        tool_names = [t["name"] for t in PROFILER_TOOLS]
        assert "parse_csynth_report" in tool_names
        assert "read_file" in tool_names
        assert "run_command" in tool_names

    def test_system_prompt_mentions_bottleneck_categories(self) -> None:
        assert "Loop Latency" in PROFILER_SYSTEM_PROMPT
        assert "Memory Port Conflicts" in PROFILER_SYSTEM_PROMPT
        assert "Initiation Interval" in PROFILER_SYSTEM_PROMPT
        assert "Non-Inlined Functions" in PROFILER_SYSTEM_PROMPT
        assert "overall_metrics" in PROFILER_SYSTEM_PROMPT
        assert "bottlenecks" in PROFILER_SYSTEM_PROMPT
        assert "stage_breakdown" in PROFILER_SYSTEM_PROMPT
        assert "recommendations" in PROFILER_SYSTEM_PROMPT


class TestProfilerExecutor:
    def test_parse_csynth_report_tool(self, tmp_path: Any) -> None:
        xml_path = os.path.join(str(tmp_path), "report.xml")
        with open(xml_path, "w") as f:
            f.write(SAMPLE_CSYNTH_XML)

        executor = _make_profiler_executor(str(tmp_path))
        result = executor("parse_csynth_report", {"xml_path": "report.xml"})
        assert result["latency_cycles"] == 130
        assert result["luts"] == 567
        assert result["ffs"] == 1234
        assert result["brams"] == 4
        assert result["dsps"] == 0
        assert result["ii"] == 131

    def test_delegates_to_base_executor(self, tmp_path: Any) -> None:
        test_file = os.path.join(str(tmp_path), "test.txt")
        with open(test_file, "w") as f:
            f.write("hello")

        executor = _make_profiler_executor(str(tmp_path))
        result = executor("read_file", {"path": "test.txt"})
        assert result == "hello"

    def test_parse_csynth_absolute_path(self, tmp_path: Any) -> None:
        xml_path = os.path.join(str(tmp_path), "report.xml")
        with open(xml_path, "w") as f:
            f.write(SAMPLE_CSYNTH_XML)

        executor = _make_profiler_executor(str(tmp_path))
        result = executor("parse_csynth_report", {"xml_path": xml_path})
        assert result["latency_cycles"] == 130


class TestRunProfiler:
    def test_returns_structured_report(self) -> None:
        profiler_output = json.dumps(
            {
                "overall_metrics": {"latency_cycles": 130, "ii": 10},
                "bottlenecks": [
                    {
                        "location": "round_loop",
                        "type": "loop_latency",
                        "severity": "high",
                        "description": "Round loop not pipelined",
                        "impact": "130 cycle latency",
                    }
                ],
                "stage_breakdown": {"SubBytes": {"latency": 16}},
                "recommendations": {"pragma": "Pipeline round loop with II=1"},
            }
        )

        mock_text = MagicMock()
        mock_text.type = "text"
        mock_text.text = profiler_output

        mock_response = MagicMock()
        mock_response.stop_reason = "end_turn"
        mock_response.content = [mock_text]

        mock_client = MagicMock()
        mock_client.messages.create.return_value = mock_response

        tree = SearchTree()
        tree.add_node(
            None, "snap", "baseline", hypothesis="Initial",
            metrics={"latency_cycles": 130},
        )

        with patch("src.agents.profiler.run_agent") as mock_run:
            mock_run.return_value = profiler_output
            result = run_profiler(".", tree, 0)

        assert "overall_metrics" in result
        assert "bottlenecks" in result
        assert len(result["bottlenecks"]) == 1
        assert result["bottlenecks"][0]["type"] == "loop_latency"

    def test_handles_non_json_response(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "snap", "baseline", metrics={"latency_cycles": 130})

        with patch("src.agents.profiler.run_agent") as mock_run:
            mock_run.return_value = "I could not parse the report."
            result = run_profiler(".", tree, 0)

        assert result["overall_metrics"] == {}
        assert result["bottlenecks"] == []
        assert "raw_response" in result

    def test_handles_missing_node(self) -> None:
        tree = SearchTree()
        tree.add_node(None, "snap", "baseline", metrics={"latency_cycles": 130})

        with patch("src.agents.profiler.run_agent") as mock_run:
            mock_run.return_value = '{"overall_metrics": {}, "bottlenecks": []}'
            result = run_profiler(".", tree, 99)

        assert "overall_metrics" in result
