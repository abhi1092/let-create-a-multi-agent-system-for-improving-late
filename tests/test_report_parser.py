"""Tests for the CSYNTH XML report parser."""

import os
import tempfile

import pytest

from src.report_parser import parse_csynth_report


SAMPLE_XML = """\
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
      <Worst-caseLatency>20</Worst-caseLatency>
      <Interval-min>11</Interval-min>
      <Interval-max>21</Interval-max>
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

QUESTION_MARK_XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<profile>
  <UserAssignments>
    <TargetClockPeriod>3.33</TargetClockPeriod>
  </UserAssignments>
  <PerformanceEstimates>
    <SummaryOfTimingAnalysis>
      <EstimatedClockPeriod>2.50</EstimatedClockPeriod>
    </SummaryOfTimingAnalysis>
    <SummaryOfOverallLatency>
      <Best-caseLatency>?</Best-caseLatency>
      <Average-caseLatency>?</Average-caseLatency>
      <Worst-caseLatency>?</Worst-caseLatency>
      <Interval-min>?</Interval-min>
      <Interval-max>?</Interval-max>
    </SummaryOfOverallLatency>
  </PerformanceEstimates>
  <AreaEstimates>
    <Resources>
      <BRAM_18K>2</BRAM_18K>
      <DSP>0</DSP>
      <FF>500</FF>
      <LUT>300</LUT>
    </Resources>
  </AreaEstimates>
</profile>
"""

DSP48E_XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<profile>
  <UserAssignments>
    <TargetClockPeriod>5.0</TargetClockPeriod>
  </UserAssignments>
  <PerformanceEstimates>
    <SummaryOfTimingAnalysis>
      <EstimatedClockPeriod>4.2</EstimatedClockPeriod>
    </SummaryOfTimingAnalysis>
    <SummaryOfOverallLatency>
      <Best-caseLatency>50</Best-caseLatency>
      <Average-caseLatency>50</Average-caseLatency>
      <Worst-caseLatency>50</Worst-caseLatency>
      <Interval-min>1</Interval-min>
      <Interval-max>1</Interval-max>
    </SummaryOfOverallLatency>
  </PerformanceEstimates>
  <AreaEstimates>
    <Resources>
      <BRAM_18K>0</BRAM_18K>
      <DSP48E>8</DSP48E>
      <FF>2000</FF>
      <LUT>1500</LUT>
    </Resources>
  </AreaEstimates>
</profile>
"""

MINIMAL_XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<profile>
  <UserAssignments>
    <TargetClockPeriod>10.0</TargetClockPeriod>
  </UserAssignments>
  <PerformanceEstimates>
    <SummaryOfTimingAnalysis>
      <EstimatedClockPeriod>8.0</EstimatedClockPeriod>
    </SummaryOfTimingAnalysis>
    <SummaryOfOverallLatency>
      <Best-caseLatency>100</Best-caseLatency>
      <Average-caseLatency>100</Average-caseLatency>
      <Worst-caseLatency>100</Worst-caseLatency>
      <Interval-min>100</Interval-min>
      <Interval-max>100</Interval-max>
    </SummaryOfOverallLatency>
  </PerformanceEstimates>
  <AreaEstimates>
    <Resources>
      <BRAM_18K>0</BRAM_18K>
      <DSP>0</DSP>
      <FF>0</FF>
      <LUT>0</LUT>
      <URAM>0</URAM>
    </Resources>
    <AvailableResources>
      <BRAM_18K>100</BRAM_18K>
      <DSP>100</DSP>
      <FF>100000</FF>
      <LUT>100000</LUT>
      <URAM>100</URAM>
    </AvailableResources>
  </AreaEstimates>
</profile>
"""

HIGH_PERF_XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<profile>
  <UserAssignments>
    <TargetClockPeriod>3.33</TargetClockPeriod>
  </UserAssignments>
  <PerformanceEstimates>
    <SummaryOfTimingAnalysis>
      <EstimatedClockPeriod>3.00</EstimatedClockPeriod>
    </SummaryOfTimingAnalysis>
    <SummaryOfOverallLatency>
      <Best-caseLatency>11</Best-caseLatency>
      <Average-caseLatency>11</Average-caseLatency>
      <Worst-caseLatency>11</Worst-caseLatency>
      <Interval-min>1</Interval-min>
      <Interval-max>1</Interval-max>
    </SummaryOfOverallLatency>
  </PerformanceEstimates>
  <AreaEstimates>
    <Resources>
      <BRAM_18K>0</BRAM_18K>
      <DSP>0</DSP>
      <FF>6120</FF>
      <LUT>8932</LUT>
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


def _write_xml(content: str) -> str:
    fd, path = tempfile.mkstemp(suffix=".xml")
    os.write(fd, content.encode())
    os.close(fd)
    return path


class TestParseCSynthReport:
    def test_normal_parsing(self) -> None:
        path = _write_xml(SAMPLE_XML)
        try:
            r = parse_csynth_report(path)
            assert r["latency_cycles"] == 20
            assert r["latency_best"] == 10
            assert r["latency_worst"] == 20
            assert r["ii"] == 21
            assert r["ii_min"] == 11
            assert r["ii_max"] == 21
            assert r["clock_period_ns"] == 3.621
            assert r["estimated_clock_ns"] == 3.621
            assert r["target_clock_ns"] == 3.33
            assert r["luts"] == 567
            assert r["ffs"] == 1234
            assert r["brams"] == 4
            assert r["dsps"] == 0
            assert r["urams"] == 0
        finally:
            os.unlink(path)

    def test_frequency_calculation(self) -> None:
        path = _write_xml(SAMPLE_XML)
        try:
            r = parse_csynth_report(path)
            expected_freq = round(1000.0 / 3.621, 2)
            assert r["frequency_mhz"] == expected_freq
        finally:
            os.unlink(path)

    def test_throughput_calculation(self) -> None:
        path = _write_xml(SAMPLE_XML)
        try:
            r = parse_csynth_report(path)
            expected = round(128.0 / (21 * 3.621), 4)
            assert r["throughput_gbps"] == expected
        finally:
            os.unlink(path)

    def test_question_mark_handling(self) -> None:
        path = _write_xml(QUESTION_MARK_XML)
        try:
            r = parse_csynth_report(path)
            assert r["latency_cycles"] is None
            assert r["latency_best"] is None
            assert r["ii"] is None
            assert r["ii_min"] is None
            assert r["throughput_gbps"] is None
            assert r["ffs"] == 500
            assert r["luts"] == 300
        finally:
            os.unlink(path)

    def test_dsp48e_normalization(self) -> None:
        path = _write_xml(DSP48E_XML)
        try:
            r = parse_csynth_report(path)
            assert r["dsps"] == 8
        finally:
            os.unlink(path)

    def test_missing_uram(self) -> None:
        path = _write_xml(DSP48E_XML)
        try:
            r = parse_csynth_report(path)
            assert r["urams"] == 0
        finally:
            os.unlink(path)

    def test_utilization_percentages(self) -> None:
        path = _write_xml(SAMPLE_XML)
        try:
            r = parse_csynth_report(path)
            util = r["utilization"]
            assert util["lut_pct"] == round(567 / 1728000 * 100, 2)
            assert util["ff_pct"] == round(1234 / 3456000 * 100, 2)
            assert util["bram_pct"] == round(4 / 5376 * 100, 2)
        finally:
            os.unlink(path)

    def test_high_throughput(self) -> None:
        path = _write_xml(HIGH_PERF_XML)
        try:
            r = parse_csynth_report(path)
            assert r["ii"] == 1
            assert r["latency_cycles"] == 11
            expected_tp = round(128.0 / (1 * 3.0), 4)
            assert r["throughput_gbps"] == expected_tp
        finally:
            os.unlink(path)

    def test_zero_resources(self) -> None:
        path = _write_xml(MINIMAL_XML)
        try:
            r = parse_csynth_report(path)
            assert r["luts"] == 0
            assert r["ffs"] == 0
            assert r["brams"] == 0
            assert r["dsps"] == 0
            util = r["utilization"]
            assert util["lut_pct"] == 0.0
        finally:
            os.unlink(path)
