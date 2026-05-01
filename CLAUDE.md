# AES-HLS-Agent

Multi-agent system for optimizing AES-128 encryption for FPGA via High-Level Synthesis (HLS).

## Architecture

4 strategy agents explore an optimization search tree:
- **Pragma Agent** — inserts/tunes HLS pragmas (PIPELINE, UNROLL, ARRAY_PARTITION, etc.)
- **Restructuring Agent** — code-level transforms (loop splitting, branch elimination, strength reduction)
- **Memory Agent** — memory architecture (array partitioning, BRAM/URAM/register selection, data layout)
- **Pipeline Agent** — task-level parallelism (DATAFLOW, FIFO sizing, multi-stage pipelines)

Supporting agents: Profiler (bottleneck analysis), Validator (CSIM/CSYNTH correctness gate), Evaluator (metric comparison), Orchestrator (search tree navigation via UCB1).

## Build Commands

```bash
make install      # pip install -e .[dev]
make test         # pytest tests/
make lint         # ruff check src/
make typecheck    # mypy src/
make eval         # python eval/score.py
make clean        # remove build artifacts
```

## Key Conventions

- Python 3.11+
- Direct Anthropic SDK (`anthropic` package) — no heavyweight agent frameworks
- HLS code in `hls/` directory — C/C++ compatible with Vitis HLS
- `ap_uint<128>` for all 128-bit data (not byte arrays)
- Column-major byte layout in 128-bit words
- Search tree stored as JSON (`results/search_tree.json`)
- Code snapshots per node in `snapshots/node_XXX/`

## Project Structure

```
src/                  # Python source
  agents/             # Agent implementations
  search_tree.py      # Search tree data structure
  report_parser.py    # CSYNTH XML report parser
  snapshot_manager.py # Code snapshot manager
  orchestrator.py     # Orchestrator agent
hls/                  # HLS C++ source (AES-128 kernel)
scripts/              # Standalone CLI tools
tests/                # pytest test suite
eval/                 # Eval harness (score.py)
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
