"""Shared pytest fixtures for AES-HLS-Agent tests."""

from __future__ import annotations

import os
import textwrap
from typing import Any
from unittest import mock

import pytest

from src.search_tree import SearchTree
from src.snapshot_manager import SnapshotManager


SAMPLE_CSYNTH_XML = textwrap.dedent("""\
<?xml version="1.0" encoding="UTF-8"?>
<profile>
  <PerformanceEstimates>
    <SummaryOfTimingAnalysis>
      <unit>ns</unit>
      <EstimatedClockPeriod>3.10</EstimatedClockPeriod>
      <TargetClockPeriod>3.33</TargetClockPeriod>
    </SummaryOfTimingAnalysis>
    <SummaryOfOverallLatency>
      <Best-caseLatency>45</Best-caseLatency>
      <Average-caseLatency>45</Average-caseLatency>
      <Worst-caseLatency>45</Worst-caseLatency>
      <Interval-min>5</Interval-min>
      <Interval-max>5</Interval-max>
    </SummaryOfOverallLatency>
  </PerformanceEstimates>
  <AreaEstimates>
    <Resources>
      <LUT>3204</LUT>
      <FF>1856</FF>
      <BRAM_18K>4</BRAM_18K>
      <DSP>0</DSP>
      <URAM>0</URAM>
    </Resources>
    <AvailableResources>
      <LUT>1182240</LUT>
      <FF>2364480</FF>
      <BRAM_18K>4320</BRAM_18K>
      <DSP>6840</DSP>
      <URAM>960</URAM>
    </AvailableResources>
  </AreaEstimates>
</profile>
""")


@pytest.fixture
def sample_csynth_xml() -> str:
    """Minimal valid CSYNTH XML string."""
    return SAMPLE_CSYNTH_XML


@pytest.fixture
def sample_csynth_xml_file(tmp_path: os.PathLike[str], sample_csynth_xml: str) -> str:
    """Write sample CSYNTH XML to a temp file and return its path."""
    xml_path = os.path.join(str(tmp_path), "csynth.xml")
    with open(xml_path, "w") as f:
        f.write(sample_csynth_xml)
    return xml_path


@pytest.fixture
def sample_search_tree() -> SearchTree:
    """Pre-populated SearchTree with 6 nodes for testing."""
    tree = SearchTree()

    tree.add_node(
        parent_id=None,
        code_snapshot="baseline_hash",
        strategy_agent="baseline",
        hypothesis="Initial AES-128 implementation",
        metrics={
            "latency_cycles": 130, "ii": 10, "throughput_gbps": 0.98,
            "frequency_mhz": 250, "luts": 1200, "ffs": 900,
            "brams": 2, "dsps": 0,
        },
    )

    tree.add_node(
        parent_id=0,
        code_snapshot="pragma_hash",
        strategy_agent="pragma",
        hypothesis="Pipeline round loop",
        metrics={
            "latency_cycles": 45, "ii": 5, "throughput_gbps": 2.84,
            "frequency_mhz": 250, "luts": 2400, "ffs": 1500,
            "brams": 2, "dsps": 0,
        },
    )

    tree.add_node(
        parent_id=0,
        code_snapshot="pipeline_hash",
        strategy_agent="pipeline",
        hypothesis="Dataflow decomposition",
        metrics={
            "latency_cycles": 52, "ii": 4, "throughput_gbps": 2.46,
            "frequency_mhz": 250, "luts": 2800, "ffs": 1800,
            "brams": 4, "dsps": 0,
        },
    )

    tree.add_node(
        parent_id=1,
        code_snapshot="memory_hash",
        strategy_agent="memory",
        hypothesis="Partition S-box completely",
        metrics={
            "latency_cycles": 28, "ii": 2, "throughput_gbps": 4.57,
            "frequency_mhz": 250, "luts": 5200, "ffs": 3200,
            "brams": 0, "dsps": 0,
        },
    )

    tree.add_node(
        parent_id=1,
        code_snapshot="restructure_hash",
        strategy_agent="restructuring",
        hypothesis="Inline all functions",
        metrics={
            "latency_cycles": 40, "ii": 5, "throughput_gbps": 3.20,
            "frequency_mhz": 250, "luts": 2600, "ffs": 1600,
            "brams": 2, "dsps": 0,
        },
    )

    tree.add_node(
        parent_id=3,
        code_snapshot="best_hash",
        strategy_agent="pragma",
        hypothesis="Partition + unroll",
        metrics={
            "latency_cycles": 13, "ii": 1, "throughput_gbps": 9.85,
            "frequency_mhz": 250, "luts": 8932, "ffs": 6120,
            "brams": 0, "dsps": 0,
        },
    )

    return tree


@pytest.fixture
def mock_anthropic_client() -> mock.MagicMock:
    """Mocked Anthropic client that returns a simple text response."""
    client = mock.MagicMock()
    response = mock.MagicMock()
    response.stop_reason = "end_turn"

    text_block = mock.MagicMock()
    text_block.type = "text"
    text_block.text = '{"status": "ok"}'
    response.content = [text_block]

    client.messages.create.return_value = response
    return client


@pytest.fixture
def tmp_project_dir(tmp_path: os.PathLike[str]) -> str:
    """Temporary directory populated with minimal HLS source files."""
    project_dir = str(tmp_path)

    hls_dir = os.path.join(project_dir, "hls")
    os.makedirs(hls_dir)

    with open(os.path.join(hls_dir, "aes128.h"), "w") as f:
        f.write(textwrap.dedent("""\
            #ifndef AES128_H
            #define AES128_H
            #include "ap_int.h"
            void aes_encrypt_128(ap_uint<128> pt, ap_uint<128> key, ap_uint<128> &ct);
            #endif
        """))

    with open(os.path.join(hls_dir, "aes128.cpp"), "w") as f:
        f.write(textwrap.dedent("""\
            #include "aes128.h"
            void aes_encrypt_128(ap_uint<128> pt, ap_uint<128> key, ap_uint<128> &ct) {
                ct = pt ^ key;
            }
        """))

    with open(os.path.join(hls_dir, "aes_sbox.h"), "w") as f:
        f.write(textwrap.dedent("""\
            #ifndef AES_SBOX_H
            #define AES_SBOX_H
            #include "ap_int.h"
            static const ap_uint<8> sbox[256] = {0};
            #endif
        """))

    os.makedirs(os.path.join(project_dir, "results"), exist_ok=True)
    os.makedirs(os.path.join(project_dir, "snapshots"), exist_ok=True)

    return project_dir
