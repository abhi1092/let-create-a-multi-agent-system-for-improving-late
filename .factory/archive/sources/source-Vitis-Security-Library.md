---
tags:
  - factory
  - source
  - AES-HLS-Agent
  - HLS
  - Xilinx
source: factory-archivist
date: 2026-05-01
---

# Source: Xilinx Vitis Security Library — AES HLS Reference

**Repository**: [GitHub](https://github.com/Xilinx/Vitis_Libraries/tree/master/security)
**License**: Apache 2.0

## Summary
Official Xilinx/AMD AES HLS implementation in the Vitis Libraries ecosystem. Uses `ap_uint<128>` for data blocks. Supports AES-128/192/256. Build flow: CSIM → CSYNTH → COSIM → VIVADO_SYN → VIVADO_IMPL.

## Key Details
- AES implementation: `security/L1/include/xf_security/aes.hpp`
- Benchmarks: AES-256-CBC encrypt with 4 kernels × 12 PUs on Alveo U250
- Provides architecture template for our baseline implementation

## Relevance to AES-HLS-Agent
- Reference architecture for our baseline AES-128 ECB implementation
- Validates use of `ap_uint<128>` for HLS data representation
- Build flow (Makefile with CSIM/CSYNTH targets) matches our planned infrastructure
