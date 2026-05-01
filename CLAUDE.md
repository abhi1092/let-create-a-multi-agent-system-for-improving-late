# AES-HLS-Agent

Multi-agent system for optimizing AES-128 encryption for FPGA via High-Level Synthesis (HLS).

## Architecture

The system uses a search tree to explore HLS optimizations. An **Orchestrator** selects nodes via UCB1, dispatches strategy agents, validates results, and updates the tree.

### Strategy Agents (explore optimization space)
- **Pragma Agent** — inserts/tunes HLS pragmas (PIPELINE, UNROLL, ARRAY_PARTITION, etc.)
- **Restructuring Agent** — code-level transforms (loop splitting, branch elimination, strength reduction)
- **Memory Agent** — memory architecture (array partitioning, BRAM/URAM/register selection, data layout)
- **Pipeline Agent** — task-level parallelism (DATAFLOW, FIFO sizing, multi-stage pipelines)

### Supporting Agents
- **Profiler** — runs CSYNTH, identifies bottlenecks, produces structured performance reports
- **Validator** — hard correctness gate (CSIM + CSYNTH must both pass)
- **Evaluator** — compares metrics against parent node, computes composite score, detects regressions
- **Analyzer** — recommends which strategy agents to dispatch based on bottleneck analysis

### Flow
```
Orchestrator → SELECT (UCB1) → Profiler → Analyzer → Strategy Agent(s)
  → Validator (CSIM/CSYNTH gate) → Evaluator → Tree Update → loop
```

## Build Commands

```bash
make install      # pip install -e .[dev]
make test         # pytest tests/
make lint         # ruff check src/
make typecheck    # mypy src/
make eval         # python eval/score.py
make clean        # remove build artifacts
```

### HLS Targets (require Vitis HLS)
```bash
make tb-compile   # g++ standalone testbench compilation
make tb-run       # compile + run testbench
make csim         # Vitis HLS C simulation
make csynth       # Vitis HLS C synthesis
make csim_csynth  # combined CSIM + CSYNTH
make cosim        # co-simulation
make parse        # parse CSYNTH XML report
make hls-clean    # remove HLS project artifacts
```

### CLI Entry Point
```bash
python run.py                          # full search tree exploration
python run.py --max-nodes 20           # limit to 20 nodes
python run.py --baseline-only          # compile + run testbench only
python run.py --resume                 # resume from results/search_tree.json
python run.py --visualize              # print ASCII tree and exit
python run.py --strategy pragma        # single strategy mode
python run.py --from-node 7            # branch from specific node
python run.py --target-device xc7a35t  # override FPGA target
python run.py --target-latency 10      # target latency in cycles
python run.py --target-throughput 12.0 # target throughput in Gbps
```

## Testing

```bash
make test                              # all tests
python -m pytest tests/test_cli.py -v  # CLI tests
python -m pytest tests/test_integration.py -v  # integration tests
python eval/score.py                   # eval harness (6 dimensions)
```

All tests run without Vitis HLS or an API key — external dependencies are mocked.

## Key Conventions

- Python 3.11+
- Direct Anthropic SDK (`anthropic` package) — no heavyweight agent frameworks
- HLS code in `hls/` directory — C/C++ compatible with Vitis HLS
- `ap_uint<128>` for all 128-bit data (not byte arrays)
- Column-major byte layout in 128-bit words
- Search tree stored as JSON (`results/search_tree.json`)
- Code snapshots per node in `snapshots/node_XXX/`
- Orchestrator uses `claude-opus-4-6`; all other agents use `claude-sonnet-4-6`

## Project Structure

```
run.py                # CLI entry point (argparse)
src/                  # Python source
  orchestrator.py     # Orchestrator — main exploration loop
  search_tree.py      # Search tree data structure (UCB1, Pareto, scoring)
  report_parser.py    # CSYNTH XML report parser
  snapshot_manager.py # Code snapshot manager
  agents/             # Agent implementations
    base.py           # run_agent loop, tool definitions, model constants
    profiler.py       # Profiler agent (bottleneck analysis)
    pragma_agent.py   # Pragma strategy agent
    restructuring_agent.py  # Restructuring strategy agent
    memory_agent.py   # Memory strategy agent
    pipeline_agent.py # Pipeline strategy agent
    validator.py      # Validator agent (CSIM/CSYNTH gate)
    evaluator.py      # Evaluator agent (metric comparison)
    analyzer.py       # Strategy selector (bottleneck → agent mapping)
hls/                  # HLS C++ source (AES-128 kernel)
  aes128.cpp          # AES-128 encryption kernel
  aes128.h            # Types, constants, declarations
  aes_sbox.h          # S-box lookup tables
  tb_aes128.cpp       # CSIM testbench (NIST vectors)
  tb_test_vectors.h   # NIST SP 800-38A test vectors
  run_hls.tcl         # Vitis HLS automation script
  directives.tcl      # External directives file
scripts/              # Standalone CLI tools
  parse_report.py     # CSYNTH report parser CLI
tests/                # pytest test suite
  conftest.py         # Shared fixtures (sample XML, trees, mocks)
  test_cli.py         # CLI argument parsing and mode tests
  test_integration.py # End-to-end pipeline tests (mocked)
  test_*.py           # Per-module unit tests
eval/                 # Eval harness
  score.py            # 6-dimension scoring (weights sum to 1.0)
results/              # Output JSON files
snapshots/            # Per-node code snapshots
```

## Eval Dimensions

| Dimension | Weight | What it checks |
|-----------|--------|----------------|
| python_tests | 0.25 | pytest tests/ pass rate |
| python_typecheck | 0.15 | mypy src/ clean |
| python_lint | 0.10 | ruff check src/ clean |
| hls_compile | 0.20 | g++ -fsyntax-only on HLS code |
| search_tree_integrity | 0.15 | SearchTree CRUD + scoring |
| report_parser | 0.15 | CSYNTH XML parser importable |

## Scoring Weights (Search Tree)

| Metric | Weight | Direction |
|--------|--------|-----------|
| latency_cycles | -0.40 | lower is better |
| ii | -0.20 | lower is better |
| throughput_gbps | +0.25 | higher is better |
| luts | -0.05 | lower is better |
| ffs | -0.05 | lower is better |
| brams | -0.03 | lower is better |
| dsps | -0.02 | lower is better |
