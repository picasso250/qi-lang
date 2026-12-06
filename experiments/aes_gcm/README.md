# Independent Qi AES-128-GCM experiment (NOT FOR PRODUCTION)

Goal: implement the full AES-128-GCM authenticated encryption algorithm from public NIST FIPS 197 / SP 800-38D, without translating or reading the Go implementation. Then, only after the implementation passes reference tests, use Go's **public** `crypto/aes` and `crypto/cipher` APIs as a correctness and performance competitor.

Components:
- `core/aes.qi`: independent AES-128 key expansion, pure-Qi AES encryption, and a short x86-64 AES-NI round loop in `core/aesni_block.asm`.
- `core/gcm.qi`: independent CTR + GHASH + authentication; 96-bit nonces, 128-bit tags; `core/clmul_product.asm` uses 4 independent PCLMULQDQ products. `aes` and `pclmul` are **separately** CPU-feature-guarded. SSSE3 is not required by this implementation: there is no `pshufb` instruction.
- `verify/main.qi`: FIPS 197 single-block and NIST GCM vectors, with both pure Qi and hardware mode, plus ciphertext/AAD/tag tampering tests.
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

| Payload | Qi AES-NI + PCLMUL | Go stdlib AES-GCM | Qi / Go throughput |
| --- | ---: | ---: | ---: |
| 1 KiB | 16.2 MiB/s | 2,563 MiB/s | 0.0063× |
| 16 KiB | 16.2 MiB/s | 3,273 MiB/s | 0.0049× |
| 1 MiB | 11.9 MiB/s | 3,545 MiB/s | 0.0033× |

These numbers describe the **entire Seal implementation**, not AES-NI instruction throughput. The Qi implementation has heavy per-block list allocations and byte conversions, and has not yet fused AES-CTR and GHASH into a bulk assembly path. This experiment did **not** approach Go's performance; there is no claim of parity. Benchmarking repeats a nonce with *identical input* for reproducibility; never copy that practice into a deployed system.

## Security limitations

**Do not use this code to protect real data or as a TLS implementation.** It is a research and compiler verification artifact, not audited cryptography. The key expansion and pure-Qi AES use secret-indexed S-box lookups, which may leak through cache timing. Constant-time properties have not been proven for generated code. The 16-byte tag comparison accumulates XOR differences and returns plaintext only on a valid tag, but this is not an independent side-channel audit. The API does not generate or track unique nonces, clear key material, cap per-key usage, or guarantee pointer/GC lifetimes for all future runtime versions. Callers must never repeat a (key, nonce) pair for different plaintexts/AAD. Production applications should use independently reviewed TLS/AEAD libraries.

References: NIST FIPS 197, NIST SP 800-38D, and Intel instruction-set specifications. Go source code was not used as an implementation reference. The CPU assembler enhancements add `aesenc`, `aesenclast`, `pxor`, `pclmulqdq` and feature guards `requires("aes")` / `requires("pclmul")`; Stage 1 remains frozen. Full standard compiler regression and Stage 2 self-hosting fixed-point were checked separately.
