#!/usr/bin/env python3
"""Eval script for AES-HLS-Agent project. Outputs JSON with dimension scores."""

import json
import subprocess
import sys
import os
import re

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_cmd(cmd: str, timeout: int = 120) -> tuple[int, str]:
    try:
        result = subprocess.run(
            cmd, shell=True, capture_output=True, text=True,
            timeout=timeout, cwd=PROJECT_ROOT,
        )
        return result.returncode, result.stdout + result.stderr
    except subprocess.TimeoutExpired:
        return 1, "TIMEOUT"
    except Exception as e:
        return 1, str(e)


def check_python_tests() -> float:
    tests_dir = os.path.join(PROJECT_ROOT, "tests")
    if not os.path.isdir(tests_dir):
        return 0.0
    rc, output = run_cmd("python -m pytest tests/ -v --tb=short 2>&1")
    if rc == 0:
        return 1.0
    match = re.search(r"(\d+) passed", output)
    fail_match = re.search(r"(\d+) failed", output)
    if match:
        passed = int(match.group(1))
        failed = int(fail_match.group(1)) if fail_match else 0
        total = passed + failed
        return passed / total if total > 0 else 0.0
    return 0.0


def check_typecheck() -> float:
    rc, output = run_cmd("python -m mypy src/ --ignore-missing-imports 2>&1")
    if rc == 0 or "Success" in output:
        return 1.0
    error_match = re.search(r"Found (\d+) error", output)
    if error_match:
        errors = int(error_match.group(1))
        return max(0.0, 1.0 - errors * 0.1)
    return 0.0


def check_lint() -> float:
    rc, output = run_cmd("python -m ruff check src/ 2>&1")
    if rc == 0:
        return 1.0
    lines = [l for l in output.strip().split("\n") if l.strip()]
    issues = len(lines)
    return max(0.0, 1.0 - issues * 0.05)


def check_hls_compile() -> float:
    if not os.path.exists(os.path.join(PROJECT_ROOT, "hls", "aes128.cpp")):
        return 0.0
    rc, output = run_cmd("g++ -std=c++14 -fsyntax-only -I./hls hls/aes128.cpp 2>&1")
    if rc == 0:
        return 1.0
    error_lines = [l for l in output.split("\n") if "error:" in l]
    return max(0.0, 1.0 - len(error_lines) * 0.2)


def check_search_tree() -> float:
    rc, output = run_cmd(
        'python -c "'
        "from src.search_tree import SearchTree; "
        "t = SearchTree(); "
        "n = t.add_node(None, 'baseline', 'initial', "
        "{'latency_cycles': 130, 'ii': 130, 'throughput_gbps': 0.98}); "
        "assert t.get_node(n).composite_score > 0; "
        "print('OK')"
        '"'
    )
    return 1.0 if rc == 0 and "OK" in output else 0.0


def check_report_parser() -> float:
    rc, output = run_cmd(
        'python -c "from src.report_parser import parse_csynth_report; print(\'OK\')"'
    )
    return 1.0 if rc == 0 and "OK" in output else 0.0


def main():
    weights = {
        "python_tests": 0.25,
        "python_typecheck": 0.15,
        "python_lint": 0.10,
        "hls_compile": 0.20,
        "search_tree_integrity": 0.15,
        "report_parser": 0.15,
    }

    scores = {
        "python_tests": check_python_tests(),
        "python_typecheck": check_typecheck(),
        "python_lint": check_lint(),
        "hls_compile": check_hls_compile(),
        "search_tree_integrity": check_search_tree(),
        "report_parser": check_report_parser(),
    }

    composite = sum(scores[k] * weights[k] for k in weights)

    result = {
        "composite_score": round(composite, 4),
        "dimensions": {
            k: {"score": round(v, 4), "weight": weights[k]}
            for k, v in scores.items()
        },
    }

    print(json.dumps(result, indent=2))
    return 0 if composite > 0.5 else 1


if __name__ == "__main__":
    sys.exit(main())
