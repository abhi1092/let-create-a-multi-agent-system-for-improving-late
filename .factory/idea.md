# AES-HLS-Agent: Multi-Agent AES FPGA Optimizer via High-Level Synthesis

## Vision
A multi-agent system that uses specialized LLM-powered strategy agents to systematically explore and optimize AES-128 encryption for FPGA deployment through HLS pragma insertion and code restructuring. Starting from a pragma-free C implementation, strategy-specific agents (Pragma, Restructuring, Memory, Pipeline) apply targeted optimizations while an Orchestrator navigates a search tree of optimization paths — branching, comparing, merging, and backtracking — to reduce latency from ~130 clock cycles (iterative) to ~11 cycles (fully pipelined), achieving 10x+ throughput improvement without requiring physical FPGA hardware.

## Core Features

- **Baseline AES-128 HLS Implementation**: A clean AES-128 ECB C implementation written in HLS-compatible C/C++ with no optimization pragmas. Uses `ap_uint<128>` for data blocks and standard S-box lookup tables. Includes a top-level synthesis function with `#pragma HLS INTERFACE` directives for port configuration. This is the root node of the search tree — all optimization paths branch from here.

- **CSIM Testbench (Correctness Gate)**: A C/C++ testbench that verifies the AES implementation against NIST SP 800-38A test vectors via Vitis HLS C Simulation (CSIM). Tests AES-128 ECB encryption and decryption with the standard test vectors. Returns exit code 0 on pass, nonzero on failure. This is the hard correctness gate — no optimization is accepted without passing CSIM.

- **Synthesis Report Parser**: A Python module that runs `vitis_hls` CSYNTH and parses the resulting XML/JSON synthesis reports. Extracts: latency (clock cycles), initiation interval (II), estimated clock period (ns), resource utilization (LUTs, FFs, BRAMs, DSPs), and estimated throughput (Gbps). Outputs a structured JSON summary for agents to consume.

- **Profiler Agent**: Runs CSYNTH via the synthesis report parser and produces a structured performance report for any node in the search tree. Identifies bottlenecks: which loops have high latency, which arrays cause memory port conflicts, where II > 1 due to data dependencies, and which functions are not inlined. Reports the critical path and resource distribution across AES stages (SubBytes, ShiftRows, MixColumns, AddRoundKey, KeyExpansion). This is the diagnostic foundation that all strategy agents depend on.

- **Pragma Agent** (Strategy Specialist): Specializes in HLS directive insertion and tuning. Knows all Vitis HLS pragmas: `PIPELINE`, `UNROLL`, `ARRAY_PARTITION`, `INLINE`, `LOOP_MERGE`, `LOOP_FLATTEN`, `BIND_STORAGE`, `BIND_OP`, `ALLOCATION`, `LATENCY`. Understands pragma interactions (e.g., `PIPELINE` implies `UNROLL` of inner loops; `ARRAY_PARTITION complete` on S-box enables fully parallel lookups but increases LUT usage). Tunes pragma parameters: II values, partition factors, partition dimensions, unroll factors. Given a Profiler report and the current code state, produces a modified HLS source with targeted pragma insertions and a hypothesis explaining the expected impact (e.g., "Adding `PIPELINE II=1` to the round loop should reduce II from 10 to 1, ~10x throughput improvement"). This agent is grounded in LIFT's finding that pragma-specific optimization outperforms general-purpose approaches (3.52x over AutoDSE).

- **Restructuring Agent** (Strategy Specialist): Specializes in code-level transformations that make the C/C++ source more HLS-friendly. Capabilities: loop splitting (separate loop bodies with different access patterns), loop fusion (merge adjacent loops with compatible iteration spaces), function inlining/outlining (control synthesis boundaries), converting iterative round loops to fully unrolled structures (expose all 10 AES rounds as sequential logic), rewriting conditional logic to eliminate branches (replace if/else with ternary or bitwise selection for predictable synthesis), strength reduction (replace expensive operations with cheaper equivalents). Changes the structure of the C/C++ code while preserving functional equivalence. Does not insert pragmas — that is the Pragma Agent's domain.

- **Memory Agent** (Strategy Specialist): Specializes in memory architecture optimization for HLS. Handles: array partitioning strategies (cyclic for sequential access patterns, block for spatial locality, complete for full parallelism), BRAM vs URAM vs register selection via `BIND_STORAGE`, dual-port memory exploitation (restructure accesses to use both ports of a BRAM), data layout transformations (Array-of-Structures to Structure-of-Arrays for parallel field access), S-box memory organization (complete partitioning for fully parallel SubBytes, or multi-bank for reduced LUT cost), reducing memory port conflicts that cause II degradation. This agent reads the Profiler report's memory section specifically — port conflicts and BRAM utilization — to target the memory bottleneck.

- **Pipeline Agent** (Strategy Specialist): Specializes in task-level parallelism and dataflow design. Handles: function decomposition for `DATAFLOW` pragma (split monolithic AES function into producer-consumer stages), FIFO channel sizing between dataflow stages, multi-stage pipeline architectures (overlap SubBytes→ShiftRows→MixColumns→AddRoundKey across rounds), overlapping key expansion with encryption (compute round keys on-the-fly in parallel with encryption rounds), designing ping-pong buffers for continuous data flow. This agent restructures the AES implementation at the architectural level — changing how functions interact, not just how individual loops execute.

- **Validator Agent**: Runs CSIM on modified code using the NIST test vector testbench. If any test vector fails, the optimization is rejected with the failure logged. If CSIM compilation fails (common with HLS pragma conflicts), the error is captured and returned. Also runs CSYNTH to verify the design synthesizes without errors and extracts metrics. This agent is a hard gate: only code that passes CSIM and CSYNTH becomes a valid node in the search tree.

- **Evaluator Agent**: Parses the CSYNTH report from a validated node. Compares the new metrics (latency, II, throughput, resource utilization) against the parent node in the search tree. Computes a composite score: primary weight on latency reduction, secondary on II improvement, penalty for resource utilization exceeding 80% of target device capacity. Reports whether the optimization is an improvement, regression, or neutral, with a breakdown of metric changes. Flags Pareto-dominated nodes (worse on all metrics) for pruning.

- **Orchestrator Agent** (Search Tree Manager): Manages the systematic exploration of optimization paths. Maintains the search tree (see Search Tree below) and makes strategic decisions at each step:
  - **SELECT**: Choose which leaf node to explore next, prioritizing nodes with the best composite score and unexplored strategy agents.
  - **BRANCH**: From a selected node, dispatch one or more strategy agents in parallel to create child nodes. Each child represents the same parent code with a different optimization strategy applied.
  - **COMPARE**: After branches are evaluated, rank the children by composite score. Identify which strategies produced gains and which regressed.
  - **MERGE**: When two sibling branches both improved on different axes (e.g., Pragma Agent improved II while Memory Agent reduced port conflicts), attempt to combine their changes into a new child node. The merge is itself validated and evaluated — it may fail if the optimizations conflict.
  - **BACKTRACK**: Abandon a subtree when: (a) all strategy agents have been tried and none improved, (b) resource utilization exceeds device capacity, or (c) latency regressed by >20% from the parent. Mark the subtree as pruned with rationale.
  - **TERMINATE**: Stop when: the target metrics are met (latency ≤ 15 cycles, throughput ≥ 8.0 Gbps), or the total node budget (50 nodes) is exhausted, or all active leaf nodes are pruned, or 5 consecutive expansions yield <5% improvement on the best-known node.

- **Search Tree**: A JSON structure (`results/search_tree.json`) tracking the full exploration history. Each node contains:
  - `node_id`: Unique integer ID
  - `parent_id`: Parent node ID (null for root)
  - `code_snapshot`: Git-style hash of the HLS source files at this node
  - `strategy_agent`: Which agent produced this node (`pragma`, `restructuring`, `memory`, `pipeline`, `merge`, or `baseline`)
  - `hypothesis`: The agent's stated reasoning for the optimization
  - `metrics`: `{ latency_cycles, ii, throughput_gbps, frequency_mhz, luts, ffs, brams, dsps }`
  - `composite_score`: Weighted score used for comparison
  - `status`: `valid` | `rejected_csim` | `rejected_csynth` | `pruned` | `merged`
  - `children`: List of child node IDs
  - `decision`: The Orchestrator's branching/merging/backtracking decision and rationale at this node
  - `timestamp`: ISO 8601 timestamp

  The tree enables post-hoc analysis: which strategies work best at which optimization stage, which combinations are synergistic, and where diminishing returns set in. This is inspired by ACCLAIM's iterative refinement finding but extends it — instead of iterating along a single path, the system explores multiple promising paths and cross-pollinates successful strategies.

- **Code Snapshot Store**: A directory (`snapshots/`) containing the HLS source files for each valid node in the search tree, named by node ID (`snapshots/node_003/aes128.cpp`, etc.). The Orchestrator copies files here after each successful validation so any node can be restored for branching or merging. This decouples exploration from a linear file history.

- **Results Summary**: A final report (`results/summary.json`) with: root node metrics, best node metrics, total improvement percentages, the path from root to best node (ordered list of strategies applied), total nodes explored, pruned, and merged, and the Pareto frontier of latency vs. resource utilization across all valid nodes.

## Architecture
- **Language/Runtime**: Python 3.11+ for orchestration, HLS-compatible C/C++ for AES code. Python coordinates agents, manages the search tree, and parses synthesis reports; C/C++ is the optimization target that Vitis HLS synthesizes to RTL.
- **Framework**: Direct Anthropic SDK (`anthropic` Python package) with tool use. No heavyweight agent framework — the search tree logic is explicit Python code, not hidden in a framework. Tool definitions expose: file read/write, synthesis report parsing, search tree queries (get node metrics, get siblings, get path to root). This aligns with ACCLAIM's use of direct SDK calls over framework abstractions.
- **HLS Tool**: AMD/Xilinx Vitis HLS (free with registration). Used for CSIM (correctness), CSYNTH (synthesis reports), and optionally COSIM (RTL co-simulation). Runs in Docker via [vitis_docker](https://github.com/KastnerRG/vitis_docker) or native Linux installation. Most mature HLS tool with the largest ecosystem.
- **Data Storage**: JSON files for search tree and results. File-system snapshots for code states. No database needed — the search tree is append-only and bounded (≤50 nodes).
- **Key Libraries**: `anthropic` (LLM calls with tool use), `subprocess` (running Vitis HLS commands), `json` (search tree and results), `xml.etree.ElementTree` (parsing CSYNTH XML reports), `hashlib` (code snapshot hashing), `shutil` (snapshot directory management), `difflib` (generating diffs between nodes for merge conflict detection).
- **Build System**: Tcl scripts for Vitis HLS project configuration (standard HLS project flow) plus a Makefile wrapping common operations. Targets: `make csim` (correctness test), `make csynth` (synthesis), `make cosim` (optional RTL co-sim), `make clean`.
- **Target Device**: Xilinx xcu200-fsgd2104-2-e (Alveo U200) as the default synthesis target — widely used in benchmarks, well-documented timing/resource characteristics.

## User Interface

**CLI-based**. The primary entry point is a Python script:

```
python run.py                        # Run the full search tree exploration
python run.py --max-nodes 20         # Limit search tree to 20 nodes
python run.py --baseline-only        # Just run baseline CSIM + CSYNTH
python run.py --resume               # Resume from existing search_tree.json
python run.py --target-device xc7a35t  # Override target FPGA device
python run.py --strategy pragma      # Run only the Pragma Agent (single strategy)
python run.py --from-node 7          # Branch from a specific node in the tree
python run.py --visualize            # Print the search tree as ASCII art
```

**Primary user flow**:
1. User clones the repo and ensures Vitis HLS is installed (native or Docker)
2. User sets `ANTHROPIC_API_KEY` in environment
3. User runs `python run.py`
4. System prints each node's progress: strategy agent, hypothesis, CSIM pass/fail, synthesis metrics, Orchestrator decision
5. On completion, system prints the best path through the tree and writes results to `results/`

**Output format** (printed to terminal for each node):
```
Node 7 (parent: 3) | Strategy: Pragma Agent
  Hypothesis: Add ARRAY_PARTITION complete to S-box for fully parallel SubBytes
  CSIM:    PASS (NIST vectors: 4/4)
  CSYNTH:  OK (latency: 45→13 cycles, II: 5→1, freq: 250 MHz)
  Throughput: 2.84 Gbps → 9.85 Gbps (+247%)
  Resources: LUT 3,204→8,932 | FF 1,856→6,120 | BRAM 2→0 | DSP 0→0
  Score: 0.87 (parent: 0.42)
  Decision: ACCEPT — new best node. Branching with Memory + Pipeline agents next.

Search Tree (15 nodes explored, 3 pruned, 1 merged):
  [0] baseline (130 cyc, 0.98 Gbps)
  ├── [1] pragma: pipeline round loop (45 cyc) ✓
  │   ├── [3] memory: partition S-box (28 cyc) ✓
  │   │   ├── [7] pragma: partition + unroll (13 cyc) ★ BEST
  │   │   └── [8] restructuring: unroll rounds (19 cyc) ✓
  │   └── [4] restructuring: inline functions (40 cyc) ✗ pruned
  └── [2] pipeline: dataflow decomp (52 cyc) ✓
      └── [5] pragma: pipeline stages (22 cyc) ✓
```

## Non-Goals (v1)

- **Physical FPGA deployment**: v1 uses CSYNTH reports as ground truth. Bitstream generation and on-board testing require hardware and add hours per cycle.
- **AES-256 / AES-192**: v1 targets AES-128 only. The optimization techniques apply identically to longer key variants.
- **GCM / CBC / CTR modes**: v1 targets AES-128 ECB as the simplest case. Mode-specific optimizations are deferred.
- **Multi-kernel designs**: v1 optimizes a single AES encryption kernel. Multi-kernel parallelism (multiple AES cores on one FPGA) is deferred.
- **Side-channel resistance**: This is a throughput/latency optimization project. Countermeasures like masking or shuffling are out of scope.
- **Intel HLS / Bambu**: v1 targets Vitis HLS only.
- **Web UI or dashboard**: Results are JSON files and terminal output.
- **Multi-LLM ensemble**: v1 uses a single LLM provider (Anthropic Claude).
- **AXI interface optimization**: v1 focuses on compute kernel optimization, not host-FPGA data movement.
- **Genetic/evolutionary search**: v1 uses explicit tree search with LLM-driven strategy selection. Evolutionary approaches (Artemis-style) are a v2 extension.

## Open Questions

- **Vitis HLS installation**: Does the user have Vitis HLS installed natively on Linux, or should the project provide Docker-based setup? The Docker image is ~300GB. Recommendation: support both — detect native installation first, fall back to Docker instructions.
- **Target FPGA device family**: The default is Alveo U200 (datacenter). If the user targets a smaller device (e.g., Artix-7 for embedded), resource constraints will limit how aggressively the agents can unroll/pipeline. The `--target-device` flag allows overriding.
- **API key budget**: The tree search makes more LLM calls than the linear loop (up to 50 nodes × 3-4 agent calls per node = ~150-200 calls). Is there a per-run cost budget? See Cost Budget section for estimates.

## Research Configuration

### Research Target
- **Objective**: Minimize AES-128 encryption latency (clock cycles) and maximize throughput (Gbps) on FPGA via systematic LLM-driven HLS optimization, using strategy-specific agents exploring a search tree of optimization paths
- **Metric**: `latency_cycles` (clock cycles per 128-bit block from CSYNTH report) and `throughput_gbps` (computed as 128 bits x frequency_mhz / latency_cycles / 1000)
- **Target**: Latency <= 15 clock cycles, Throughput >= 8.0 Gbps (from ~130 cycles / ~1 Gbps baseline — representing a 10x improvement achievable with full pipelining and array partitioning per research findings)
- **Run Command**: `make clean && make csynth && python parse_report.py results/csynth_report.xml`
- **Result Path**: `results/output.json`
- **Result Parser**: json
- **Timeout**: 600

### Mutable Surfaces
- `hls/aes128.cpp` — AES-128 encryption kernel (top-level HLS function + round logic)
- `hls/aes128.h` — AES header (types, constants, S-box declarations)
- `hls/aes_sbox.h` — S-box and inverse S-box lookup tables
- `hls/directives.tcl` — Vitis HLS directives (alternative to in-source pragmas)
- `src/agents/pragma_agent.py` — Pragma strategy agent
- `src/agents/restructuring_agent.py` — Restructuring strategy agent
- `src/agents/memory_agent.py` — Memory strategy agent
- `src/agents/pipeline_agent.py` — Pipeline strategy agent
- `src/agents/profiler.py` — Profiler agent
- `src/agents/analyzer.py` — Analyzer / strategy selector (used by Orchestrator)
- `src/agents/validator.py` — Validator agent
- `src/agents/evaluator.py` — Evaluator agent
- `src/orchestrator.py` — Orchestrator with search tree management
- `src/search_tree.py` — Search tree data structure and operations
- `src/report_parser.py` — CSYNTH report parser
- `src/snapshot_manager.py` — Code snapshot store manager
- `hls/run_hls.tcl` — Vitis HLS project Tcl script

### Fixed Surfaces
- `hls/tb_aes128.cpp` — CSIM testbench with NIST SP 800-38A test vectors
- `hls/tb_test_vectors.h` — NIST test vector data (plaintext/ciphertext/key pairs)
- `results/baseline.json` — initial baseline synthesis metrics (fingerprinted)
- `scripts/parse_report.py` — synthesis report XML parser (produces output.json)

### Research Constraints
- Correctness is a hard gate: every optimization must pass CSIM against all NIST SP 800-38A test vectors before synthesis metrics are evaluated. A fast-but-wrong AES is a failure.
- The CSIM testbench and test vector data must not be modified to make tests pass.
- Resource utilization must stay within the target device capacity. An optimization that exceeds 80% LUT utilization on the target device is rejected.
- Each strategy agent should produce a focused change aligned with its specialty — the Pragma Agent inserts pragmas, the Restructuring Agent restructures code, etc. Cross-domain changes (e.g., Pragma Agent restructuring code) are prohibited to keep the search tree interpretable.
- The synthesis target device and clock constraint must remain constant across all nodes for fair comparison.
- Merge operations must be validated: when combining optimizations from two branches, the merged code must pass CSIM and CSYNTH. If merge produces conflicts or regressions, the merge node is marked `rejected` and both parent branches remain independent.
- Use Claude Sonnet for Profiler, strategy agents (Pragma, Restructuring, Memory, Pipeline), Validator, and Evaluator. Use Claude Opus for the Orchestrator (complex search tree reasoning and strategy selection).
- HLS source must remain in synthesizable C/C++ — no constructs that Vitis HLS cannot synthesize (dynamic memory allocation, recursive functions, variable-bound loops without trip count pragmas).
- Maximum search tree depth: 8 levels from root. Deeper paths indicate over-specialization with diminishing returns.

### Cost Budget
- Per-node budget: ~$0.35 (Profiler + strategy agent + Validator + Evaluator on Sonnet, ~4 calls)
- Orchestrator budget: ~$0.50 per decision point (Opus, ~1 call per 2-3 nodes)
- Total budget for 50-node exploration: ~$25.00 (50 nodes x $0.35 + ~17 Orchestrator calls x $0.50)
- If cost tracking shows burn rate exceeding $0.50/node, reduce parallel branching (try 1 strategy at a time instead of 2-3)

## Changes from Prior Draft

1. **Single Optimizer replaced by 4 strategy-specific agents**: The generic Optimizer agent is replaced by Pragma Agent, Restructuring Agent, Memory Agent, and Pipeline Agent. Each specializes in a distinct optimization strategy with deep domain knowledge. This is grounded in LIFT's finding that pragma-specific optimization outperforms general-purpose approaches by 3.52x.
2. **Linear loop replaced by search tree exploration**: The sequential cycle-based optimization loop (Profiler→Analyzer→Optimizer→Validator→Evaluator, repeat) is replaced by a tree-based search where the Orchestrator can branch (try multiple strategies from the same state), compare (evaluate which branches worked), merge (combine successful strategies), and backtrack (abandon failing paths). This extends ACCLAIM's iterative refinement finding with systematic exploration of the optimization space.
3. **Orchestrator role expanded**: The Orchestrator now manages search tree navigation (SELECT, BRANCH, COMPARE, MERGE, BACKTRACK, TERMINATE) rather than simply looping through cycles. It uses Claude Opus for complex strategic reasoning about which paths to explore.
4. **Code snapshot store added**: A `snapshots/` directory stores the HLS source files for each valid node, enabling branching from any point and merging across branches. This decouples exploration from linear file history.
5. **Search tree tracking added**: A JSON structure (`results/search_tree.json`) records every node with its parent, strategy agent, hypothesis, metrics, and Orchestrator decisions. Enables post-hoc analysis of strategy effectiveness.
6. **Node budget replaces cycle budget**: 50 nodes (each a unique code state + evaluation) replaces 15 cycles. The tree structure means the system can explore more states because it backtracks from dead ends instead of being stuck on a single path.
7. **Analyzer role clarified**: The Analyzer is now embedded in the Orchestrator's strategy selection logic rather than being a standalone agent. The Orchestrator reads the Profiler report and decides which strategy agents to dispatch, informed by the search tree history.
8. **Cost budget updated**: $25 total (up from $8) due to more nodes explored, but per-node cost is lower ($0.35 vs $0.50/cycle) because strategy agents are more focused than the generic Optimizer.
9. **CLI expanded**: New flags for tree-based exploration: `--max-nodes`, `--from-node`, `--strategy`, `--visualize`.
