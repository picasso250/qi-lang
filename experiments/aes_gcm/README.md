# Independent Qi AES-128-GCM experiment (NOT FOR PRODUCTION)

Goal: implement the full AES-128-GCM authenticated encryption algorithm from public NIST FIPS 197 / SP 800-38D, without translating or reading the Go implementation. Then, only after the implementation passes reference tests, use Go's **public** `crypto/aes` and `crypto/cipher` APIs as a correctness and performance competitor.

Components:
- `core/aes.qi`: independent AES-128 key expansion, pure-Qi AES encryption, and a short x86-64 AES-NI round loop in `core/aesni_block.asm`. Whole 16-byte blocks are encrypted via one native `core/aesni_ctr_bulk.asm` call; the tail is handled safely in Qi.
- `core/gcm.qi`: independent CTR + GHASH + authentication; 96-bit nonces, 128-bit tags; `core/ghash_bulk.asm` processes full 16-byte blocks in one native call using PCLMULQDQ and SSSE3 byte-bit reversal. Required feature masks are probed once: `requires("aes")` for AES-NI and `requires("aesgcm")` for the combined AES-NI + PCLMULQDQ + SSSE3 bulk GHASH path. If the combination is missing, GHASH safely falls back to pure Qi.
- `verify/main.qi`: FIPS 197 single-block and NIST GCM vectors, with both pure Qi and hardware mode, plus ciphertext/AAD/tag tampering tests. On an AES-GCM-capable host it forcibly masks CPU features (4/12/20/28) to verify both full hardware and mixed hardware/fallback paths.
- `oracle/main.qi`, `go_oracle.go`, `check_oracle.py`: 100 deterministic randomized/boundary cross-checks of the entire ciphertext + tag against Go's public API.
- `bench/main_windows.qi`, `go_bench.go`, `bench_compare.py`: alternating run order, 7 trials, per-implementation calibration, equal payload/AAD/nonce and median throughput; raw durations written to `build/aes-gcm-bench/measurements.json`.

From the repository root (Windows, Qi, Go installed):

```sh
./build/qi.exe build -o build/aes_gcm_verify.exe experiments/aes_gcm/verify
./build/aes_gcm_verify.exe
python experiments/aes_gcm/check_oracle.py
python experiments/aes_gcm/bench_compare.py
```

## Results, Ryzen 5 6600H, Go 1.25.6, 2026-12-06

Seven alternating trials per payload, median throughput. Both implementations
compute identical 128-bit tags for the same 96-bit nonce, key, AAD and input.
All AES/GCM algorithm code in Qi/ASM is independent of Go source.

| Payload | Qi before bulk | Qi after bulk | Go stdlib | Speedup | Qi / Go after |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 KiB | 16.2 MiB/s | 250.9 MiB/s | 2499.0 MiB/s | 15.5x | 10.04% |
| 16 KiB | 16.2 MiB/s | 367.5 MiB/s | 3227.0 MiB/s | 22.8x | 11.39% |
| 1 MiB | 11.9 MiB/s | 199.0 MiB/s | 3714.3 MiB/s | 16.8x | 5.36% |

Raw samples: `measurements_2026-12-06.json` (before) and
`measurements_2026-12-06_bulk.json` (after). The Qi and Go implementations
were measured with separate repetition counts to achieve stable timing; all
reported speeds are throughput (bytes per repetition divided by measured time).
The hot paths are now in bulk ASM, but they still do not fuse AES-CTR and
GHASH in a single interleaved pipeline and do not process multiple blocks
in parallel. **Not parity with Go.** The 1 MiB result is weaker than 16 KiB,
so benchmarks must be interpreted by message size and memory behavior.

Benchmarking repeats a nonce with *identical input* only for a controlled,
reproducible measurement; never copy that practice into deployed systems.

## Security limitations

**Do not use this code to protect real data or as a TLS implementation.** It is a research and compiler verification artifact, not audited cryptography. The key expansion and pure-Qi AES use secret-indexed S-box lookups, which may leak through cache timing. Constant-time properties have not been proven for generated code. The 16-byte tag comparison accumulates XOR differences and returns plaintext only on a valid tag, but this is not an independent side-channel audit. The API does not generate or track unique nonces, clear key material, cap per-key usage, or guarantee pointer/GC lifetimes for all future runtime versions. Callers must never repeat a (key, nonce) pair for different plaintexts/AAD. Production applications should use independently reviewed TLS/AEAD libraries.

References: NIST FIPS 197, NIST SP 800-38D, and Intel instruction-set specifications. Go source code was not used as an implementation reference. The CPU assembler enhancements add native AES, PCLMULQDQ, vector shifts, bitwise SIMD, `bswap r32` and scalar immediate shifts, with feature guards `requires("aes")` / `requires("pclmul")` / `requires("aesgcm")`; Stage 1 remains frozen. Full standard compiler regression and Stage 2 self-hosting fixed-point were checked separately.
