"""Tests for the validator agent."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from src.agents.validator import CSYNTH_REPORT_RELPATH, ValidatorAgent

SAMPLE_CSYNTH_XML = """\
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
      <Best-caseLatency>10</Best-caseLatency>
      <Worst-caseLatency>45</Worst-caseLatency>
      <Interval-min>1</Interval-min>
      <Interval-max>5</Interval-max>
    </SummaryOfOverallLatency>
  </PerformanceEstimates>
  <AreaEstimates>
    <Resources>
      <BRAM_18K>2</BRAM_18K>
      <DSP>0</DSP>
      <FF>1500</FF>
      <LUT>2400</LUT>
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


class TestValidatorAgent:
    """Tests for ValidatorAgent.validate()."""

    def test_pass(self, tmp_path: Any) -> None:
        """Both CSIM and CSYNTH pass."""
        report_dir = tmp_path / "aes_hls_prj" / "solution1" / "syn" / "report"
        report_dir.mkdir(parents=True)
        (report_dir / "aes_encrypt_128_csynth.xml").write_text(SAMPLE_CSYNTH_XML)

        csim_proc = MagicMock(returncode=0, stdout="All tests passed", stderr="")
        csynth_proc = MagicMock(returncode=0, stdout="Synthesis done", stderr="")

        with patch("src.agents.validator.subprocess.run") as mock_run:
            mock_run.side_effect = [csim_proc, csynth_proc]
            validator = ValidatorAgent()
            result = validator.validate(str(tmp_path))

        assert result["csim_pass"] is True
        assert result["csynth_pass"] is True
        assert result["errors"] == []
        assert result["metrics"]["latency_cycles"] == 45

    def test_csim_fail(self, tmp_path: Any) -> None:
        """CSIM fails (test output mismatch)."""
        report_dir = tmp_path / "aes_hls_prj" / "solution1" / "syn" / "report"
        report_dir.mkdir(parents=True)
        (report_dir / "aes_encrypt_128_csynth.xml").write_text(SAMPLE_CSYNTH_XML)

        csim_proc = MagicMock(
            returncode=1,
            stdout="",
            stderr="FAIL: output mismatch on vector 3",
        )
        csynth_proc = MagicMock(returncode=0, stdout="", stderr="")

        with patch("src.agents.validator.subprocess.run") as mock_run:
            mock_run.side_effect = [csim_proc, csynth_proc]
            validator = ValidatorAgent()
            result = validator.validate(str(tmp_path))

        assert result["csim_pass"] is False
        assert result["csynth_pass"] is True
        assert any("CSIM failed" in e for e in result["errors"])

    def test_csynth_fail(self, tmp_path: Any) -> None:
        """CSYNTH synthesis fails."""
        csim_proc = MagicMock(returncode=0, stdout="All tests passed", stderr="")
        csynth_proc = MagicMock(
            returncode=1,
            stdout="",
            stderr="ERROR: synthesis failed for top function",
        )

        with patch("src.agents.validator.subprocess.run") as mock_run:
            mock_run.side_effect = [csim_proc, csynth_proc]
            validator = ValidatorAgent()
            result = validator.validate(str(tmp_path))

        assert result["csim_pass"] is True
        assert result["csynth_pass"] is False
        assert result["metrics"] == {}
        assert any("CSYNTH failed" in e for e in result["errors"])

    def test_compile_error(self, tmp_path: Any) -> None:
        """Compilation error during CSIM (g++ failure)."""
        csim_proc = MagicMock(
            returncode=2,
            stdout="",
            stderr="hls/aes128.cpp:42: error: expected ';' before '}' token",
        )
        csynth_proc = MagicMock(
            returncode=1,
            stdout="",
            stderr="synthesis error",
        )

        with patch("src.agents.validator.subprocess.run") as mock_run:
            mock_run.side_effect = [csim_proc, csynth_proc]
            validator = ValidatorAgent()
            result = validator.validate(str(tmp_path))

        assert result["csim_pass"] is False
        assert result["csynth_pass"] is False
        assert len(result["errors"]) == 2
        assert "error:" in result["errors"][0]

    def test_metrics_extraction(self, tmp_path: Any) -> None:
        """Verify full metrics extraction from CSYNTH report."""
        report_dir = tmp_path / "aes_hls_prj" / "solution1" / "syn" / "report"
        report_dir.mkdir(parents=True)
        (report_dir / "aes_encrypt_128_csynth.xml").write_text(SAMPLE_CSYNTH_XML)

        csim_proc = MagicMock(returncode=0, stdout="", stderr="")
        csynth_proc = MagicMock(returncode=0, stdout="", stderr="")

        with patch("src.agents.validator.subprocess.run") as mock_run:
            mock_run.side_effect = [csim_proc, csynth_proc]
            validator = ValidatorAgent()
            result = validator.validate(str(tmp_path))

        metrics = result["metrics"]
        assert metrics["latency_cycles"] == 45
        assert metrics["ii"] == 5
        assert metrics["luts"] == 2400
        assert metrics["ffs"] == 1500
        assert metrics["brams"] == 2
        assert metrics["dsps"] == 0
        assert metrics["frequency_mhz"] is not None
        assert metrics["throughput_gbps"] is not None
