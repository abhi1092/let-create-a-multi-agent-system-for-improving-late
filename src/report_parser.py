"""Parse Vitis HLS CSYNTH XML reports into structured dicts."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any, Optional


def _safe_int(root: ET.Element, path: str) -> Optional[int]:
    el = root.find(path)
    if el is None or el.text is None or el.text.strip() == "?":
        return None
    return int(el.text.strip())


def _safe_float(root: ET.Element, path: str) -> Optional[float]:
    el = root.find(path)
    if el is None or el.text is None or el.text.strip() == "?":
        return None
    return float(el.text.strip())


def parse_csynth_report(xml_path: str) -> dict[str, Any]:
    """Parse a Vitis HLS CSYNTH XML report and return structured metrics.

    Returns a dict with keys: latency_cycles, ii, clock_period_ns,
    frequency_mhz, throughput_gbps, luts, ffs, brams, dsps, urams,
    latency_best, latency_worst, ii_min, ii_max, estimated_clock_ns,
    target_clock_ns, utilization.
    """
    root = ET.parse(xml_path).getroot()

    target_clk = _safe_float(root, "./UserAssignments/TargetClockPeriod")
    est_clk = _safe_float(
        root, "./PerformanceEstimates/SummaryOfTimingAnalysis/EstimatedClockPeriod"
    )

    latency_best = _safe_int(
        root, "./PerformanceEstimates/SummaryOfOverallLatency/Best-caseLatency"
    )
    latency_worst = _safe_int(
        root, "./PerformanceEstimates/SummaryOfOverallLatency/Worst-caseLatency"
    )
    ii_min = _safe_int(
        root, "./PerformanceEstimates/SummaryOfOverallLatency/Interval-min"
    )
    ii_max = _safe_int(
        root, "./PerformanceEstimates/SummaryOfOverallLatency/Interval-max"
    )

    resources = root.find("./AreaEstimates/Resources")
    available = root.find("./AreaEstimates/AvailableResources")

    luts = 0
    ffs = 0
    brams = 0
    dsps = 0
    urams = 0

    if resources is not None:
        lut_el = resources.find("LUT")
        luts = int(lut_el.text.strip()) if lut_el is not None and lut_el.text else 0

        ff_el = resources.find("FF")
        ffs = int(ff_el.text.strip()) if ff_el is not None and ff_el.text else 0

        bram_el = resources.find("BRAM_18K")
        brams = int(bram_el.text.strip()) if bram_el is not None and bram_el.text else 0

        dsp_el = resources.find("DSP")
        if dsp_el is None:
            dsp_el = resources.find("DSP48E")
        dsps = int(dsp_el.text.strip()) if dsp_el is not None and dsp_el.text else 0

        uram_el = resources.find("URAM")
        urams = int(uram_el.text.strip()) if uram_el is not None and uram_el.text else 0

    clock_period_ns = est_clk if est_clk is not None else target_clk
    frequency_mhz: Optional[float] = None
    if clock_period_ns is not None and clock_period_ns > 0:
        frequency_mhz = 1000.0 / clock_period_ns

    throughput_gbps: Optional[float] = None
    ii = ii_max
    if ii is not None and clock_period_ns is not None and clock_period_ns > 0 and ii > 0:
        throughput_gbps = 128.0 / (ii * clock_period_ns)

    utilization: dict[str, Optional[float]] = {}
    if available is not None:
        def _pct(used: int, res_name: str) -> Optional[float]:
            el = available.find(res_name)
            if el is None or el.text is None:
                return None
            total = int(el.text.strip())
            if total == 0:
                return None
            return round(used / total * 100, 2)

        utilization = {
            "lut_pct": _pct(luts, "LUT"),
            "ff_pct": _pct(ffs, "FF"),
            "bram_pct": _pct(brams, "BRAM_18K"),
            "dsp_pct": _pct(dsps, "DSP") if available.find("DSP") is not None else _pct(dsps, "DSP48E"),
            "uram_pct": _pct(urams, "URAM"),
        }

    return {
        "latency_cycles": latency_worst,
        "latency_best": latency_best,
        "latency_worst": latency_worst,
        "ii": ii,
        "ii_min": ii_min,
        "ii_max": ii_max,
        "clock_period_ns": clock_period_ns,
        "estimated_clock_ns": est_clk,
        "target_clock_ns": target_clk,
        "frequency_mhz": round(frequency_mhz, 2) if frequency_mhz is not None else None,
        "throughput_gbps": round(throughput_gbps, 4) if throughput_gbps is not None else None,
        "luts": luts,
        "ffs": ffs,
        "brams": brams,
        "dsps": dsps,
        "urams": urams,
        "utilization": utilization,
    }
