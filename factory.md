# Factory Configuration — AES-HLS-Agent

## Goal
Optimize AES-128 encryption for FPGA via iterative LLM-driven HLS pragma insertion and code restructuring, using 4 strategy-specific agents exploring a search tree of optimization paths.

## Scope
- `src/` — Python orchestration code (agents, search tree, report parser)
- `hls/aes128.cpp`, `hls/aes128.h`, `hls/aes_sbox.h` — mutable AES HLS code
- `hls/directives.tcl`, `hls/run_hls.tcl` — mutable HLS config
- `run.py` — CLI entry point
- `tests/` — test suite

## Guards
- `hls/tb_aes128.cpp` — CSIM testbench (FIXED — never modify)
- `hls/tb_test_vectors.h` — NIST test vector data (FIXED — never modify)
- `scripts/parse_report.py` — report parser CLI (FIXED)
- `results/baseline.json` — fingerprinted baseline (FIXED)

## Eval

### Command

```bash
python eval/score.py
```

### Threshold

0.7

## Smoke Test
make tb-run

## Research Target
- Objective: Minimize AES-128 encryption latency (clock cycles) and maximize throughput (Gbps) on FPGA via systematic LLM-driven HLS optimization
- Metric: latency_cycles
- Target: 15
- Run Command: make clean && make csynth && python parse_report.py results/csynth_report.xml
- Result Path: results/output.json
- Result Parser: json
- Timeout: 600

## Mutable Surfaces
- `hls/aes128.cpp`
- `hls/aes128.h`
- `hls/aes_sbox.h`
- `hls/directives.tcl`
- `src/agents/*.py`
- `src/orchestrator.py`
- `src/report_parser.py`
- `hls/run_hls.tcl`

## Fixed Surfaces
- `hls/tb_aes128.cpp`
- `hls/tb_test_vectors.h`
- `results/baseline.json`
- `scripts/parse_report.py`

## Research Constraints
- Correctness is a hard gate: every optimization must pass CSIM against all NIST SP 800-38A test vectors before synthesis metrics are evaluated
- The CSIM testbench and test vector data must not be modified
- Resource utilization must stay within 80% of target device capacity
- Each optimization cycle should produce a focused change, not a kitchen-sink rewrite
- Synthesis target device and clock constraint must remain constant across cycles
- HLS source must remain in synthesizable C/C++

## Cost Budget
- Per-node: ~$0.35
- Total: ~$25.00 (50 nodes max)
