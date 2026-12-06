# Independent Qi AES-128-GCM experiment (NOT FOR PRODUCTION)

Goal: implement the full AES-128-GCM authenticated encryption algorithm from public NIST FIPS 197 / SP 800-38D, without translating or reading the Go implementation. Then, only after the implementation passes reference tests, use Go's **public** `crypto/aes` and `crypto/cipher` APIs as a correctness and performance competitor.

Components:
- `core/aes.qi`: independent AES-128 key expansion, pure-Qi AES encryption, and a short x86-64 AES-NI round loop in `core/aesni_block.asm`. Four counters are encrypted in parallel by each AES round of the native `core/aesni_ctr_bulk.asm` loop (0..3 extra full blocks and any partial tail use a safe fallback).
- `core/gcm.qi`: independent CTR + GHASH + authentication; 96-bit nonces, 128-bit tags; `core/ghash_quad.asm` hashes four independent blocks with precomputed H^4/H^3/H^2/H, XORs their carryless products and performs one finite-field reduction per group. A three-product Karatsuba decomposition handles each 128-bit product. `core/ghash_bulk.asm` handles any remaining 16-byte blocks and padding; both use PCLMULQDQ + SSSE3 bit reversal. Required feature masks are probed once: `requires("aes")` for AES-NI and `requires("aesgcm")` for the combined AES-NI + PCLMULQDQ + SSSE3 bulk GHASH path. If the combination is missing, GHASH safely falls back to pure Qi.
- `verify/main.qi`: FIPS 197 single-block and NIST GCM vectors, with both pure Qi and hardware mode, plus ciphertext/AAD/tag tampering tests. On an AES-GCM-capable host it forcibly masks CPU features (4/12/20/28) to verify both full hardware and mixed hardware/fallback paths.
- `oracle/main.qi`, `go_oracle.go`, `check_oracle.py`: 125 deterministic randomized/boundary cross-checks (including the 63/64/65 and 127/128/129 byte boundaries and AAD longer than four blocks) of the entire ciphertext + tag against Go's public API.
- `bench/main_windows.qi`, `go_bench.go`, `bench_compare.py`: alternating run order, 7 trials, per-implementation calibration, equal payload/AAD/nonce and median throughput; raw durations written to `build/aes-gcm-bench/measurements.json`.

From the repository root (Windows, Qi, Go installed):

```sh
./build/qi.exe build -o build/aes_gcm_verify.exe experiments/aes_gcm/verify
./build/aes_gcm_verify.exe
python experiments/aes_gcm/check_oracle.py
python experiments/aes_gcm/bench_compare.py
```

## Results, Ryzen 5 6600H, Go 1.25.6, 2026-12-06

Seven alternating Qi/Go trials per payload, median throughput (MiB/s).
The Go program calls only the public `crypto/aes`/`crypto/cipher` API; no Go
algorithm or assembly implementation was read or translated. Both programs
hash identical plaintext, AAD, keys and nonces and compare 128-bit tags.

| Payload | Prior Qi bulk | Independent 4-way Qi | Go stdlib | Qi improvement | Qi / Go |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 KiB | 250.9 | **344.1** | 2508.7 | 1.37x | 13.72% |
| 16 KiB | 367.5 | **506.7** | 3391.0 | 1.38x | 14.94% |
| 1 MiB | 199.0 | **234.0** | 3590.9 | 1.18x | 6.52% |

The earlier first version scored only 16.2/16.2/11.9 MiB/s for these sizes;
independent four-way batching is roughly 20-31x faster, depending on size.
Performance is still nowhere close to parity with Go, especially at 1 MiB.
The two default bulk loops are **separate**: one does four-way AES-CTR, the
other four-way GHASH. Their computations are not interleaved together.

A prototype **fusing** the AES and GHASH passes in a single four-block ASM
loop was tested with the same vectors and oracle. It was **slower** than the
separate four-way implementation (about 288.4, 455.6, 221.5 MiB/s at the
three payload sizes before Karatsuba). It was reverted rather than shipped as
an alleged improvement; only its raw benchmark observations were archived.
The prototype source itself was not retained, so that negative comparison is
exploratory and not reproducible from this commit alone.

Reproducible raw samples: `measurements_2026-12-06_bulk.json` (prior),
`measurements_2026-12-06_quad.json` (current), and
`measurements_2026-12-06_fused4.json` (exploratory fusion, source not retained).
Repetition counts were calibrated separately to gather stable per-program
elapsed times; throughput is bytes per repetition divided by time.

Benchmarking repeats a nonce with *identical input* only for controlled,
reproducible measurements; never copy this practice into deployed systems.

## Security limitations

**Do not use this code to protect real data or as a TLS implementation.** It is a research and compiler verification artifact, not audited cryptography. The key expansion and pure-Qi AES use secret-indexed S-box lookups, which may leak through cache timing. Constant-time properties have not been proven for generated code. The 16-byte tag comparison accumulates XOR differences and returns plaintext only on a valid tag, but this is not an independent side-channel audit. The API does not generate or track unique nonces, clear key material, cap per-key usage, or guarantee pointer/GC lifetimes for all future runtime versions. Callers must never repeat a (key, nonce) pair for different plaintexts/AAD. Production applications should use independently reviewed TLS/AEAD libraries.

References: NIST FIPS 197, NIST SP 800-38D, and Intel instruction-set specifications. Go source code was not used as an implementation reference. The CPU assembler enhancements add native AES, PCLMULQDQ, vector shifts, bitwise SIMD, `bswap r32` and scalar immediate shifts, with feature guards `requires("aes")` / `requires("pclmul")` / `requires("aesgcm")`; Stage 1 remains frozen. Full standard compiler regression and Stage 2 self-hosting fixed-point were checked separately.
