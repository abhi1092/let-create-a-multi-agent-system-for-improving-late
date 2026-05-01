---
tags:
  - factory
  - research
  - aes-hls-agent
  - nist
  - test-vectors
  - aes
title: "NIST SP 800-38A AES-128 ECB Test Vectors"
date: 2026-05-01
source: factory-archivist
---

# NIST SP 800-38A AES-128 ECB Test Vectors

## Summary

Official NIST test vectors for AES-128 ECB mode from SP 800-38A Section F.1.1 (Encrypt) and F.1.2 (Decrypt), plus FIPS 197 Appendix B. These are the gold standard for correctness validation in CSIM.

## ECB-AES128.Encrypt (Section F.1.1)

**Key:** `2B7E151628AED2A6ABF7158809CF4F3C`

| Block | Plaintext | Ciphertext |
|-------|-----------|------------|
| #1 | `6BC1BEE22E409F96E93D7E117393172A` | `3AD77BB40D7A3660A89ECAF32466EF97` |
| #2 | `AE2D8A571E03AC9C9EB76FAC45AF8E51` | `F5D3D58503B9699DE785895A96FDBAAF` |
| #3 | `30C81C46A35CE411E5FBC1191A0A52EF` | `43B1CD7F598ECE23881B00E3ED030688` |
| #4 | `F69F2445DF4F9B17AD2B417BE66C3710` | `7B0C785E27E8AD3F8223207104725DD4` |

## FIPS 197 Appendix B

| Plaintext | Key | Ciphertext |
|-----------|-----|------------|
| `3243F6A8885A308D313198A2E0370734` | `2B7E151628AED2A6ABF7158809CF4F3C` | `3925841D02DC09FBDC118597196A0B32` |

## C++ Format

Ready-to-use `tb_test_vectors.h` with `ap_uint<128>` hex initialization for 4 NIST vectors plus FIPS 197. Uses `ap_uint<128>("hex_string", 16)` constructor.

## Links

- [[aes-hls-agent]]
- Research file: `.factory/strategy/research-impl.md` Section 6
