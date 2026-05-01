"""Validator agent — CSIM + CSYNTH correctness gate."""

from __future__ import annotations

import os
import subprocess
from typing import Any

from src.report_parser import parse_csynth_report

CSYNTH_REPORT_RELPATH = "aes_hls_prj/solution1/syn/report/aes_encrypt_128_csynth.xml"


class ValidatorAgent:
    """Runs CSIM and CSYNTH to validate HLS code correctness.

    Hard gate: both CSIM and CSYNTH must pass for a node to be accepted.
    """

    def validate(self, source_dir: str) -> dict[str, Any]:
        """Validate HLS source via CSIM and CSYNTH.

        Args:
            source_dir: Project root containing the Makefile.

        Returns:
            Dict with csim_pass, csynth_pass, metrics, errors.
        """
        errors: list[str] = []
        csim_pass = self._run_csim(source_dir, errors)
        csynth_pass, metrics = self._run_csynth(source_dir, errors)

        return {
            "csim_pass": csim_pass,
            "csynth_pass": csynth_pass,
            "metrics": metrics,
            "errors": errors,
        }

    def _run_csim(self, source_dir: str, errors: list[str]) -> bool:
        """Run CSIM via make tb-run."""
        try:
            result = subprocess.run(
                ["make", "tb-run"],
                capture_output=True,
                text=True,
                timeout=120,
                cwd=source_dir,
            )
            if result.returncode != 0:
                stderr = result.stderr.strip() or result.stdout.strip()
                errors.append(f"CSIM failed: {stderr}")
                return False
            return True
        except subprocess.TimeoutExpired:
            errors.append("CSIM timed out after 120s")
            return False
        except FileNotFoundError as e:
            errors.append(f"CSIM command not found: {e}")
            return False

    def _run_csynth(
        self, source_dir: str, errors: list[str]
    ) -> tuple[bool, dict[str, Any]]:
        """Run CSYNTH via make csynth and parse report if successful."""
        try:
            result = subprocess.run(
                ["make", "csynth"],
                capture_output=True,
                text=True,
                timeout=600,
                cwd=source_dir,
            )
            if result.returncode != 0:
                stderr = result.stderr.strip() or result.stdout.strip()
                errors.append(f"CSYNTH failed: {stderr}")
                return False, {}
        except subprocess.TimeoutExpired:
            errors.append("CSYNTH timed out after 600s")
            return False, {}
        except FileNotFoundError as e:
            errors.append(f"CSYNTH command not found: {e}")
            return False, {}

        report_path = os.path.join(source_dir, CSYNTH_REPORT_RELPATH)
        if not os.path.exists(report_path):
            errors.append(f"CSYNTH report not found at {report_path}")
            return False, {}

        try:
            metrics = parse_csynth_report(report_path)
            return True, metrics
        except Exception as e:
            errors.append(f"Failed to parse CSYNTH report: {e}")
            return False, {}
