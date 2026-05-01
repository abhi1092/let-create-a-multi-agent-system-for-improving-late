#!/usr/bin/env python3
"""Standalone CLI wrapper for the CSYNTH report parser.

Usage:
    python scripts/parse_report.py <xml_path>

Writes results/output.json and prints JSON to stdout.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.report_parser import parse_csynth_report


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python scripts/parse_report.py <csynth_xml_path>", file=sys.stderr)
        return 1

    xml_path = sys.argv[1]
    if not os.path.isfile(xml_path):
        print(f"Error: file not found: {xml_path}", file=sys.stderr)
        return 1

    result = parse_csynth_report(xml_path)

    results_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results"
    )
    os.makedirs(results_dir, exist_ok=True)
    output_path = os.path.join(results_dir, "output.json")

    with open(output_path, "w") as f:
        json.dump(result, f, indent=2)

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
