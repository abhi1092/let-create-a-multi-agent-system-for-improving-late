# Researcher Agent Output

- **timestamp:** 2026-05-01T17:57:54Z
- **exit_code:** 0

---

Implementation research complete. Here's what was produced:

**`.factory/strategy/research-impl.md`** — Comprehensive implementation research covering all 9 areas:

1. **AES-128 HLS code structure** — Based on Xilinx Vitis Security Library analysis. Column-major byte layout in `ap_uint<128>`, separate SubBytes/ShiftRows/MixColumns/AddRoundKey functions with inline pragmas, pre-computed key schedule.

2. **Vitis HLS Tcl scripting** — Complete `run_hls.tcl` template with env-var-driven csim/csynth/cosim control, targeting xcu200-fsgd2104-2-e at 3.33ns clock.

3. **CSYNTH XML parsing** — Full XPath reference for latency, II, clock period, and resource utilization. Handles DSP48E/DSP normalization and "?" values. Throughput formula: `128 / (II * clock_ns)` Gbps.

4. **Anthropic SDK tool use** — Generic `run_agent()` loop (~30 lines), multi-agent orchestration pattern where Orchestrator's tools delegate to sub-agents, model selection (Opus for Orchestrator, Sonnet for specialists).

5. **Search tree** — `src/search_tree.py` already created with UCB1 selection, composite scoring, Pareto frontier, JSON persistence, and ASCII visualization.

6. **NIST test vectors** — All 4 blocks from SP 800-38A F.1.1/F.1.2 with exact hex values, plus FIPS 197 Appendix B vector. C++ format using `ap_uint<128>("hex", 16)`.

7. **Directory structure** — Full file layout with clear separation of HLS sources, Python agents, snapshots, and results.

8. **Build system** — Makefile with csim/csynth/cosim/clean/run targets wrapping Tcl execution.

9. **10 key technical decisions** with rationale (separate key expansion, ap_uint over byte arrays, minimal baseline pragmas, UCB1 selection, direct SDK, etc.).

Also produced **`.factory/eval_profile.json`** and **`eval/score.py`** for evaluation.
