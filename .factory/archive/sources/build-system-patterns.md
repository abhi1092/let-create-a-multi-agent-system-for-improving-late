---
tags:
  - factory
  - research
  - aes-hls-agent
  - makefile
  - build-system
title: "Build System Patterns (Makefile + Tcl + Python)"
date: 2026-05-01
source: factory-archivist
---

# Build System Patterns (Makefile + Tcl + Python)

## Summary

Three-layer build system: Makefile wraps Tcl commands via environment variables, Python agents call Makefile targets via `subprocess`.

## Makefile Targets

| Target | Env Vars | Purpose |
|--------|----------|---------|
| `csim` | HLS_CSIM=1 | C simulation (correctness) |
| `csynth` | HLS_CSYNTH=1 | C synthesis (performance metrics) |
| `csim_csynth` | Both=1 | Full validation flow |
| `cosim` | HLS_COSIM=1 | RTL co-simulation |
| `parse` | — | Parse CSYNTH XML report |
| `run` | — | Run full agent system |
| `clean` | — | Remove generated files |

## Python-to-HLS Integration

Agents use `subprocess.run(["make", "csim"], capture_output=True, text=True, timeout=300)` for CSIM (5min timeout) and 600s timeout for CSYNTH. Return tuple of `(success: bool, stdout, stderr)`.

## Key Constants

- Part: `xcu200-fsgd2104-2-e` (Alveo U200)
- Clock: 3.33 ns (~300 MHz)
- Top function: `aes_encrypt_128`
- Report path: `aes_hls_prj/solution1/syn/report/aes_encrypt_128_csynth.xml`

## Links

- [[aes-hls-agent]]
- Research file: `.factory/strategy/research-impl.md` Section 8
