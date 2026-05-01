# Research Report — AES-128 HLS Optimization via Bambu (Research Mode Cycle 1)

## Synthesis Tool
PandA-Bambu 2024.10 (AppImage) on CentOS Stream 9 (rh-h100-06)
Device: xcu280-2Lfsvh2892-VVD (UltraScale+), Clock: 3.33ns (300 MHz)

## Baseline Results
- Latency: 71 cycles (target: 15)
- Max frequency: 303.65 MHz (meets timing)
- Registers: 297, Flip-flops: 5825, BRAMs: 1, Distributed RAMs: 9, DSPs: 0

## Key Findings for Bambu Optimization

### Bambu Optimization Mechanisms
Unlike Vitis HLS which uses #pragma HLS directives, Bambu optimizes via:
- **Command-line presets**: `--experimental-setup=BAMBU-PERFORMANCE-MP` (O3, multi-port memory, aggressive inlining)
- **Compiler flags**: `-funroll-loops`, `-finline-functions` passed via `--extra-gcc-options`
- **Manual code restructuring**: The most effective approach — manually unroll loops, flatten function calls
- **Function inlining**: `--inline-fname=func1,func2` forces specific functions inline
- **Memory allocation**: `--memory-allocation-policy=ALL_BRAM` with multi-port access

### AES-Specific HLS Patterns
- Fully unrolled AES-128 achieves 11-15 cycles on Xilinx FPGAs
- S-box partitioning (complete array distribution) is critical for parallel lookups
- Merging KeyExpansion with rounds eliminates key scheduling overhead
- Expected phases: compiler flags (~35-45 cycles) → manual unroll (~15-25) → full flatten (~11-15)

---

# Prior Research Report: Multi-Agent System for Improving AES Latency

## Project Summary

The goal is to build a multi-agent system that uses specialized LLM-powered agents to analyze, benchmark, and optimize AES (Advanced Encryption Standard) implementations for reduced latency. This combines two active research areas: (1) AES performance optimization, and (2) LLM-based multi-agent code optimization systems.

---

## 1. AES Performance Landscape

### 1.1 Current Performance Baselines

AES performance varies dramatically depending on implementation approach:

| Implementation | Cycles/Byte | Throughput (single core) |
|---|---|---|
| Pure Python (pyaes) | ~1500 | ~3 MB/s |
| Pure C (table-based) | ~28-48 | ~250-350 MB/s |
| T-table optimized C | ~18-22 | ~500-700 MB/s |
| Bitsliced (SIMD) | ~7.5 | ~1.5 GB/s |
| AES-NI (hardware) | ~1.3-3.5 | ~1.5-3.3 GB/s |
| AES-NI (optimized, parallel modes) | ~0.24 (multi-core) | ~8-15 Gbps/core |
| VAES + AVX-512 (Sapphire Rapids) | <0.24 | ~20-30 Gbps/core |
| CUDA GPU (optimized T-tables, RTX 2070 Super) | N/A | ~878.6 Gbps |

Key insight: The gap between naive software AES and hardware-accelerated AES is **4-13.5x**. The gap between unoptimized and optimized software-only AES is **2-5x**. Both represent meaningful optimization targets for an agent system.

Sources: [Crypto++ benchmarks](https://www.cryptopp.com/wiki/Benchmarks), [ctiming project](https://github.com/hadipourh/ctiming), [aesbench](https://github.com/lelegard/aesbench), [AES-NI SSL Performance Study](https://calomel.org/aesni_ssl_performance.html)

### 1.2 AES Modes and Their Parallelism

Not all AES modes are equal for optimization:

| Mode | Parallelizable | Authenticated | Latency Profile |
|---|---|---|---|
| ECB | Yes (trivially) | No | Lowest latency, insecure for most uses |
| CBC (encrypt) | No (sequential) | No | High latency — each block depends on previous ciphertext |
| CBC (decrypt) | Yes | No | Low latency |
| CTR | Yes | No | Low latency, embarrassingly parallel |
| GCM | Yes (CTR) + GHASH | Yes | Low latency + auth overhead (~5-10%) |

For AES-CBC with `aesenc` latency of 7 cycles and 10 rounds: 10 x 7 = 70 cycles per 16-byte block = **4.375 cycles/byte serial**. AES-CTR on Haswell allows 7 blocks in parallel, processing one `aesenc` per cycle.

GCM is the most practical target: parallelizable, authenticated, widely used in TLS 1.3.

### 1.3 AES-128 vs AES-256 Performance

With AES-NI enabled (from [Calomel.org benchmarks](https://calomel.org/aesni_ssl_performance.html)):
- AES-128-CBC: ~1,561 MB/s at 8192-byte blocks
- AES-256-CBC: ~1,131 MB/s at 8192-byte blocks (~28% slower)
- AES-128-GCM: ~2,607 MB/s
- AES-256-GCM: ~2,251 MB/s

AES-256 requires 14 rounds vs AES-128's 10 rounds — about **40% more computation**.

---

## 2. AES Internals & Optimization Techniques

### 2.1 AES Structure (Targets for Optimization)

AES-128 performs 10 rounds, each containing:
1. **SubBytes** — S-box substitution (nonlinear, most expensive in software)
2. **ShiftRows** — byte permutation (cheap)
3. **MixColumns** — matrix multiplication over GF(2^8) (moderate cost)
4. **AddRoundKey** — XOR with round key (trivial)

Plus initial **Key Expansion** (one-time cost per key).

### 2.2 T-Table Approach

Merges SubBytes, ShiftRows, and MixColumns into four 256-entry lookup tables (4 KB total). Reduces each round to **16 table lookups + 12 XORs**. An implementation using T-tables can be **~20% faster** than a traditional byte-by-byte approach.

For GPU implementations, a single T_i table suffices since the tables are simply rotations of each other.

**Trade-off**: Vulnerable to cache-timing side-channel attacks since table indices depend on secret key material. In the first round, `T[plaintext XOR roundkey]` leaks key bits through cache access patterns.

- Reference: [AES-Optimization T-tables (GitHub)](https://github.com/pjok1122/AES-Optimization)

### 2.3 Bitslicing

Expresses AES operations as single-bit logical operations (AND, XOR, OR, NOT), enabling N parallel encryptions on an N-bit processor. Kasper & Schwabe achieved **7.59 cycles/byte** on Core 2 — up to **25% faster** than previous implementations — while being inherently immune to cache-timing attacks.

Key characteristics:
- Requires multiple blocks simultaneously (latency for single blocks is high)
- Scales with SIMD register width (SSE=128-bit=4 blocks, AVX-512=512-bit=16 blocks)
- Permuting bits is zero-cost at runtime (resolved at compile time as variable renaming)
- Code is extremely linear — runs well on pipelined CPUs with low risk of stalls

With AVX-512: can exceed AES-NI throughput (27+ Gbps).

- Key paper: [Kasper & Schwabe, CHES 2009](https://cryptojedi.org/papers/aesbs-20090616.pdf)
- Tutorial: [Bitslicing, An Introduction (Tim Taubert)](https://timtaubert.de/blog/2018/08/bitslicing-an-introduction/)

### 2.4 Hardware Acceleration (AES-NI)

Dedicated CPU instructions for AES rounds:
- Intel: `AESENC`, `AESENCLAST`, `AESDEC`, `AESDECLAST`, `AESKEYGENASSIST` (since Westmere 2010)
- ARM: Crypto Extensions (`AESE`, `AESD`, `AESMC`, `AESIMC`)
- RISC-V: Scalar and vector crypto extensions (ratified 2022-2023)

Performance characteristics (Intel Haswell):
- `aesenc` latency: 7 cycles, throughput: 1 instruction/cycle
- Optimized AES-128 parallel modes: ~0.24 cycles/byte on 6 cores
- Single-core AES-128: ~1.3 cycles/byte in parallel modes
- CBC encrypt (serial): ~3x slower than parallel modes

Benefits: **4-13.5x speedup**, **90% energy reduction**, eliminates cache-timing side channels.

Newer: VAES (vectorized AES) + AVX-512 on Sapphire Rapids doubles throughput again. IPsec-MB can match or exceed dedicated QAT hardware.

Sources: [Intel AES-NI White Paper](https://www.intel.com/content/dam/develop/public/us/en/documents/10tb-24-breakthrough-aes-performance-with-intel-aes-new-instructions-final-secure.pdf), [AES instruction set (Wikipedia)](https://en.wikipedia.org/wiki/AES_instruction_set)

### 2.5 GPU Acceleration

CUDA-based AES implementations using T-tables with bank-conflict removal achieved **878.6 Gbps** for AES-128 on RTX 2070 Super — a **2.56x speedup** over prior GPU results, outperforming CPU AES-NI.

Five optimization strategies from [hybrid CPU-GPU study (MDPI 2025)](https://www.mdpi.com/2076-3417/15/7/3863):
1. Data shuffling
2. I/O bottleneck reduction
3. Adaptive workload distribution
4. Ping-pong processing
5. Bit-slicing parallelization (highest gains on large datasets)

The `__byte_perm()` CUDA instruction replaces bit rotations with fewer operations.

- Paper: [GPU AES Optimization (ePrint 2021/646)](https://eprint.iacr.org/2021/646.pdf)

### 2.6 Other Optimization Techniques

- **On-the-fly key generation**: Merge round key computation with encryption to eliminate key schedule latency. Important for workloads with frequent key changes.
- **Loop unrolling**: Reduce branch overhead in round loops (expect 10-20% improvement).
- **Instruction-level parallelism**: Interleave independent block encryptions to fill pipeline bubbles.
- **S-box algebraic decomposition**: Compute S-box as GF(2^8) inversion via tower field arithmetic (GF(2^4) operations), saving gates/instructions.
- **Cache-line alignment**: Align key material and state arrays to 64-byte boundaries.

---

## 3. Existing AES Implementations (Optimization Targets)

### 3.1 tiny-AES-c

- **Focus**: Minimal code size and portability
- **Modes**: ECB, CBC, CTR
- **Key sizes**: 128/192/256
- **Code size**: ~1171 bytes (ARM CTR only), <1K in THUMB, <200 bytes RAM
- **Platforms**: x86-64, ARM-32, AVR-8
- **License**: Public domain
- **Verified**: Against NIST SP 800-38A test vectors
- **Limitations**: No padding (buffers must be 16-byte multiples), no error checking, no HW acceleration
- **Optimization potential**: HIGH — no T-tables, no SIMD, no AES-NI. Ideal baseline.
- [GitHub](https://github.com/kokke/tiny-AES-c)

### 3.2 micro-AES (polfosol)

- Even smaller than tiny-AES-c, influenced by it
- Supports ECB, CBC, CTR, **GCM** (more modes than tiny-AES-c)
- <2.5KB compiled for AES-128-GCM or AES-256-GCM
- Speed is sacrificed for code simplicity and memory minimization
- [GitHub](https://github.com/polfosol/micro-AES)

### 3.3 OpenSSL AES

- **Focus**: Production performance with hardware acceleration
- **Modes**: Full suite (ECB, CBC, CTR, GCM, XTS, CCM, etc.)
- Core based on Rijmen/Bosselaers/Barreto's optimized Rijndael (`rijndael-alg-fst.c`)
- Uses platform-specific assembly (AES-NI, ARMv8 crypto)
- Usually the fastest library due to specialized assembly in critical operations
- **Benchmark tool**: `openssl speed -evp aes-128-cbc` (use `-elapsed` for wall clock)
- Disable AES-NI: `OPENSSL_ia32cap="~0x200000200000000"`
- [Source: aes_core.c](https://github.com/openssl/openssl/blob/master/crypto/aes/aes_core.c)

### 3.4 BearSSL

- Constant-time implementation with bitslicing over 32-bit registers
- Two blocks processed in parallel for CTR and CBC decryption
- "ct" variant: constant-time AES immune to timing attacks
- [Speed Benchmarks](https://www.bearssl.org/speed.html)

### 3.5 Python Libraries

| Library | Backend | AES-NI | Best For |
|---|---|---|---|
| **PyCryptodome** | C extensions (self-contained) | Yes | Small-data symmetric, low-level control |
| **cryptography** | OpenSSL wrapper | Yes (via OpenSSL) | Large-data, asymmetric, TLS workflows |
| **pyaes** | Pure Python | No | Educational only (~1500 cpb) |

PyCryptodome edges ahead for bulk AES symmetric encryption. cryptography wins for asymmetric and large-data (>1KB) due to OpenSSL's optimized backend.

Sources: [pyCryptoBenchmarking](https://github.com/nlitsme/pyCryptoBenchmarking), [Comparison (Boardor)](https://boardor.com/blog/comparison-of-python-encryption-libraries-cryptography-vs-pycryptodome)

---

## 4. Benchmarking Methodology

### 4.1 Standard Metrics

1. **Cycles per byte (c/B or cpb)**: Architecture-independent; the gold standard for comparing implementations on the same CPU family. Table-based C: ~48 cpb, AES-NI: ~1.25 cpb.
2. **Throughput (MB/s or Gbps)**: Practical metric; depends on clock frequency.
3. **Latency per block**: Time to encrypt a single 16-byte block (important for interactive/low-latency scenarios).
4. **Throughput vs message length curve**: Reveals amortization of setup overhead.
5. **Key expansion cost (cycles)**: One-time cost, matters for short-lived keys.

### 4.2 Measurement Best Practices

From Intel, academic literature, and benchmark tool documentation:
- **Disable Turbo Boost** for stable cycle counts
- **Run in cache**: Timings should be independent of memory speed
- **Separate key schedule** from encryption measurement (key setup is one-time cost)
- **Warm up**: 1 million iterations before timing (per [Golang benchmark methodology](https://medium.com/@gerritjvv/aes-golang-encryption-performance-benchmarks-updated-bcfa3555165b))
- **Multiple runs**: 10 runs x 1 million iterations; report minimum (shortest) time
- **Use gem5 CPU simulator** for fully deterministic, reproducible evaluation (per [PIE benchmark](https://openreview.net/pdf?id=ix7rLVHXyY))
- **Control for AES-NI**: Test both with and without (`OPENSSL_ia32cap="~0x200000200000000"`)
- **Use `RDTSC`/`RDTSCP`** for x86 cycle counting, or `clock_gettime(CLOCK_MONOTONIC)` for wall clock
- **Report median**, not mean (avoids outlier skew from OS interrupts)
- **Test multiple message sizes**: 16B (single block), 1KB, 64KB, 1MB

### 4.3 Existing Benchmark Tools

| Tool | Language | What It Measures | Output |
|---|---|---|---|
| [aesbench](https://github.com/lelegard/aesbench) | Python + OpenSSL | Bitrate, bits/cycle across ECB/CBC/XTS/GCM on 128/256 keys | RESULTS.txt with CPU rankings |
| `openssl speed` | CLI | Throughput at various block sizes | KB/s per block size |
| [ctiming](https://github.com/hadipourh/ctiming) | C | CPU clock cycles per operation | Cycles/byte |
| [pyCryptoBenchmarking](https://github.com/nlitsme/pyCryptoBenchmarking) | Python | PyCrypto vs cryptography throughput | Comparative tables |
| gem5 simulator | C++ | Deterministic cycle-accurate simulation | Exact cycle counts |
| [AES-NI comparison](https://github.com/kasbekarameya/AES-NI-Encryption) | C | AES-NI vs software AES perf | Throughput comparison |

### 4.4 Recommended Approach for This Project

1. **Primary metric**: Cycles/byte measured via `rdtsc` or `perf stat`
2. **Secondary metric**: Wall-clock throughput (MB/s) for practical comparison
3. **Baseline**: `openssl speed -evp aes-128-cbc` and `openssl speed -evp aes-128-gcm`
4. **Target implementations**: Start with tiny-AES-c (most room for optimization)
5. **Automation**: Wrap benchmarks in Python with statistical analysis (mean, stddev, min, median, p50, p99)
6. **Regression detection**: Compare each optimization variant against baseline; reject if <1% improvement

---

## 5. Multi-Agent Systems for Code Optimization

### 5.1 ACCLAIM: Compiler-LLM Cooperation (Amazon Science, April 2025)

**Most directly relevant system.** Architecture:

- **Guiding Agent**: Orchestrates optimization across abstraction levels; uses reasoning to decide which optimization type to apply
- **Level-Specific Agents**: Three agents operating at C source, LLVM IR, and x86 assembly levels. Each uses LLM-based rewriting with identical agent design but level-specific prompts — generalizable to additional abstraction levels
- **Testing Agent**: Generates test cases, provides both correctness AND performance feedback
- **Compiler Tools**: Individual LLVM optimization passes exposed as agent tools

Key findings:
- Up to **1.25x speedup** over `clang -O3`
- Performance improves with higher compute budget
- **Iterative refinement outperforms parallel sampling** (important design decision)
- Resources better devoted to iterating on one solution than trying many in parallel

Implementation: Built on AWS Strands Framework using Claude 3.7 Sonnet via Amazon Bedrock. Each agent run limited to 1 hour. Evaluated on Project CodeNet C programs.

- [Paper](https://arxiv.org/abs/2604.04238)
- [GitHub](https://github.com/amazon-science/acclaim)

### 5.2 PIE Benchmark (Performance-Improving Edits)

The primary benchmark for LLM-based code optimization. ~35,000 C++ code editing pairs from competitive programming (IBM CodeNet). Each pair: slow version → fast version by the same programmer.

Three strategies for adapting LLMs:
1. **Retrieval-based prompting**: Find similar optimization examples
2. **Performance-conditioning**: Condition generation on target performance
3. **Self-play**: LLM generates its own training data by optimizing code iteratively

Best results: GPT-3.5 with self-play achieved **6.86x average speedup** on **87.63% of programs**. Evaluation uses gem5 CPU simulator for deterministic measurement.

- [Paper](https://openreview.net/pdf?id=ix7rLVHXyY)

### 5.3 Self-Organized Agents (SoA)

Multi-agent framework where agents automatically multiply based on problem complexity. Each agent manages a constant code volume regardless of total project size. Achieved **5% improvement in Pass@1** over single-agent baselines.

- [GitHub](https://github.com/tsukushiAI/self-organized-agent)
- [Paper](https://arxiv.org/abs/2404.02183)

### 5.4 POLO (IJCAI 2025)

Project-level code optimization with multi-agent, multi-round interactions. Uses GPT-4o as the default LLM. Decision Agent evaluates optimization effectiveness based on program execution feedback. Specific C++ optimizations include preallocating containers (`reserve`), inlining functions, reducing call overhead.

- [Paper](https://www.ijcai.org/proceedings/2025/0814.pdf)

### 5.5 LessonL: Multi-Agent Code Optimization

Uses multiple LLMs because no single LLM performs best on all problems. "Lessons" are optimization strategies: common pitfalls, performance feedback from profilers, applicable patterns. Performance improves through combined use of multiple strategies step by step.

- [Paper](https://arxiv.org/pdf/2505.23946)

### 5.6 MARCO (Multi-Agent Reactive Code Optimizer)

Specialized for HPC code optimization with adaptive feedback. Achieved **14.6% average runtime reduction** compared to Claude 3.5 Sonnet single-agent baseline.

### 5.7 Artemis: Evolutionary Agent Optimization

Treats agents as black boxes, applies semantic genetic operators (LLM-based mutations/crossovers), multi-stage evaluation progressing from cheap to expensive measurements. Improved agent performance by **9.3-13.6%**.

- [Paper](https://arxiv.org/pdf/2512.09108)

### 5.8 LLM Optimizers for Parallel Programs

Automates mapper development for HPC with an Agent-System Interface and Domain-Specific Language (DSL) to abstract low-level complexity. Addresses the barrier of manual tuning for domain scientists without systems expertise.

- [Paper](https://arxiv.org/abs/2410.15625)

### 5.9 Architecture Patterns Summary

| Pattern | Example | Key Idea | Relevance |
|---|---|---|---|
| Multi-level abstraction | ACCLAIM | Agents at source/IR/assembly levels | HIGH — AES has source/compiler/intrinsics levels |
| Specialization by role | MARCO | Profiler, optimizer, validator agents | HIGH — directly applicable |
| Evolutionary/search | Artemis | Population of agent configs, selection | MEDIUM — useful for hyperparameter tuning |
| Self-organized scaling | SoA | Dynamic agent count based on complexity | LOW — AES is small enough for fixed agents |
| Iterative refinement | POLO, ACCLAIM | Multi-round optimization with feedback | HIGH — proven more effective than parallel sampling |
| Compiler cooperation | ACCLAIM | LLM creativity + compiler correctness | HIGH — compiler flags matter for AES |
| Multi-LLM ensemble | LessonL | Different LLMs for different optimization types | MEDIUM — worth exploring for diverse strategies |

---

## 6. Recommended Architecture for the Multi-Agent System

### 6.1 Agent Roles

Based on the research (especially ACCLAIM and MARCO):

1. **Profiler Agent**: Runs benchmarks, identifies bottlenecks (hottest loops, cache misses, branch mispredictions). Uses `perf stat`, `valgrind --tool=cachegrind`, or cycle-counting instrumentation.

2. **Analyzer Agent**: Reads AES source code + profiling output, identifies optimization opportunities (e.g., "SubBytes uses byte-by-byte lookup — could use T-tables", "no SIMD usage detected", "round loop not unrolled").

3. **Optimizer Agent**: Generates optimized code variants. Strategies include:
   - T-table substitution
   - Loop unrolling
   - SIMD/intrinsics insertion
   - Memory layout optimization (cache-line alignment)
   - Compiler flag tuning (`-march=native`, `-O2` vs `-O3`, `-fno-tree-vectorize`)

4. **Validator Agent**: Compiles and tests each optimization against NIST SP 800-38A test vectors. **Hard gate** — rejects any variant producing incorrect output.

5. **Benchmarker Agent**: Measures each valid variant's performance (cycles/byte, throughput). Compares against baseline with statistical significance testing.

6. **Orchestrator Agent**: Manages the optimization loop. Decides which optimizations to try next based on profiling data and previous results. Detects convergence (diminishing returns) and terminates.

### 6.2 Optimization Loop

```
Baseline Code (tiny-AES-c)
    |
    v
[Profiler] --> bottleneck report (hottest function, cache behavior)
    |
    v
[Analyzer] --> optimization hypotheses (ranked by expected impact)
    |
    v
[Optimizer] --> candidate variants (N code versions)
    |
    v
[Validator] --> correct variants only (M <= N, NIST test vectors)
    |
    v
[Benchmarker] --> ranked variants by performance (cpb, throughput)
    |
    v
[Orchestrator] --> accept best variant as new baseline, repeat or terminate
```

### 6.3 Key Design Decisions

- **Target language for AES**: C (not Python). Python is ~30-300x slower; optimization there is not meaningful.
- **Orchestration language**: Python (for agent coordination, benchmarking scripts, results analysis)
- **LLM for agents**: Claude (Sonnet for speed in optimization loops, Opus for complex analysis)
- **Compilation**: `gcc` or `clang` with controlled optimization flags (`-O0` baseline, `-O2`/`-O3` for comparison)
- **Correctness oracle**: NIST SP 800-38A test vectors (mandatory pass for every variant)
- **Iterative refinement over parallel sampling**: Per ACCLAIM's finding, invest compute in iterating on one solution rather than trying many independently

---

## 7. Recommended Tech Stack

| Component | Recommendation | Rationale |
|---|---|---|
| Agent framework | Python + Anthropic SDK | Simpler than Strands for MVP; Claude excels at C code |
| Target AES code | C (start with [tiny-AES-c](https://github.com/kokke/tiny-AES-c)) | Most optimization headroom; public domain; ~500 lines |
| Benchmarking | Custom C harness + `rdtsc` / [ctiming](https://github.com/hadipourh/ctiming) | Cycle-accurate measurement |
| Baseline comparison | `openssl speed -evp` | Industry standard reference point |
| Test vectors | NIST SP 800-38A | Official AES validation |
| Build system | CMake or Makefile | Standard C toolchain |
| Compiler | GCC/Clang with `-O2 -march=native` | Auto-vectorization, AES-NI intrinsic support |
| Results storage | JSON + SQLite | Track optimization history across cycles |
| Visualization | matplotlib or plotly | Performance regression charts, cpb over iterations |
| Python deps | `anthropic`, `pycryptodome` (for reference), `subprocess` | Agent calls, Python-side crypto comparison, C compilation |

### Why tiny-AES-c as baseline?

- Intentionally unoptimized — pure table-based, no SIMD, no HW instructions
- ~48 cpb vs ~1.3 cpb for AES-NI gives a **37x optimization ceiling**
- Clean, readable code (~500 lines) — tractable for LLM agents
- Verified against NIST test vectors (correctness baseline exists)
- Supports ECB, CBC, CTR — enough modes for mode-specific optimizations
- Public domain — no licensing concerns

---

## 8. MVP Scope Recommendation

### Phase 1: Foundation (MVP)
1. Fork/vendor [tiny-AES-c](https://github.com/kokke/tiny-AES-c) as the mutable AES implementation
2. Build a benchmark harness measuring cpb for AES-128-CTR (parallelizable mode)
3. Add NIST SP 800-38A test vector verification
4. Implement 4 core agents: Profiler, Analyzer, Optimizer, Validator
5. Run a single optimization cycle: profile → analyze → optimize → validate → benchmark
6. **Target**: >20% reduction in cycles/byte on AES-128-CTR vs unmodified tiny-AES-c

### Phase 2: Multi-Round Optimization
1. Implement Orchestrator for iterative optimization loops
2. Add hypothesis ranking and multi-hypothesis exploration
3. Track optimization history in JSON (each cycle: hypothesis, code diff, cpb before/after, pass/fail)
4. Support multiple modes (ECB, CBC, CTR)
5. Implement regression detection (reject optimizations <1% improvement)

### Phase 3: Advanced Optimizations
1. AES-NI detection and intrinsic insertion as an optimization path
2. T-table transformation (SubBytes + MixColumns fusion)
3. Bitslicing implementation for constant-time + high throughput
4. Compiler flag exploration (`-O0` through `-O3`, `-march=native`, LTO)
5. Multi-level optimization (source C + compiler flags + assembly review)

### Phase 4: Stretch Goals
1. GCM mode support (authenticated encryption)
2. Cross-platform benchmarking (x86 vs ARM via cross-compilation)
3. Agent self-improvement (learn from successful/failed optimizations, build a "lesson" library)
4. Evolutionary search over optimization combinations (Artemis-style)

### What "success" looks like for MVP
- The system automatically identifies "the S-box lookup is the hotspot"
- It proposes a concrete optimization (e.g., "unroll the round loop" or "precompute T-tables")
- It implements the change in C code
- It verifies correctness against NIST vectors
- It measures and reports the cpb improvement with statistical confidence

---

## 9. Pitfalls to Avoid

### 9.1 Correctness (Critical)
- **Every optimization MUST pass NIST test vectors** — a fast but wrong AES is useless and dangerous
- The Validator agent is the most important agent; it should be a hard gate, not advisory
- Per [Cryptonite paper](https://arxiv.org/html/2505.14657): "correctness is paramount... cryptographic workloads require provably correct transformations that are bit-accurate"

### 9.2 Side-Channel Safety
- T-table optimizations improve speed but introduce cache-timing vulnerabilities (table indices depend on key material)
- Bitslicing and AES-NI are constant-time; T-tables and conditional branches are not
- DPA attacks can break even bitsliced implementations (needs masking for full protection)
- Document the trade-off: this is a performance optimization project, not a side-channel hardening project
- **Never label output as "production-ready crypto"**

### 9.3 Benchmarking Traps
- **Compiler auto-optimization**: GCC `-O3` may optimize away dead code or auto-vectorize, hiding the actual algorithmic improvement. Use `-O0` for isolating algorithmic changes, `-O2`/`-O3` for realistic performance.
- **CPU frequency scaling**: Turbo Boost and thermal throttling cause inconsistent results. Pin CPU frequency or use cpb (frequency-independent).
- **Cold cache effects**: First iteration is always slower; warm up before measuring.
- **Message size sensitivity**: Some optimizations only help for large messages (bitslicing) while others help for small ones (key caching). Test multiple sizes.
- **Measuring the wrong thing**: Don't measure key schedule time when optimizing encryption throughput. Don't measure Python overhead when the target is C.

### 9.4 LLM Agent Limitations
- **Hallucinated optimizations**: LLMs may suggest code that looks optimized but isn't — or introduces subtle bugs. The Validator is critical.
- **Assembly generation**: LLMs are weak at generating correct x86 assembly or intrinsics. Start with C-level optimizations; add assembly only in Phase 3+.
- **Diminishing returns**: After the first 2-3 optimization passes, gains shrink rapidly. The Orchestrator should detect convergence and stop.
- **Context window limits**: Large C files may exceed context. tiny-AES-c at ~500 lines is tractable; OpenSSL is not.

### 9.5 Scope Creep
- **Don't optimize OpenSSL**: Already highly optimized by world-class engineers. Focus on simpler implementations where agents demonstrate value.
- **Don't build a general compiler**: Keep the system focused on AES, not arbitrary code optimization.
- **Don't chase hardware-specific results first**: Start with portable C optimizations. AES-NI and NEON are later phases.

### 9.6 Python Performance Red Herring
- Optimizing AES in pure Python is pointless for real-world impact (pyaes: ~1500 cpb vs C: ~18 cpb)
- The agents should optimize C code, not Python code
- The orchestration layer (Python) does not need to be fast — it runs once per optimization cycle

---

## 10. References

### AES Optimization Research
- [Enhanced AES with Chaotic S-Box on FPGA (Springer, 2026)](https://link.springer.com/article/10.1007/s10791-026-10032-0)
- [Compact Low-Latency First-Order AES (ePrint 2026/161)](https://eprint.iacr.org/2026/161)
- [Hybrid CPU-GPU AES Workflow (MDPI 2025)](https://www.mdpi.com/2076-3417/15/7/3863)
- [Intel AES-NI White Paper](https://www.intel.com/content/dam/develop/public/us/en/documents/10tb-24-breakthrough-aes-performance-with-intel-aes-new-instructions-final-secure.pdf)
- [AES-NI SSL Performance Study (Calomel.org)](https://calomel.org/aesni_ssl_performance.html)
- [AES Instruction Set (Wikipedia)](https://en.wikipedia.org/wiki/AES_instruction_set)
- [Kasper & Schwabe: Faster Timing-Attack Resistant AES-GCM (CHES 2009)](https://cryptojedi.org/papers/aesbs-20090616.pdf)
- [Fast Software AES Encryption (FSE 2010)](https://www.iacr.org/archive/fse2010/61470076/61470076.pdf)
- [GPU AES Optimization (ePrint 2021/646)](https://eprint.iacr.org/2021/646.pdf)
- [Panoramic AES Survey (Springer 2025)](https://link.springer.com/article/10.1007/s10207-025-01116-x)
- [Bitslicing, An Introduction (Tim Taubert)](https://timtaubert.de/blog/2018/08/bitslicing-an-introduction/)
- [NIST AES Benchmarking on ASICs](https://csrc.nist.gov/CSRC/media/Events/lightweight-cryptography-workshop-2019/documents/papers/benchmarking-and-optimizing-aes-for-lwc-on-asics-lwc2019.pdf)

### AES Implementations
- [tiny-AES-c (GitHub)](https://github.com/kokke/tiny-AES-c)
- [micro-AES (GitHub)](https://github.com/polfosol/micro-AES)
- [OpenSSL aes_core.c](https://github.com/openssl/openssl/blob/master/crypto/aes/aes_core.c)
- [AES-Optimization T-tables (GitHub)](https://github.com/pjok1122/AES-Optimization)
- [BearSSL Speed Benchmarks](https://www.bearssl.org/speed.html)
- [AES-NI vs Software Comparison (GitHub)](https://github.com/kasbekarameya/AES-NI-Encryption)

### Benchmarking Tools
- [aesbench (GitHub)](https://github.com/lelegard/aesbench)
- [ctiming (GitHub)](https://github.com/hadipourh/ctiming)
- [pyCryptoBenchmarking (GitHub)](https://github.com/nlitsme/pyCryptoBenchmarking)
- [OpenSSL speed documentation](https://docs.openssl.org/3.1/man1/openssl-speed/)
- [AES Golang Benchmarks (Medium)](https://medium.com/@gerritjvv/aes-golang-encryption-performance-benchmarks-updated-bcfa3555165b)

### Multi-Agent Code Optimization Systems
- [ACCLAIM: Compiler-LLM Cooperation (arXiv 2604.04238)](https://arxiv.org/abs/2604.04238) / [GitHub](https://github.com/amazon-science/acclaim)
- [PIE: Performance-Improving Edits (OpenReview)](https://openreview.net/pdf?id=ix7rLVHXyY)
- [Self-Organized Agents (arXiv 2404.02183)](https://arxiv.org/abs/2404.02183) / [GitHub](https://github.com/tsukushiAI/self-organized-agent)
- [POLO: Project-Level Code Optimization (IJCAI 2025)](https://www.ijcai.org/proceedings/2025/0814.pdf)
- [LessonL: Multi-Agent Code Optimization (arXiv 2505.23946)](https://arxiv.org/pdf/2505.23946)
- [Artemis: Evolutionary Agent Optimization (arXiv 2512.09108)](https://arxiv.org/pdf/2512.09108)
- [FasterPy: LLM Code Efficiency Optimization (arXiv 2512.22827)](https://www.arxiv.org/pdf/2512.22827)
- [LLM Multi-Agent Systems for SE Survey (ACM TOSEM)](https://dl.acm.org/doi/10.1145/3712003)
- [LLM Optimizers for Parallel Programs (arXiv 2410.15625)](https://arxiv.org/abs/2410.15625)

### Python Crypto Libraries
- [PyCryptodome Documentation](https://pycryptodome.readthedocs.io/en/latest/src/cipher/aes.html)
- [Python Crypto Benchmarking (GitHub)](https://github.com/nlitsme/pyCryptoBenchmarking)
- [PyCryptodome vs cryptography Comparison (Boardor)](https://boardor.com/blog/comparison-of-python-encryption-libraries-cryptography-vs-pycryptodome)

### Recent AES Research (2025-2026)
- [Hybrid ECC-AES Cloud Framework (PMC 2025)](https://pmc.ncbi.nlm.nih.gov/articles/PMC12373869/)
- [Low Power IoT AES-RSA (Nature 2025)](https://www.nature.com/articles/s41598-025-98905-0)
- [Flexible AES on FPGA (MDPI Cryptography 2025)](https://www.mdpi.com/2410-387X/9/4/78)
- [Red Hat Encryption Traffic Speed Factors](https://access.redhat.com/solutions/7029269)

---

## 11. FPGA HLS Research (Follow-Up — User Pivot)

The user wants to target FPGA through HLS (High-Level Synthesis) instead of CPU optimization.

### 11.1 HLS Tools Landscape

| Tool | Vendor | License | Best For |
|---|---|---|---|
| **Vitis HLS** (AMD/Xilinx) | AMD | Free (with registration) | Most mature, largest ecosystem, has AES library |
| Intel HLS Compiler | Intel | Free (with Quartus) | Intel FPGA targets |
| Catapult HLS | Siemens | Commercial | ASIC/FPGA, high quality |
| Bambu HLS | Open source | GPLv3 | Research, no vendor lock-in |
| LegUp | Open source | Academic | Research |

**Recommendation: Vitis HLS** — most mature, has official AES implementation, Docker support, can run CSIM/CSYNTH/COSIM without hardware.

### 11.2 Xilinx Vitis Security Library — Existing AES HLS

Repository: https://github.com/Xilinx/Vitis_Libraries/tree/master/security
- AES implementation: `security/L1/include/xf_security/aes.hpp`
- Supports AES-128/192/256 operating on `ap_uint<128>` data blocks
- Build flow: Makefile with CSIM→CSYNTH→COSIM→VIVADO_SYN→VIVADO_IMPL
- License: Apache 2.0
- Benchmarks: AES-256-CBC encrypt with 4 kernels × 12 PUs on U250

### 11.3 AES FPGA Performance (State of Art)

| Architecture | Throughput | Latency | Platform |
|---|---|---|---|
| Iterative/Serial | 57 Mbps – 2.34 Gbps | 13–280 cycles | Various |
| Single pipeline | 12.8 – 79.7 Gbps | 10–12 cycles | Various |
| Sub-pipelined/Fully unrolled | 66 – 108 Gbps | ~1 cycle II | Virtex-7 |
| Multi-core (UltraScale+) | 200 – 742 Gbps | — | Kintex US+ |

Key insight: An unoptimized HLS AES (no pragmas) typically achieves ~1-5 Gbps iterative. With full pipelining pragmas it can reach 10+ Gbps. The optimization space is HLS pragma insertion and code restructuring.

### 11.4 HLS Optimization Techniques for AES

- `#pragma HLS PIPELINE II=1` — process one block per clock cycle
- `#pragma HLS UNROLL` — unroll AES round loops (10 rounds for AES-128)
- `#pragma HLS ARRAY_PARTITION` — partition S-box lookup tables for parallel access
- `#pragma HLS DATAFLOW` — overlap encryption stages as a pipeline
- `#pragma HLS INTERFACE` — configure input/output ports (AXI-Stream, etc.)
- `#pragma HLS INLINE` — inline SubBytes/MixColumns/ShiftRows functions
- Loop merging, function merging, memory architecture selection

### 11.5 LLM-Assisted HLS Optimization (Key Papers)

1. **LIFT** (April 2025, arXiv:2504.21187): LLM + GNN fine-tuning for HLS pragma insertion. 3.52x speedup over AutoDSE, 2.16x over HARP, 66x over GPT-4o.
2. **TimelyHLS** (IEEE COINS 2025): LLM-based timing-aware HLS optimization. Up to 4x speedup on Artix-7. Uses Vitis HLS compiler logs as feedback.
3. **Agent Factories for HLS** (March 2026): General-purpose coding agents for HLS optimization. Explores how far agents can go without HLS-specific training.
4. **HLStrans Dataset** (2025): 137 programs × 23K labeled HLS design variants for training.
5. **Automatic Pragma Insertion (FPGA'25)**: Non-linear programming approach for optimal pragma placement.

### 11.6 Running Without Hardware

Vitis HLS supports fully software-based simulation:
- **CSIM**: C simulation (pure software, fast)
- **CSYNTH**: C synthesis to RTL (generates Verilog/VHDL + reports)
- **COSIM**: Co-simulation (RTL + testbench)
- No FPGA board needed for any of these steps
- Docker: https://github.com/KastnerRG/vitis_docker (requires ~300GB)
- Vitis HLS is Linux-only (not macOS natively)

### 11.7 Key Metrics for HLS AES Optimization

1. **Throughput (Gbps)**: Primary metric. 128 bits × frequency / latency_cycles
2. **Latency (clock cycles)**: Cycles to process one 128-bit block
3. **Initiation Interval (II)**: Cycles between accepting new inputs (II=1 is ideal)
4. **Resource Utilization**: LUTs, FFs, BRAMs, DSPs consumed
5. **Frequency (MHz)**: Maximum achievable clock frequency after synthesis
6. **Throughput/Slice**: Efficiency metric (Mbps per LUT or slice)

### 11.8 Recommended MVP Approach

- Start with a simple AES-128 ECB C implementation (no pragmas)
- Use Vitis HLS for CSIM (correctness) and CSYNTH (performance reports)
- Agents read synthesis reports and insert/modify pragmas
- Measure improvement via CSYNTH report metrics (latency, II, resources, frequency)
- Target: reduce latency from ~130 cycles (iterative) to ~11 cycles (pipelined), increase throughput from ~1 Gbps to ~10+ Gbps
- No hardware needed — synthesis reports are the ground truth
