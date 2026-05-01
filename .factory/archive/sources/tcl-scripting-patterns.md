---
tags:
  - factory
  - research
  - aes-hls-agent
  - tcl
  - vitis-hls
title: "Vitis HLS Tcl Scripting Patterns"
date: 2026-05-01
source: factory-archivist
---

# Vitis HLS Tcl Scripting Patterns

## Summary

Complete Tcl scripting template for automating Vitis HLS project flows. Execution via `vitis_hls -f run_hls.tcl`.

## Key Commands

| Command | Purpose |
|---------|---------|
| `open_project -reset name` | Create/reset project |
| `set_top func_name` | Set synthesis top function |
| `add_files file -cflags "..."` | Add design source |
| `add_files -tb file` | Add testbench |
| `open_solution -reset name -flow_target vivado` | Create solution |
| `set_part {part_string}` | Target FPGA (xcu200-fsgd2104-2-e) |
| `create_clock -period 3.33 -name default` | ~300 MHz clock |
| `csim_design` | C simulation |
| `csynth_design` | C synthesis |
| `cosim_design -rtl verilog -tool xsim` | Co-simulation |

## Environment-Driven Execution

Tcl script uses `[info exists env(HLS_CSIM)]` pattern to selectively run csim/csynth/cosim based on environment variables. This integrates cleanly with Makefile targets.

## Directive Equivalents (directives.tcl)

External directives as alternative to in-source pragmas:
```tcl
set_directive_pipeline "aes_encrypt_128" -II 1
set_directive_array_partition -type complete "aes_encrypt_128" roundKeys
set_directive_unroll "aes_encrypt_128/round_loop"
set_directive_inline "SubBytes"
```

## Post-Synthesis File Layout

```
aes_hls_prj/solution1/syn/report/aes_encrypt_128_csynth.xml  <- synthesis report
aes_hls_prj/solution1/syn/verilog/                            <- generated RTL
aes_hls_prj/solution1/sim/                                    <- co-sim results
```

## Links

- [[aes-hls-agent]]
- Research file: `.factory/strategy/research-impl.md` Section 2
