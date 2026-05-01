## Research Strategy — Cycle 1 — 2026-05-01

### Context
- **Synthesis tool:** PandA-Bambu 2024.10 (AppImage on rh-h100-06)
- **Device:** xcu280-2Lfsvh2892-VVD (UltraScale+)
- **Clock:** 3.33ns (300 MHz)
- **Baseline latency:** 71 cycles
- **Target latency:** 15 cycles
- **Gap:** 56 cycles (4.73x improvement needed)

### Research Hypotheses

#### H1: Bambu Performance Preset + Forced Inlining
- **What:** Run Bambu with `--experimental-setup=BAMBU-PERFORMANCE-MP` and `--inline-fname=SubBytes,ShiftRows,MixColumns,AddRoundKey,KeyExpansion,xtime` plus `--extra-gcc-options='-funroll-all-loops -I/tmp/bambu_include'`
- **Why:** Bambu's compiler-level optimizations (O3, multi-port memory, aggressive inlining, auto-unrolling) should significantly reduce latency without any code changes
- **Expected impact:** Reduce latency from 71 to ~35-45 cycles
- **Type:** code (Bambu command-line flags only, no source modification)
- **Growth dimension:** capability_surface
- **Files to modify:** scripts/run_bambu.sh (update Bambu invocation flags)

#### H2: Manual Round Loop Unrolling + S-box Duplication
- **What:** Manually unroll the 9-round AES loop in `bambu_aes128.c` — write out all 10 rounds as straight-line code. Duplicate the sbox array into 16 independent copies to enable parallel lookups. Force all sub-functions inline.
- **Why:** The round loop is the dominant bottleneck (9 sequential iterations). Manual unrolling exposes the full dataflow to Bambu's scheduler, enabling maximum parallelism. S-box duplication removes the memory bottleneck (16 lookups per round through a single memory port).
- **Expected impact:** Reduce latency from ~35-45 to ~12-20 cycles
- **Type:** code
- **Growth dimension:** capability_surface
- **Files to modify:** hls/bambu_aes128.c (manual unrolling + S-box duplication)

### Anti-patterns to Avoid
- Do not modify fixed surfaces (tb_aes128.cpp, tb_test_vectors.h, baseline.json, parse_report.py)
- Do not change the functional behavior — all 5 NIST test vectors must continue to pass
- Do not break Bambu compilation — maintain standard C compatibility

---

## Previous Build Plan (Build Mode)

### Dependency Graph

```
Phase 1: Scaffold + Eval
    |
    +-- Phase 2: Baseline AES-128 HLS Code
    |       |
    |       +-- Phase 3: CSIM Testbench + NIST Test Vectors
    |               |
    |               +-- Phase 4: HLS Tcl Scripting + Makefile HLS Targets
    |
    +-- Phase 5: CSYNTH Report Parser (Python)
    |
    +-- Phase 6: Search Tree + Snapshot Manager
    |
    +-- Phase 7: Agent Base Framework
            |
            +-- Phase 8: Profiler Agent
            |       |
            +-- Phase 9: Strategy Agents (Pragma, Restructuring, Memory, Pipeline)
            |       |
            +-- Phase 10: Validator + Evaluator Agents
                    |
                    +-- Phase 11: Orchestrator + Analyzer
                            |
                            +-- Phase 12: CLI Entry Point (run.py)
                                    |
                                    +-- Phase 13: Integration + End-to-End Tests
```

Note: Phases 5, 6, 7 depend only on Phase 1 and can be built in parallel. Phases 2-4 (C++ HLS code) are independent of Phases 5-7 (Python infrastructure) and can also proceed in parallel.

---

### Phase 1: Project Scaffold + Eval Harness

**Scope:** Foundation — directory structure, configuration, build system, eval harness, documentation.

**Files to create:**
- `CLAUDE.md` — project documentation for AI agents (build commands, architecture overview, key conventions)
- `pyproject.toml` — Python project config with dependencies: `anthropic`, `pytest`, `mypy`, `ruff`
- `Makefile` — top-level build targets: `make test`, `make lint`, `make typecheck`, `make eval`, `make clean`
- `src/__init__.py` — package init
- `src/agents/__init__.py` — agents subpackage init
- `hls/` — empty directory (placeholder for Phase 2)
- `scripts/` — empty directory (placeholder for Phase 5)
- `results/` — empty directory with `.gitkeep`
- `snapshots/` — empty directory with `.gitkeep`
- `tests/__init__.py` — test package
- `eval/score.py` — review and refine the researcher-generated eval harness

**Files to refine:**
- `eval/score.py` — the existing file is a good starting point. Verify:
  - All 6 eval dimensions are correct: `python_tests`, `python_typecheck`, `python_lint`, `hls_compile`, `search_tree_integrity`, `report_parser`
  - Weights sum to 1.0 (they do: 0.25+0.15+0.10+0.20+0.15+0.15 = 1.0)
  - `hls_compile` uses `g++ -fsyntax-only` as a proxy when Vitis HLS is unavailable — good design
  - Add a `tests/` directory existence check to `check_python_tests` to avoid crash when no tests exist yet

**Key decisions:**
- Python 3.11+ required (for `dataclass` features, `typing` improvements)
- No heavyweight agent frameworks — direct Anthropic SDK
- `ruff` for linting (fast, single tool), `mypy` for type checking
- Makefile wraps both Python tooling and HLS flow (Phase 4 adds HLS targets)

**Acceptance criteria:**
- `make lint` runs (may report 0 issues on empty src)
- `make typecheck` runs
- `python eval/score.py` produces valid JSON output
- Directory structure matches research recommendation

---

### Phase 2: Baseline AES-128 HLS Code

**Scope:** Clean AES-128 ECB encryption implementation in HLS-compatible C++ with NO optimization pragmas.

**Files to create:**
- `hls/aes128.h` — types, constants, function declarations
  - `#include <ap_int.h>` for `ap_uint<128>`, `ap_uint<8>`
  - Top-level function declaration: `void aes_encrypt_128(ap_uint<128> plaintext, ap_uint<128> key, ap_uint<128> &ciphertext)`
  - Constants: `AES_ROUNDS = 10`, `AES_NK = 4`, `AES_NB = 4`
  - Column-major byte layout convention (bits [7:0] = s[0][0], bits [15:8] = s[1][0], etc.)

- `hls/aes_sbox.h` — S-box and inverse S-box lookup tables
  - `static const ap_uint<8> sbox[256]` — full AES S-box (Rijndael)
  - `static const ap_uint<8> inv_sbox[256]` — inverse S-box for future decryption support
  - No pragmas on these arrays — Memory Agent's optimization target

- `hls/aes128.cpp` — AES-128 encryption kernel
  - Helper functions (all `static`, with `#pragma HLS inline` — structural, not optimization):
    - `SubBytes(ap_uint<128> &state)` — 16 S-box lookups using bit-range access
    - `ShiftRows(ap_uint<128> &state)` — explicit byte swaps (hardcoded, no loops)
    - `xtime(ap_uint<8> x)` — GF(2^8) multiply-by-2
    - `MixColumns(ap_uint<128> &state)` — 4-column unrolled loop
    - `AddRoundKey(ap_uint<128> &state, ap_uint<128> roundKey)` — single XOR
    - `KeyExpansion(ap_uint<128> key, ap_uint<128> roundKeys[11])` — pre-compute all round keys
  - Top-level function `aes_encrypt_128`:
    - `#pragma HLS INTERFACE` directives for ports (required for synthesis, not optimization)
    - KeyExpansion → 10 rounds (SubBytes→ShiftRows→MixColumns(rounds 1-9)→AddRoundKey)
    - Sequential round loop — NO pipeline/unroll/partition pragmas

**Key decisions (from research):**
- `ap_uint<128>` for all 128-bit data (not byte arrays) — native XOR, clean synthesis
- Separate `KeyExpansion` from encrypt — enables Pipeline Agent to overlap later
- Each AES operation as a separate function — gives Restructuring Agent manipulation targets
- Only `#pragma HLS INTERFACE` and `#pragma HLS inline` in baseline — maximizes optimization headroom for strategy agents

**Acceptance criteria:**
- `g++ -std=c++14 -fsyntax-only -I./hls hls/aes128.cpp` compiles clean (proxy for HLS compatibility)
- Code matches NIST AES specification (Rijndael) — correctness verified in Phase 3
- No optimization pragmas present (pipeline, unroll, array_partition, resource)
- `eval/score.py` `hls_compile` dimension scores 1.0

---

### Phase 3: CSIM Testbench + NIST Test Vectors

**Scope:** Correctness gate — C++ testbench verifying AES against NIST SP 800-38A test vectors.

**Files to create:**
- `hls/tb_test_vectors.h` — NIST test vector data (FIXED surface — must not be modified later)
  - Test key: `2B7E151628AED2A6ABF7158809CF4F3C`
  - 4 ECB encrypt test vectors from NIST SP 800-38A Section F.1.1
  - 1 additional vector from FIPS 197 Appendix B
  - Format: `static const ap_uint<128>` arrays using hex string constructor
  - `#define NUM_TEST_VECTORS 4` (or 5 with FIPS 197)

- `hls/tb_aes128.cpp` — CSIM testbench (FIXED surface)
  - `#include "aes128.h"` and `"tb_test_vectors.h"`
  - `int main()`: loop through test vectors, call `aes_encrypt_128`, compare output to expected ciphertext
  - Print PASS/FAIL per vector with hex values for debugging
  - Return 0 if all pass, 1 if any fail
  - Must work with both `vitis_hls csim_design` and standalone `g++` compilation

**Acceptance criteria:**
- Testbench compiles with `g++ -std=c++14 -I./hls hls/tb_aes128.cpp hls/aes128.cpp -o tb_test`
- When linked with the baseline AES code, all 4 NIST vectors pass (return code 0)
- Test output format: `Test 1: PASS` or `Test 1: FAIL (expected: <hex>, got: <hex>)`

**Note:** The testbench files are FIXED surfaces — once created, they must never be modified to make tests pass. Only `aes128.cpp` / `aes128.h` / `aes_sbox.h` can change.

---

### Phase 4: HLS Tcl Scripting + Makefile HLS Targets

**Scope:** Vitis HLS project automation and build system integration.

**Files to create:**
- `hls/run_hls.tcl` — Vitis HLS project automation script (mutable surface)
  - `open_project -reset aes_hls_prj`
  - `set_top aes_encrypt_128`
  - `add_files` for design sources with `-cflags "-I./hls"`
  - `add_files -tb` for testbench files
  - `open_solution -reset solution1 -flow_target vivado`
  - `set_part {xcu200-fsgd2104-2-e}` (Alveo U200)
  - `create_clock -period 3.33 -name default` (~300 MHz)
  - Environment-variable-driven execution: `HLS_CSIM`, `HLS_CSYNTH`, `HLS_COSIM`
  - `exit` at end

- `hls/directives.tcl` — external directives file (mutable surface, starts empty)
  - Placeholder with comments explaining format: `set_directive_pipeline`, `set_directive_array_partition`, etc.
  - Memory Agent can use this for global resource bindings

**Files to update:**
- `Makefile` — add HLS targets:
  - `make csim` — run C simulation (`HLS_CSIM=1 vitis_hls -f hls/run_hls.tcl`)
  - `make csynth` — run C synthesis (`HLS_CSYNTH=1 vitis_hls -f hls/run_hls.tcl`)
  - `make cosim` — run co-simulation
  - `make csim_csynth` — combined flow
  - `make parse` — parse synthesis report XML
  - `make hls-clean` — remove `aes_hls_prj/` and HLS logs
  - Variables: `VITIS_HLS`, `PROJ_NAME`, `SOLUTION`, `TOP_FUNC`, `PART`, `CLOCK`, `REPORT_XML`
  - Also add `make tb-compile` target for g++-based standalone testbench compilation (works without Vitis HLS)

**Acceptance criteria:**
- `make tb-compile` compiles the standalone testbench with g++
- Tcl script has correct paths and environment variable gating
- Makefile HLS targets correctly set env vars and invoke `vitis_hls -f`
- `make hls-clean` removes generated directories

---

### Phase 5: CSYNTH Report Parser

**Scope:** Python module that parses Vitis HLS CSYNTH XML reports into structured JSON.

**Files to create:**
- `src/report_parser.py` — CSYNTH XML report parser module (mutable surface)
  - `parse_csynth_report(xml_path: str) -> dict` — main parsing function
  - XPath extraction for: target clock, estimated clock, best/worst latency, min/max II, LUT, FF, BRAM, DSP, URAM
  - Handles edge cases: `"?"` values (data-dependent trip counts → `None`), `DSP48E` vs `DSP` normalization, missing `URAM` for older devices
  - Throughput calculation: `128 / (II * clock_period_ns)` Gbps
  - Resource utilization percentages against available resources
  - Returns typed dict: `{"latency_cycles": int|None, "ii": int|None, "clock_period_ns": float|None, "frequency_mhz": float|None, "throughput_gbps": float|None, "luts": int, "ffs": int, "brams": int, "dsps": int, "utilization": {...}}`

- `scripts/parse_report.py` — standalone CLI wrapper (FIXED surface)
  - `python scripts/parse_report.py <xml_path>` → writes `results/output.json`
  - Imports from `src.report_parser`
  - Outputs JSON to stdout AND writes to `results/output.json`

- `tests/test_report_parser.py` — unit tests
  - Create a sample CSYNTH XML fixture (minimal valid structure)
  - Test normal parsing, `"?"` handling, DSP48E normalization, missing elements
  - Test throughput calculation accuracy

**Acceptance criteria:**
- `python -c "from src.report_parser import parse_csynth_report; print('OK')"` succeeds
- Unit tests pass: `pytest tests/test_report_parser.py -v`
- Parser handles all edge cases from research (?, DSP48E, URAM)
- `eval/score.py` `report_parser` dimension scores 1.0

---

### Phase 6: Search Tree + Snapshot Manager

**Scope:** Refine existing search tree, add snapshot manager, add comprehensive tests.

**Files to refine:**
- `src/search_tree.py` — review and refine the researcher-generated implementation
  - Verify `add_node` signature matches spec (researcher used positional `code_snapshot` param — ensure consistency)
  - Verify composite scoring weights match spec: latency -0.40, ii -0.20, throughput +0.25, luts -0.05, ffs -0.05, brams -0.03, dsps -0.02
  - **Fix:** researcher's weights have `ffs: -0.03, dsps: -0.04` but spec says `ffs: -0.05, dsps: -0.02` — correct these
  - **Fix:** researcher's metric_ranges differ from spec (ii range (1,50) vs spec's (1,200), luts 1.2M vs spec's 1.728M) — align with spec
  - Verify UCB1 selection, Pareto frontier, visualization all work
  - Add type hints throughout

**Files to create:**
- `src/snapshot_manager.py` — code snapshot store manager
  - `SnapshotManager` class:
    - `__init__(self, snapshots_dir: str = "snapshots")` 
    - `save_snapshot(node_id: int, source_files: dict[str, str]) -> str` — copy HLS source files to `snapshots/node_XXX/`, return hash
    - `load_snapshot(node_id: int) -> dict[str, str]` — read HLS source files from snapshot dir
    - `restore_snapshot(node_id: int, target_dir: str)` — copy snapshot files to target directory
    - `compute_hash(source_files: dict[str, str]) -> str` — SHA256 of concatenated file contents
    - `list_snapshots() -> list[int]` — list available snapshot node IDs
    - `delete_snapshot(node_id: int)` — remove a snapshot directory

- `tests/test_search_tree.py` — comprehensive tests
  - Node CRUD: add, get, children, siblings, path_to_root
  - Composite scoring: verify weights and normalization
  - Pruning: subtree pruning marks all descendants
  - UCB1 selection: unvisited nodes selected first, exploration vs exploitation
  - Pareto frontier: verify non-dominated set
  - JSON round-trip: save → load → verify equality
  - Visualization: verify ASCII output structure
  - Edge cases: empty tree, single node, deep tree

- `tests/test_snapshot_manager.py` — snapshot manager tests
  - Save/load round-trip
  - Hash consistency
  - Restore to target directory

**Acceptance criteria:**
- All tests pass: `pytest tests/test_search_tree.py tests/test_snapshot_manager.py -v`
- `eval/score.py` `search_tree_integrity` dimension scores 1.0
- Search tree weights/ranges match the project specification exactly
- Snapshot save/load/restore works with sample HLS files

---

### Phase 7: Agent Base Framework

**Scope:** Reusable agentic loop and common infrastructure for all agents.

**Files to create:**
- `src/agents/base.py` — base agent infrastructure
  - `run_agent(system_prompt, tools, user_message, tool_executor, model, max_iterations) -> str`
    - Generic tool-use loop using `anthropic.Anthropic()`
    - Handles multiple tool calls per turn
    - Error handling with `is_error: True` in tool_result
    - Iteration limit with clear error message
    - Returns final text response
  - Common tool definitions (reusable across agents):
    - `read_file(path: str) -> str` — read HLS source file
    - `write_file(path: str, content: str) -> str` — write modified HLS source
    - `read_directory(path: str) -> list[str]` — list files in directory
    - `run_command(cmd: str, timeout: int) -> dict` — execute shell command (for HLS tools)
    - `get_search_tree_node(node_id: int) -> dict` — query search tree
    - `get_search_tree_summary() -> dict` — tree statistics
  - Common tool executor: `make_tool_executor(project_root: str, search_tree: SearchTree) -> callable`
  - Model constants: `ORCHESTRATOR_MODEL = "claude-opus-4-6"`, `SPECIALIST_MODEL = "claude-sonnet-4-6"`
  - Agent configuration dataclass: `AgentConfig(name, system_prompt, tools, model, max_iterations)`

- `tests/test_agent_base.py` — unit tests
  - Test tool executor for read_file, write_file, run_command
  - Test that run_agent handles the tool loop correctly (mock the Anthropic client)
  - Test error handling (tool execution failure, max iterations reached)

**Key decisions:**
- Direct `anthropic.Anthropic()` — no framework abstraction
- Each agent gets an isolated message history
- Tool executors are closures over project state (search tree, file paths)
- `tool_choice: {"type": "auto"}` by default — agents decide when to use tools

**Acceptance criteria:**
- `python -c "from src.agents.base import run_agent, make_tool_executor; print('OK')"` succeeds
- Tool executor correctly reads/writes files in the project
- Unit tests pass with mocked Anthropic client
- `mypy src/agents/base.py` clean

---

### Phase 8: Profiler Agent

**Scope:** Agent that runs CSYNTH and produces structured performance reports identifying bottlenecks.

**Files to create:**
- `src/agents/profiler.py` — Profiler agent (mutable surface)
  - System prompt: instructs the agent to analyze CSYNTH reports and identify bottlenecks
    - Which loops have high latency
    - Which arrays cause memory port conflicts
    - Where II > 1 due to data dependencies
    - Which functions are not inlined
    - Critical path and resource distribution across AES stages
  - Tools: `read_file`, `run_csynth` (calls `make csynth`), `parse_csynth_report` (calls report parser)
  - Input: node_id or path to HLS source files
  - Output: structured JSON performance report with:
    - `overall_metrics`: latency, II, throughput, resource utilization
    - `bottlenecks`: list of identified bottlenecks with location, type, severity
    - `stage_breakdown`: metrics per AES stage (SubBytes, ShiftRows, MixColumns, AddRoundKey, KeyExpansion)
    - `recommendations`: high-level suggestions for each strategy agent domain
  - `run_profiler(source_dir: str, search_tree: SearchTree, node_id: int) -> dict` — entry point

- `tests/test_profiler.py` — unit tests with mocked CSYNTH output

**Acceptance criteria:**
- Profiler agent can be instantiated and its tools work
- Given a sample CSYNTH XML, produces a valid performance report
- Report identifies correct bottleneck types (loop latency, memory conflicts, II degradation)
- System prompt is specific and actionable (not vague suggestions)

---

### Phase 9: Strategy Agents (Pragma, Restructuring, Memory, Pipeline)

**Scope:** Four specialized strategy agents, each targeting a distinct optimization domain.

**Files to create:**

- `src/agents/pragma_agent.py` — Pragma strategy agent (mutable surface)
  - System prompt: deep knowledge of ALL Vitis HLS pragmas
    - `PIPELINE`, `UNROLL`, `ARRAY_PARTITION`, `INLINE`, `LOOP_MERGE`, `LOOP_FLATTEN`
    - `BIND_STORAGE`, `BIND_OP`, `ALLOCATION`, `LATENCY`
    - Pragma interactions (e.g., PIPELINE implies UNROLL of inner loops)
    - Parameter tuning (II values, partition factors, unroll factors)
  - Tools: `read_file`, `write_file`, `get_profiler_report`
  - Input: profiler report + current source code + search tree context (what's been tried)
  - Output: modified HLS source with pragma insertions + hypothesis explaining expected impact
  - Must NOT restructure code — only insert/modify pragmas

- `src/agents/restructuring_agent.py` — Restructuring strategy agent (mutable surface)
  - System prompt: code-level transformations for HLS-friendliness
    - Loop splitting, loop fusion, function inlining/outlining
    - Converting iterative loops to unrolled structures
    - Branch elimination (ternary/bitwise selection)
    - Strength reduction
  - Tools: `read_file`, `write_file`, `get_profiler_report`
  - Must NOT insert pragmas — only restructure C++ code
  - Must preserve functional equivalence

- `src/agents/memory_agent.py` — Memory strategy agent (mutable surface)
  - System prompt: memory architecture optimization
    - Array partitioning strategies (cyclic, block, complete)
    - BRAM vs URAM vs register selection via `BIND_STORAGE`
    - Dual-port memory exploitation
    - Data layout transformations (AoS → SoA)
    - S-box memory organization
    - Reducing memory port conflicts that cause II degradation
  - Tools: `read_file`, `write_file`, `get_profiler_report`, `write_directives` (for directives.tcl)
  - Focuses on memory section of profiler report

- `src/agents/pipeline_agent.py` — Pipeline strategy agent (mutable surface)
  - System prompt: task-level parallelism and dataflow design
    - Function decomposition for `DATAFLOW` pragma
    - FIFO channel sizing between dataflow stages
    - Multi-stage pipeline architectures
    - Overlapping key expansion with encryption
    - Ping-pong buffers for continuous data flow
  - Tools: `read_file`, `write_file`, `get_profiler_report`
  - Restructures at the architectural level — how functions interact

- `tests/test_strategy_agents.py` — unit tests for all four agents
  - Test that each agent has the correct tools, system prompt, and model
  - Test that system prompts enforce domain boundaries (pragma agent can't restructure, etc.)
  - Mock agent execution to verify output format

**Key decisions:**
- Each agent's system prompt explicitly prohibits cross-domain changes
- All use `claude-sonnet-4-6` (cost-effective for focused tasks)
- Each agent gets the profiler report as context — they read it to decide what to optimize
- The hypothesis field is mandatory — agents must explain their reasoning

**Acceptance criteria:**
- All four agents instantiate cleanly
- System prompts contain specific HLS domain knowledge (not generic instructions)
- Each agent's tool set matches its domain (Memory Agent gets `write_directives`, others don't)
- Tests verify domain isolation

---

### Phase 10: Validator + Evaluator Agents

**Scope:** Hard correctness gate (Validator) and metric comparison (Evaluator).

**Files to create:**
- `src/agents/validator.py` — Validator agent (mutable surface)
  - System prompt: correctness gatekeeper
    - Run CSIM on modified code using NIST test vector testbench
    - If any test vector fails → reject optimization, log failure details
    - If CSIM compilation fails (common with pragma conflicts) → capture error, return
    - Run CSYNTH to verify synthesis succeeds → extract metrics
    - Only code passing BOTH CSIM and CSYNTH becomes a valid node
  - Tools: `run_csim` (calls `make csim`), `run_csynth` (calls `make csynth`), `read_file`, `parse_report`
  - Input: path to modified HLS source files
  - Output: `{"csim_pass": bool, "csynth_pass": bool, "metrics": dict|None, "errors": list[str]}`
  - `validate(source_dir: str) -> dict` — entry point

- `src/agents/evaluator.py` — Evaluator agent (mutable surface)
  - System prompt: metric comparison specialist
    - Parse CSYNTH report from validated node
    - Compare metrics against parent node in search tree
    - Compute composite score using the search tree's scoring function
    - Determine if optimization is: improvement, regression, or neutral
    - Breakdown of metric changes (latency delta, II delta, throughput delta, resource delta)
    - Flag Pareto-dominated nodes for pruning (worse on ALL metrics)
    - Check resource utilization < 80% of target device capacity
  - Tools: `get_search_tree_node`, `parse_report`
  - Input: node metrics + parent node metrics
  - Output: `{"verdict": "improvement"|"regression"|"neutral", "composite_score": float, "metric_deltas": dict, "pareto_dominated": bool, "resource_warning": bool}`
  - `evaluate(node_metrics: dict, parent_metrics: dict, search_tree: SearchTree) -> dict` — entry point

- `tests/test_validator.py` — unit tests with mocked subprocess calls
- `tests/test_evaluator.py` — unit tests with sample metrics

**Acceptance criteria:**
- Validator correctly runs CSIM and CSYNTH via subprocess
- Validator returns structured results with pass/fail and error details
- Evaluator correctly computes metric deltas and verdicts
- Evaluator flags Pareto-dominated nodes
- Resource utilization > 80% triggers a warning
- Tests pass for all cases: pass/fail/compilation-error/regression/improvement

---

### Phase 11: Orchestrator + Analyzer

**Scope:** Central coordinator that manages the search tree and dispatches strategy agents.

**Files to create:**
- `src/agents/analyzer.py` — Analyzer / strategy selector (mutable surface)
  - Not a standalone agent — embedded logic used by the Orchestrator
  - `analyze_profiler_report(report: dict, search_tree: SearchTree, node_id: int) -> list[str]`
    - Given a profiler report and tree history, recommends which strategy agents to dispatch
    - Considers: which strategies have been tried on this subtree, which bottleneck types are present, which strategies succeeded on sibling branches
    - Returns ordered list of strategy agent names
  - `select_strategies(node: SearchNode, tree: SearchTree, max_branches: int = 2) -> list[str]`
    - Budget-aware: limit parallel branches based on cost tracking

- `src/orchestrator.py` — Orchestrator agent (mutable surface)
  - Uses `claude-opus-4-6` for complex search tree reasoning
  - System prompt: search tree navigator with 6 operations:
    - **SELECT**: Choose leaf node via UCB1 (calls `search_tree.select_ucb1()`)
    - **BRANCH**: From selected node, dispatch 1-2 strategy agents in parallel to create child nodes
    - **COMPARE**: After branches evaluated, rank children by composite score
    - **MERGE**: When two siblings both improved on different axes, attempt to combine changes into a new child
    - **BACKTRACK**: Abandon subtree when (a) all strategies tried with no improvement, (b) resource exceeded, (c) latency regressed >20%
    - **TERMINATE**: Stop when targets met (latency ≤ 15, throughput ≥ 8.0 Gbps), OR node budget (50) exhausted, OR all leaves pruned, OR 5 consecutive <5% improvements
  - Tools: `run_profiler`, `run_pragma_agent`, `run_restructuring_agent`, `run_memory_agent`, `run_pipeline_agent`, `run_validator`, `run_evaluator`, `get_tree_state`, `select_node`, `merge_snapshots`
  - Main loop: `run_exploration(max_nodes: int = 50, target_latency: int = 15, target_throughput: float = 8.0) -> dict`
  - Cost tracking: per-node and total, with throttling if burn rate > $0.50/node
  - The Orchestrator's tools internally call `run_agent()` for each sub-agent (multi-agent delegation pattern from research)

- `tests/test_orchestrator.py` — unit tests
  - Test SELECT with UCB1 (mocked tree)
  - Test BRANCH dispatching (mocked agents)
  - Test TERMINATE conditions (all 4 conditions)
  - Test BACKTRACK triggers
  - Test cost tracking and throttling

**Key decisions:**
- Orchestrator uses Opus ($0.50/decision) — justified for complex tree reasoning
- Strategy agents dispatched as tool calls from Orchestrator's perspective
- Merge operation validates via Validator — auto-reject if CSIM/CSYNTH fails
- Cost tracking is first-class — logs per-node cost and enforces $25 budget

**Acceptance criteria:**
- Orchestrator can be instantiated with a search tree
- SELECT correctly uses UCB1 to pick nodes
- BRANCH dispatches agents and creates child nodes
- TERMINATE fires on all 4 conditions
- Cost tracking correctly accumulates per-node costs
- Tests verify the full exploration loop with mocked agents

---

### Phase 12: CLI Entry Point

**Scope:** User-facing command-line interface.

**Files to create:**
- `run.py` — main entry point
  - `python run.py` — full search tree exploration
  - `python run.py --max-nodes 20` — limit search tree to 20 nodes
  - `python run.py --baseline-only` — just run baseline CSIM + CSYNTH, print metrics
  - `python run.py --resume` — resume from existing `results/search_tree.json`
  - `python run.py --target-device xc7a35t` — override target FPGA device
  - `python run.py --strategy pragma` — run only one strategy agent (single strategy mode)
  - `python run.py --from-node 7` — branch from a specific node in existing tree
  - `python run.py --visualize` — print the search tree as ASCII art and exit
  - Uses `argparse` for argument parsing
  - Validates prerequisites: `ANTHROPIC_API_KEY` env var, HLS source files exist
  - Terminal output format matches spec:
    ```
    Node 7 (parent: 3) | Strategy: Pragma Agent
      Hypothesis: Add ARRAY_PARTITION complete to S-box
      CSIM:    PASS (NIST vectors: 4/4)
      CSYNTH:  OK (latency: 45→13 cycles, II: 5→1, freq: 250 MHz)
      Throughput: 2.84 Gbps → 9.85 Gbps (+247%)
      Resources: LUT 3,204→8,932 | FF 1,856→6,120 | BRAM 2→0 | DSP 0→0
      Score: 0.87 (parent: 0.42)
      Decision: ACCEPT — new best node.
    ```
  - On completion: print best path, write `results/summary.json`, write final `results/search_tree.json`
  - Error handling: missing API key, missing Vitis HLS, synthesis timeout

- `tests/test_cli.py` — CLI argument parsing tests

**Acceptance criteria:**
- `python run.py --help` prints usage
- `python run.py --visualize` works with an existing search_tree.json
- `python run.py --baseline-only` validates prerequisites and runs (or reports missing Vitis HLS)
- All CLI flags parse correctly
- Output format matches the spec

---

### Phase 13: Integration + End-to-End Tests

**Scope:** Verify the full system works end-to-end, with comprehensive test coverage.

**Files to create/update:**
- `tests/test_integration.py` — integration tests
  - Test the full pipeline: snapshot → profiler → strategy agent → validator → evaluator → tree update
  - Use mocked CSYNTH results (no Vitis HLS required)
  - Verify search tree is correctly updated after each operation
  - Verify snapshot save/load across nodes
  - Test merge operation: combine two sibling snapshots, validate, evaluate

- `tests/test_e2e.py` — end-to-end tests (limited, no Vitis HLS)
  - Test `--baseline-only` mode with g++ compilation
  - Test `--visualize` with a pre-built search tree
  - Test `--resume` with an existing `results/search_tree.json`
  - Test that the system gracefully handles missing Vitis HLS

- `tests/conftest.py` — shared pytest fixtures
  - Sample CSYNTH XML fixture
  - Sample search tree fixture (pre-populated with 5-8 nodes)
  - Mock Anthropic client fixture
  - Temporary directory fixtures for snapshots

**Files to update:**
- `eval/score.py` — final calibration
  - Ensure all 6 dimensions score correctly with the full codebase
  - Verify composite score calculation
- `CLAUDE.md` — update with final architecture, all make targets, testing instructions

**Acceptance criteria:**
- `make test` — all tests pass
- `make lint` — no lint issues
- `make typecheck` — no type errors
- `python eval/score.py` — composite score > 0.7
- Integration tests verify the full agent pipeline (with mocks)
- The system can run in "offline" mode (no Vitis HLS, no API key) for testing purposes

---

### Deferred (Human Intervention Required)

These items require the user to take action and are explicitly excluded from the build plan:

1. **Vitis HLS Installation** — user must install AMD/Xilinx Vitis HLS (free with registration, ~300GB) natively on Linux or via Docker ([vitis_docker](https://github.com/KastnerRG/vitis_docker)). The system detects whether `vitis_hls` is on PATH and reports a clear error if missing.

2. **ANTHROPIC_API_KEY** — user must set their Anthropic API key as an environment variable. The CLI validates this on startup and prints instructions if missing.

3. **Physical FPGA deployment** — v1 uses CSYNTH reports as ground truth. No bitstream generation or on-board testing.

---

### Summary

| Phase | Files | Key Deliverable |
|-------|-------|-----------------|
| 1 | 8-10 | Scaffold, eval harness, CLAUDE.md, pyproject.toml, Makefile |
| 2 | 3 | Baseline AES-128 HLS C++ code (no optimization pragmas) |
| 3 | 2 | CSIM testbench + NIST SP 800-38A test vectors |
| 4 | 3 | Vitis HLS Tcl scripting + Makefile HLS targets |
| 5 | 3 | CSYNTH XML report parser (Python) |
| 6 | 4 | Search tree refinement + snapshot manager + tests |
| 7 | 2 | Agent base framework (run_agent loop, tool definitions) |
| 8 | 2 | Profiler agent |
| 9 | 5 | Strategy agents: Pragma, Restructuring, Memory, Pipeline |
| 10 | 4 | Validator + Evaluator agents |
| 11 | 3 | Orchestrator + Analyzer (search tree navigation) |
| 12 | 2 | CLI entry point (run.py with all flags) |
| 13 | 4+ | Integration tests, end-to-end tests, final calibration |

**Total: 13 phases, ~45 files, complete system build**

**Parallelization opportunities:**
- Phases 2-4 (C++ HLS code) can proceed in parallel with Phases 5-7 (Python infrastructure)
- Phase 8 depends on Phases 5 + 7
- Phase 9 depends on Phase 7 only
- Phases 10-13 are sequential

**Risk factors:**
- AES-128 correctness: the baseline C++ implementation must exactly match NIST test vectors. The byte layout in `ap_uint<128>` (column-major 4x4 state matrix) is the most error-prone part.
- HLS compatibility: `g++ -fsyntax-only` is a proxy for Vitis HLS compilation. Some HLS-specific constructs (`ap_uint`, `#pragma HLS`) won't compile with standard g++ — the testbench needs conditional includes or mock headers for offline testing.
- Agent prompt quality: the system prompts for strategy agents must encode deep HLS domain knowledge. Vague prompts will produce vague optimizations. The research report provides specific patterns to encode.
