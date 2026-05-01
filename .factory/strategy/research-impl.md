# Implementation Research Report — AES-HLS-Agent

## 1. AES-128 HLS Code Structure (Baseline Design)

### Architecture from Xilinx Vitis Security Library

The Xilinx reference implementation (`xf_security/aes.hpp`, 1010 lines) uses a **template-specialized class hierarchy**:

```
aesTable (base: S-box + inverse S-box as const member arrays)
  └── aesEnc<128> (10-round encryption, key_list[11])
  └── aesDec<128> (10-round decryption)
```

**Key design patterns to replicate:**

1. **Data representation**: Use `ap_uint<128>` exclusively for state/key — never `uint8_t` arrays. This gives native 128-bit XOR, range access, and clean synthesis.

2. **S-box**: `static const ap_uint<8> sbox[256]` with `#pragma HLS resource variable=sbox core=ROM_nP_LUTRAM` to map to distributed LUTRAM for parallel access. Full S-box (256 entries) + inverse S-box for decryption.

3. **Key schedule**: Separate `KeyExpansion()` that pre-computes all 11 round keys into `ap_uint<128> roundKeys[11]` with `#pragma HLS array_partition variable=roundKeys complete` for simultaneous access.

4. **Round operations** (all `#pragma HLS inline`):
   - **SubBytes**: Fully unrolled loop of 16 S-box lookups: `state(i*8+7, i*8) = sbox[state(i*8+7, i*8)]` with `#pragma HLS unroll`
   - **ShiftRows**: Explicit bit-range byte swaps (hardcoded assignments, no loops). Row 0 untouched, Row 1 left-1, Row 2 left-2, Row 3 left-3. Uses column-major byte layout in the 128-bit word.
   - **MixColumns**: `xtime()` (GF(2^8) multiply-by-2) helper + unrolled 4-column loop. Each column: `a0^xtime(a0^a1)^t`, etc. Skipped in final round.
   - **AddRoundKey**: Single `state ^= roundKeys[round]` — the cleanest operation.

5. **Round loop**: 10 rounds (1-9 with MixColumns, round 10 without). The loop itself is sequential (each round depends on previous) but inner operations are fully parallel via `unroll`. For the baseline, no `#pragma HLS pipeline` on the round loop — this is the first optimization target.

6. **Top-level function signature**:
   ```cpp
   void aes_encrypt_128(ap_uint<128> plaintext, ap_uint<128> key, ap_uint<128> &ciphertext);
   ```
   With `#pragma HLS INTERFACE` directives for port configuration. Pass-by-value for inputs, pass-by-reference for output.

### Baseline Structure (No Optimization Pragmas)

The baseline should be a clean, correct implementation with ONLY:
- `#pragma HLS INTERFACE` on the top-level function (required for synthesis)
- `#pragma HLS inline` on helper functions (structural, not optimization)
- NO `pipeline`, `unroll`, `array_partition`, or `resource` pragmas — these are what the strategy agents will add

Expected baseline metrics: ~130 clock cycles latency, ~1 Gbps throughput (iterative, no pipelining).

### Byte Layout in ap_uint<128>

Column-major 4x4 state matrix mapped to 128 bits:
```
Bits [7:0]     = s[0][0]   (row 0, col 0)
Bits [15:8]    = s[1][0]   (row 1, col 0)
Bits [23:16]   = s[2][0]   (row 2, col 0)
Bits [31:24]   = s[3][0]   (row 3, col 0)
Bits [39:32]   = s[0][1]   (row 0, col 1)
...
Bits [127:120] = s[3][3]   (row 3, col 3)
```

### HLS-Incompatible Constructs to Avoid

| Construct | Reason | Alternative |
|-----------|--------|-------------|
| `malloc`/`new` | No dynamic memory in hardware | Static arrays |
| Recursion | Unbounded call stack | Iterative loops |
| `std::vector`, STL containers | Use dynamic memory | Fixed-size arrays |
| `try`/`catch` | No exception handling | Return codes |
| Function pointers | Cannot resolve at synthesis | Direct calls or templates |
| `printf` in synth code | System call | Testbench only |
| Variable-bound loops | HLS needs static trip counts | Constants or `loop_tripcount` pragma |

---

## 2. Vitis HLS Project Setup and Tcl Scripting

### Execution Command
```bash
vitis_hls -f run_hls.tcl
```

### Complete run_hls.tcl Template

```tcl
# run_hls.tcl — AES-128 HLS project automation
# Usage: vitis_hls -f run_hls.tcl

# --- Project setup ---
open_project -reset aes_hls_prj
set_top aes_encrypt_128
add_files hls/aes128.cpp -cflags "-I./hls"
add_files hls/aes128.h -cflags "-I./hls"
add_files -tb hls/tb_aes128.cpp -cflags "-I./hls"
add_files -tb hls/tb_test_vectors.h -cflags "-I./hls"

# --- Solution setup ---
open_solution -reset solution1 -flow_target vivado
set_part {xcu200-fsgd2104-2-e}
create_clock -period 3.33 -name default

# --- Execution control (driven by env or Makefile) ---
# Default: csim + csynth
if {[info exists env(HLS_CSIM)] && $env(HLS_CSIM) == 1} {
    csim_design
}
if {[info exists env(HLS_CSYNTH)] && $env(HLS_CSYNTH) == 1} {
    csynth_design
}
if {[info exists env(HLS_COSIM)] && $env(HLS_COSIM) == 1} {
    cosim_design -rtl verilog -tool xsim
}

exit
```

### Key Tcl Commands Reference

| Command | Purpose |
|---------|---------|
| `open_project -reset name` | Create/reset project |
| `set_top func_name` | Set synthesis top function |
| `add_files file -cflags "..."` | Add design source |
| `add_files -tb file -cflags "..."` | Add testbench |
| `open_solution -reset name -flow_target vivado` | Create solution |
| `set_part {part_string}` | Target FPGA device |
| `create_clock -period ns -name default` | Clock constraint |
| `csim_design` | Run C simulation |
| `csynth_design` | Run C synthesis |
| `cosim_design -rtl verilog` | Run co-simulation |

### Tcl Directive Equivalents (for directives.tcl)

Instead of in-source pragmas, directives can be applied externally:
```tcl
set_directive_pipeline "aes_encrypt_128" -II 1
set_directive_array_partition -type complete "aes_encrypt_128" roundKeys
set_directive_unroll "aes_encrypt_128/round_loop"
set_directive_inline "SubBytes"
```

### File Layout After Synthesis

```
aes_hls_prj/
  solution1/
    syn/
      report/
        aes_encrypt_128_csynth.xml    ← synthesis report (XML)
        aes_encrypt_128_csynth.rpt    ← human-readable report
      verilog/                         ← generated RTL
    sim/                               ← co-sim results
```

---

## 3. CSYNTH Report XML Structure and Parsing

### XML File Location
```
<project>/solution1/syn/report/<top_function>_csynth.xml
```
For this project: `aes_hls_prj/solution1/syn/report/aes_encrypt_128_csynth.xml`

### XML Structure

```xml
<profile>
  <UserAssignments>
    <Part>xcu200-fsgd2104-2-e</Part>
    <TargetClockPeriod>3.33</TargetClockPeriod>
  </UserAssignments>

  <PerformanceEstimates>
    <SummaryOfTimingAnalysis>
      <EstimatedClockPeriod>3.621</EstimatedClockPeriod>
    </SummaryOfTimingAnalysis>
    <SummaryOfOverallLatency>
      <Best-caseLatency>10</Best-caseLatency>
      <Average-caseLatency>15</Average-caseLatency>
      <Worst-caseLatency>20</Worst-caseLatency>
      <Interval-min>11</Interval-min>
      <Interval-max>21</Interval-max>
    </SummaryOfOverallLatency>
  </PerformanceEstimates>

  <AreaEstimates>
    <Resources>
      <BRAM_18K>4</BRAM_18K>
      <DSP>0</DSP>           <!-- DSP48E in older versions -->
      <FF>1234</FF>
      <LUT>567</LUT>
      <URAM>0</URAM>
    </Resources>
    <AvailableResources>
      <BRAM_18K>5376</BRAM_18K>
      <DSP>12288</DSP>
      <FF>3456000</FF>
      <LUT>1728000</LUT>
      <URAM>1280</URAM>
    </AvailableResources>
  </AreaEstimates>
</profile>
```

### XPath Reference

| Metric | XPath |
|--------|-------|
| Target clock (ns) | `./UserAssignments/TargetClockPeriod` |
| Estimated clock (ns) | `./PerformanceEstimates/SummaryOfTimingAnalysis/EstimatedClockPeriod` |
| Best latency (cycles) | `./PerformanceEstimates/SummaryOfOverallLatency/Best-caseLatency` |
| Worst latency (cycles) | `./PerformanceEstimates/SummaryOfOverallLatency/Worst-caseLatency` |
| Min II | `./PerformanceEstimates/SummaryOfOverallLatency/Interval-min` |
| Max II | `./PerformanceEstimates/SummaryOfOverallLatency/Interval-max` |
| LUT | `./AreaEstimates/Resources/LUT` |
| FF | `./AreaEstimates/Resources/FF` |
| BRAM | `./AreaEstimates/Resources/BRAM_18K` |
| DSP | `./AreaEstimates/Resources/DSP` or `./AreaEstimates/Resources/DSP48E` |

### Parsing Caveats

1. **"?" values**: Latency/II fields can contain `"?"` for data-dependent trip counts. Parser must handle this gracefully (return `None`).
2. **DSP48E vs DSP**: Vivado HLS uses `<DSP48E>`, Vitis HLS 2022+ uses `<DSP>`. Normalize to `DSP` in the parser.
3. **URAM**: May be absent for older device families. Check with `find()` returning `None`.
4. **Throughput calculation**: `throughput_gbps = 128 / (II * clock_period_ns)` where 128 is the block size in bits.

### Python Parser Pattern

```python
import xml.etree.ElementTree as ET

def parse_csynth_report(xml_path: str) -> dict:
    root = ET.parse(xml_path).getroot()
    
    def safe_int(path):
        el = root.find(path)
        if el is None or el.text == '?':
            return None
        return int(el.text)
    
    def safe_float(path):
        el = root.find(path)
        return float(el.text) if el is not None else None
    
    clk = safe_float('./PerformanceEstimates/SummaryOfTimingAnalysis/EstimatedClockPeriod')
    latency = safe_int('./PerformanceEstimates/SummaryOfOverallLatency/Worst-caseLatency')
    ii = safe_int('./PerformanceEstimates/SummaryOfOverallLatency/Interval-max')
    
    # Resource extraction with DSP48E/DSP normalization
    resources = root.find('./AreaEstimates/Resources')
    dsp_el = resources.find('DSP') or resources.find('DSP48E')
    
    throughput_gbps = None
    if clk and ii:
        throughput_gbps = 128.0 / (ii * clk)  # bits / (cycles * ns/cycle) = Gbps
    
    return {
        'latency_cycles': latency,
        'ii': ii,
        'clock_period_ns': clk,
        'frequency_mhz': 1000.0 / clk if clk else None,
        'throughput_gbps': throughput_gbps,
        'luts': safe_int('./AreaEstimates/Resources/LUT'),
        'ffs': safe_int('./AreaEstimates/Resources/FF'),
        'brams': safe_int('./AreaEstimates/Resources/BRAM_18K'),
        'dsps': int(dsp_el.text) if dsp_el is not None else 0,
    }
```

---

## 4. Anthropic SDK Tool Use Patterns for Agents

### Core Architecture: Reusable Agentic Loop

Each agent (Profiler, Pragma, Memory, etc.) runs the same generic loop with different system prompts, tools, and models:

```python
import anthropic
import json

client = anthropic.Anthropic()  # Uses ANTHROPIC_API_KEY env var

def run_agent(
    system_prompt: str,
    tools: list[dict],
    user_message: str,
    tool_executor: callable,  # (tool_name, tool_input) -> result
    model: str = "claude-sonnet-4-6",
    max_iterations: int = 10,
) -> str:
    messages = [{"role": "user", "content": user_message}]
    
    for _ in range(max_iterations):
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            system=system_prompt,
            tools=tools,
            messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})
        
        if response.stop_reason != "tool_use":
            return "\n".join(b.text for b in response.content if b.type == "text")
        
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                try:
                    result = tool_executor(block.name, block.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result) if not isinstance(result, str) else result,
                    })
                except Exception as e:
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": f"Error: {e}",
                        "is_error": True,
                    })
        messages.append({"role": "user", "content": tool_results})
    
    return "Error: max iterations reached."
```

### Tool Definition Format

```python
{
    "name": "read_file",
    "description": "Read the contents of an HLS source file. Returns the full file content as a string.",
    "input_schema": {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to the file relative to project root"}
        },
        "required": ["path"]
    }
}
```

### Multi-Agent Orchestration Pattern

The Orchestrator's tools are `delegate_to_X` functions that internally call `run_agent()` for each sub-agent:

```python
def orchestrator_executor(tool_name, tool_input):
    if tool_name == "run_profiler":
        return run_agent(PROFILER_SYSTEM, PROFILER_TOOLS, tool_input["task"],
                        profiler_executor, model="claude-sonnet-4-6")
    elif tool_name == "run_pragma_agent":
        return run_agent(PRAGMA_SYSTEM, PRAGMA_TOOLS, tool_input["task"],
                        pragma_executor, model="claude-sonnet-4-6")
    # ... other agents

# Orchestrator uses Opus for complex reasoning
result = run_agent(ORCHESTRATOR_SYSTEM, ORCHESTRATOR_TOOLS, user_task,
                  orchestrator_executor, model="claude-opus-4-6")
```

### Model Selection

| Agent | Model | Rationale |
|-------|-------|-----------|
| Orchestrator | `claude-opus-4-6` | Complex search tree reasoning, strategy selection |
| Profiler | `claude-sonnet-4-6` | Analytical report parsing |
| Pragma Agent | `claude-sonnet-4-6` | Domain-specific pragma knowledge |
| Restructuring Agent | `claude-sonnet-4-6` | Code transformation |
| Memory Agent | `claude-sonnet-4-6` | Memory architecture reasoning |
| Pipeline Agent | `claude-sonnet-4-6` | Dataflow design |
| Validator | `claude-sonnet-4-6` | Result interpretation |
| Evaluator | `claude-sonnet-4-6` | Metric comparison |

### tool_choice Options

| Option | When to Use |
|--------|-------------|
| `{"type": "auto"}` | Default — Claude decides whether to call tools |
| `{"type": "any"}` | Force tool use (e.g., Profiler must always run synthesis) |
| `{"type": "tool", "name": "X"}` | Force a specific tool call |

### Key SDK Patterns

- **Multiple tool calls**: Claude can call multiple tools in one turn. Process ALL `tool_use` blocks and return ALL results.
- **Error handling**: Use `"is_error": True` in tool_result for errors — Claude can then reason about the failure.
- **tool_result ordering**: `tool_result` blocks must come first in the content array before any text.
- **Conversation history**: Append both assistant and user messages to build the conversation — each agent has its own isolated history.

---

## 5. Search Tree Implementation

A search tree module was created at `src/search_tree.py` during research. Key design:

### Classes

- **`NodeStatus`** enum: `valid`, `rejected_csim`, `rejected_csynth`, `pruned`, `merged`
- **`SearchNode`** dataclass: Matches spec exactly — `node_id`, `parent_id`, `code_snapshot`, `strategy_agent`, `hypothesis`, `metrics`, `composite_score`, `status`, `children`, `decision`, `timestamp`. Extra fields: `visit_count`, `total_reward` for UCB1.
- **`SearchTree`** class: Core operations below.

### Operations

| Method | Description |
|--------|-------------|
| `add_node(parent_id, strategy, hypothesis, metrics, status)` | Auto-increments ID, links parent, computes score |
| `get_node(id)` | O(1) dict lookup |
| `get_children(id)` | Returns child SearchNode list |
| `get_path_to_root(id)` | List from node to root |
| `get_leaf_nodes()` | Active leaves (skips pruned/rejected) |
| `get_best_node()` | Max composite_score among valid nodes |
| `get_siblings(id)` | Other children of same parent |
| `prune_subtree(id, reason)` | Marks node + descendants as PRUNED |
| `select_ucb1(C, agents, max_depth)` | UCB1 selection with untried-strategy bonus |
| `backpropagate(node_id, reward)` | Propagates reward up path |
| `pareto_frontier(objectives)` | N-objective Pareto frontier |
| `save(path)` / `load(path)` | JSON serialization with metadata |
| `visualize()` | ASCII tree art matching spec format |
| `summary()` | Dict for results/summary.json |

### Composite Scoring

Each metric normalized to [0,1] using configurable `(lo, hi)` ranges. Negative weights mean "lower is better" (inverted before weighting):

| Metric | Weight | Range | Direction |
|--------|--------|-------|-----------|
| latency_cycles | -0.40 | (1, 200) | Lower is better |
| ii | -0.20 | (1, 200) | Lower is better |
| throughput_gbps | +0.25 | (0, 20) | Higher is better |
| luts | -0.05 | (0, 1728000) | Lower is better |
| ffs | -0.05 | (0, 3456000) | Lower is better |
| brams | -0.03 | (0, 5376) | Lower is better |
| dsps | -0.02 | (0, 12288) | Lower is better |

### UCB1 Selection

Standard UCT formula: `w_i/n_i + C * sqrt(ln(N) / n_i)` with `C = sqrt(2)`. Bonus of up to 0.5 for nodes with untried strategy agents among children. Unvisited nodes get infinite UCB (explore-first).

---

## 6. NIST SP 800-38A AES-128 ECB Test Vector Data

### Section F.1.1 — ECB-AES128.Encrypt

**Key:** `2B7E151628AED2A6ABF7158809CF4F3C`

| Block | Plaintext | Ciphertext |
|-------|-----------|------------|
| #1 | `6BC1BEE22E409F96E93D7E117393172A` | `3AD77BB40D7A3660A89ECAF32466EF97` |
| #2 | `AE2D8A571E03AC9C9EB76FAC45AF8E51` | `F5D3D58503B9699DE785895A96FDBAAF` |
| #3 | `30C81C46A35CE411E5FBC1191A0A52EF` | `43B1CD7F598ECE23881B00E3ED030688` |
| #4 | `F69F2445DF4F9B17AD2B417BE66C3710` | `7B0C785E27E8AD3F8223207104725DD4` |

### Section F.1.2 — ECB-AES128.Decrypt

Same key, same pairs (reversed direction). Decryption takes ciphertext → plaintext.

### Additional Test Vector (FIPS 197 Appendix B)

| Plaintext | Key | Ciphertext |
|-----------|-----|------------|
| `3243F6A8885A308D313198A2E0370734` | `2B7E151628AED2A6ABF7158809CF4F3C` | `3925841D02DC09FBDC118597196A0B32` |

### C++ Format for tb_test_vectors.h

```cpp
#ifndef TB_TEST_VECTORS_H
#define TB_TEST_VECTORS_H

#include "ap_int.h"

#define NUM_TEST_VECTORS 4

static const ap_uint<128> test_key =
    ap_uint<128>("2b7e151628aed2a6abf7158809cf4f3c", 16);

static const ap_uint<128> test_pt[NUM_TEST_VECTORS] = {
    ap_uint<128>("6bc1bee22e409f96e93d7e117393172a", 16),
    ap_uint<128>("ae2d8a571e03ac9c9eb76fac45af8e51", 16),
    ap_uint<128>("30c81c46a35ce411e5fbc1191a0a52ef", 16),
    ap_uint<128>("f69f2445df4f9b17ad2b417be66c3710", 16),
};

static const ap_uint<128> test_ct[NUM_TEST_VECTORS] = {
    ap_uint<128>("3ad77bb40d7a3660a89ecaf32466ef97", 16),
    ap_uint<128>("f5d3d58503b9699de785895a96fdbaaf", 16),
    ap_uint<128>("43b1cd7f598ece23881b00e3ed030688", 16),
    ap_uint<128>("7b0c785e27e8ad3f8223207104725dd4", 16),
};

#endif
```

---

## 7. File/Directory Structure Recommendation

```
project_root/
├── run.py                          # Main entry point (CLI)
├── Makefile                        # Wraps HLS + Python commands
├── pyproject.toml                  # Python dependencies (anthropic)
├── hls/
│   ├── aes128.cpp                  # AES-128 encryption kernel (mutable)
│   ├── aes128.h                    # Types, constants, S-box (mutable)
│   ├── aes_sbox.h                  # S-box + inverse S-box tables (mutable)
│   ├── tb_aes128.cpp               # CSIM testbench (FIXED)
│   ├── tb_test_vectors.h           # NIST test vector data (FIXED)
│   ├── run_hls.tcl                 # Vitis HLS automation script (mutable)
│   └── directives.tcl              # External directives file (mutable)
├── src/
│   ├── __init__.py
│   ├── orchestrator.py             # Orchestrator agent + search tree manager
│   ├── search_tree.py              # Search tree data structure (already created)
│   ├── report_parser.py            # CSYNTH XML report parser
│   ├── snapshot_manager.py         # Code snapshot store manager
│   └── agents/
│       ├── __init__.py
│       ├── base.py                 # Base agent class (shared run_agent loop)
│       ├── profiler.py             # Profiler agent
│       ├── pragma_agent.py         # Pragma strategy agent
│       ├── restructuring_agent.py  # Restructuring strategy agent
│       ├── memory_agent.py         # Memory strategy agent
│       ├── pipeline_agent.py       # Pipeline strategy agent
│       ├── validator.py            # Validator agent (CSIM + CSYNTH)
│       ├── evaluator.py            # Evaluator agent (metric comparison)
│       └── analyzer.py             # Analyzer (embedded in Orchestrator)
├── scripts/
│   └── parse_report.py             # Standalone report parser (FIXED)
├── snapshots/                      # Code snapshots per node
│   ├── node_000/
│   │   ├── aes128.cpp
│   │   └── aes128.h
│   └── ...
├── results/
│   ├── search_tree.json            # Full search tree
│   ├── summary.json                # Final results summary
│   ├── baseline.json               # Baseline metrics (FIXED)
│   └── output.json                 # Current run output
└── .factory/                       # Factory metadata
```

---

## 8. Build System (Makefile + Tcl) Patterns

### Makefile

```makefile
# Makefile for AES-HLS-Agent
PROJ_NAME = aes_hls_prj
SOLUTION = solution1
TOP_FUNC = aes_encrypt_128
PART = xcu200-fsgd2104-2-e
CLOCK = 3.33

# HLS tool
VITIS_HLS = vitis_hls

# Report path
REPORT_XML = $(PROJ_NAME)/$(SOLUTION)/syn/report/$(TOP_FUNC)_csynth.xml

.PHONY: csim csynth cosim clean run parse

# C simulation (correctness check)
csim:
	HLS_CSIM=1 HLS_CSYNTH=0 HLS_COSIM=0 $(VITIS_HLS) -f hls/run_hls.tcl

# C synthesis (generate reports)
csynth:
	HLS_CSIM=0 HLS_CSYNTH=1 HLS_COSIM=0 $(VITIS_HLS) -f hls/run_hls.tcl

# Full flow: csim + csynth
csim_csynth:
	HLS_CSIM=1 HLS_CSYNTH=1 HLS_COSIM=0 $(VITIS_HLS) -f hls/run_hls.tcl

# Co-simulation
cosim:
	HLS_CSIM=0 HLS_CSYNTH=0 HLS_COSIM=1 $(VITIS_HLS) -f hls/run_hls.tcl

# Parse synthesis report
parse: $(REPORT_XML)
	python scripts/parse_report.py $(REPORT_XML)

# Run the full agent system
run:
	python run.py

# Clean generated files
clean:
	rm -rf $(PROJ_NAME) vivado_hls.log vitis_hls.log
	rm -f results/output.json
```

### Integration with Agent System

The agents call HLS tools through `subprocess`:

```python
import subprocess

def run_csim(project_dir="."):
    result = subprocess.run(
        ["make", "csim"],
        cwd=project_dir,
        capture_output=True, text=True, timeout=300,
    )
    return result.returncode == 0, result.stdout, result.stderr

def run_csynth(project_dir="."):
    result = subprocess.run(
        ["make", "csynth"],
        cwd=project_dir,
        capture_output=True, text=True, timeout=600,
    )
    return result.returncode == 0, result.stdout, result.stderr
```

---

## 9. Key Technical Decisions and Rationale

### Decision 1: Separate KeyExpansion from Encrypt

**Choice**: Pre-compute all 11 round keys before encryption.
**Rationale**: Decouples key schedule from data path. Enables key reuse across blocks. The Xilinx reference does this (`updateKey()` + `process()`). Allows Pipeline Agent to later overlap key expansion with encryption.

### Decision 2: ap_uint<128> over byte arrays

**Choice**: Use `ap_uint<128>` for all 128-bit data.
**Rationale**: Native 128-bit XOR (`^=`), range access for byte extraction (`state(i*8+7, i*8)`), no pointer arithmetic. Synthesizes to clean 128-bit wires. This is the universal pattern in Xilinx's own implementations.

### Decision 3: S-box as static const array

**Choice**: `static const ap_uint<8> sbox[256]` in a header file.
**Rationale**: Synthesizes to either LUTRAM (with `resource` pragma) or BRAM (default). Memory Agent's primary optimization target — `ARRAY_PARTITION complete` converts to 256 individual registers for fully parallel SubBytes. Starting without partition pragma gives the Memory Agent a clear optimization to apply.

### Decision 4: Baseline with minimal pragmas

**Choice**: Only `#pragma HLS INTERFACE` in baseline. No pipeline, unroll, or partition.
**Rationale**: Creates maximum optimization headroom for strategy agents. The ~130-cycle baseline to ~11-cycle target represents the full optimization space. If the baseline already has pragmas, agents have less to contribute and the search tree is shallower.

### Decision 5: JSON-based search tree (not database)

**Choice**: `results/search_tree.json` with file-based snapshots.
**Rationale**: Append-only, bounded at ≤50 nodes. No concurrent access. JSON is human-readable for debugging. `shutil.copytree` for snapshots is simpler than git-based versioning. The search tree module handles save/load with metadata preservation.

### Decision 6: UCB1 for node selection

**Choice**: UCB1 (Upper Confidence Bound) with strategy diversity bonus.
**Rationale**: Balances exploitation (nodes with good scores) and exploration (untried strategies). The bonus for untried strategy agents ensures each leaf gets diverse optimization attempts before the system focuses. Standard MCTS selection — well-understood, no hyperparameter tuning needed beyond `C = sqrt(2)`.

### Decision 7: Direct SDK over agent frameworks

**Choice**: Raw `anthropic.Anthropic()` with explicit tool use loop.
**Rationale**: Per spec — "No heavyweight agent framework." The search tree logic is explicit Python code. The `run_agent()` function is ~30 lines. Each agent's tools map directly to `subprocess` calls (HLS tools) and file operations. No hidden state or magic routing.

### Decision 8: Sonnet for specialists, Opus for Orchestrator

**Choice**: `claude-sonnet-4-6` for all strategy agents, `claude-opus-4-6` for Orchestrator.
**Rationale**: Strategy agents have focused, well-defined tasks with clear tool interfaces — Sonnet handles these efficiently at lower cost ($0.35/node). The Orchestrator makes complex decisions about which paths to explore, when to merge, and when to backtrack — Opus's stronger reasoning is worth the premium ($0.50/decision).

### Decision 9: In-source pragmas over directives.tcl

**Choice**: Strategy agents modify the C++ source files directly with `#pragma HLS` statements, with `directives.tcl` as an optional secondary surface.
**Rationale**: In-source pragmas are co-located with the code they affect, making diffs readable and merge operations straightforward. The Pragma Agent can see exactly where each pragma is relative to the loop/function it targets. `directives.tcl` is available for the Memory Agent when it needs to set resource bindings that apply globally.

### Decision 10: Separate helper functions (SubBytes, ShiftRows, etc.)

**Choice**: Each AES operation as a separate `static void` function with `#pragma HLS inline`.
**Rationale**: Clean code structure that maps to AES spec sections. The Restructuring Agent can un-inline specific functions (remove `inline` pragma) to create synthesis boundaries for dataflow. The Pipeline Agent can reorganize these functions into producer-consumer stages. Starting with separate functions gives both agents clear manipulation targets.
