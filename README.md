# Qi (契)

> **契（契约与静态护栏）· 器（全自动 AI 时代的原生利器）**

An AI-first, explicit, zero-dependency, self-hosting native x86-64 programming language and compiler targeting **Windows (PE32+)** and **Linux (static zero-libc ELF64)**, with a portable conservative Mark-and-Sweep GC, built-in assembler, formatter, test runner, and doc extractor in a single native binary around 1 MiB.

No GCC, no LLVM, no NASM, no MSVC, no libc.

**Website & Docs:** [qi-lang.pages.dev](https://qi-lang.pages.dev/) · [Standard Library Reference](https://qi-lang.pages.dev/stdlib.html) · [AI Quick Spec](https://qi-lang.pages.dev/AI_SPEC.md)

---

## What has been built with it

Six independent experiments, each archived with its exact inputs, metrics and
acceptance results under [`experiments/`](experiments/README.md). Every one
keeps its failures.

| Experiment | Result |
| --- | --- |
| [SM89 GPU assembler](experiments/gpu_sm89/README.md) | Pure Qi parses NVIDIA SM89 SASS text, encodes the machine code, assembles an ELF64 CUBIN in memory and runs it through the driver. No PTX, NVCC, LLVM or external assembler involved. |
| [Win32 callbacks + GDI](experiments/qi_win32_callback/README.md) | Windows calls a Qi `WndProc` through `ptr(...)`; GDI draws an ellipse that `GetPixel` verifies. No C DLL, C# helper or GUI framework. |
| [Native ETW consumer](experiments/lazyguard_etw/README.md) | Read-only process lifecycle events via `OpenTraceW`/`ProcessTrace` using Qi function pointers. |
| [AES-128-GCM](experiments/aes_gcm/README.md) | Implemented from the NIST spec without reading Go's. One allocation fix moved 1 MiB throughput from 234 to 882 MiB/s; still about 24% of Go stdlib. |
| [Agent A/B against Go](experiments/agent-harness/README.md) | Same task, same model: both passed 11/11 preregistered cases; Qi cost 2.0× wall time and 1.6× credits, but passed 4/4 supplemental null/missing-field cases where Go failed 3/4. |
| [GUI in Qi](experiments/ai_quota_gui/README.md) | Windows PE built and synthetic close passed; real click acceptance failed. Recorded as PARTIAL. |

The Python seed bootstrap went from 31.4 s to 9.4 s (3.36×) with byte-identical
output: [report](SEED_OPT_REPORT.md).

These are measurements, not claims. Each links to its raw metrics, acceptance
JSON and stated limitations.

---

## Quick Start

Download the standalone Windows x86-64 ZIP or Linux x86-64 tar.gz from
[GitHub Releases](https://github.com/picasso250/qi-lang/releases).
Extract it and keep the bundled `std/` next to `qi.exe` / `qi`. No Python or
installer is required to use the prebuilt compiler. See the included
`AI_SPEC.md` for the agent quick reference.

To build from source, cold bootstrap requires only **Python 3.10+** (standard library only):

```powershell
python build.py                                           # reuse hash-checked native compiler (cold seed fallback) -> build/qi.exe
python verify.py                                          # prove byte-identical Stage 2 Gen 2 == Gen 3 fixed point
python test.py                                            # run language, compiler & stdlib suites
python test.py --linux-vm                                 # optional: also execute Linux ELF binaries in QEMU

.\build\qi.exe check --error-format=json examples\00_hello_world.qi
.\build\qi.exe test std\crypto\sha256
.\build\qi.exe fmt --check src\fmt.qi
.\build\qi.exe doc std
.\build\qi.exe doc std/net
.\build\qi.exe run examples\00_hello_world.qi
.\build\qi.exe build -o hello.exe examples\00_hello_world.qi
.\build\qi.exe build --target linux -o hello-linux examples\00_hello_world.qi
```

`qi run` uses a temporary executable in the current working directory (which must be writable), forwards arguments after `--`, and returns the child's exit status. It does not use a shell or build cache. Normal completion removes the executable; abrupt termination may leave it behind. Use `qi build` for cross-target output.

For maintainers, `python release.py` builds verified archives and SHA-256
checksums in `build/release/` from a clean Git checkout.

---

## Language At a Glance

- **20 active keywords, zero `null`, zero semicolons**: `fun type enum extern asm test import pub let ret err if else for match break continue defer true false` (contextual words: `as`, `in`, `pre`, `post`, `requires`).
- **Explicit types & containers**: `bool`, `i32`, `i64`, `u8`, `u16`, `u32`, `f32`, `f64`, `str`, `void`; `list[T]` (`push`, `pop`, `truncate`, `extend`), `view[T]` (explicit zero-copy owner-following window), `map[K, V]` (`m[k]: option[V]`, `m[k] = v`, `for k, v in m`), `option[T]`, first-class `fun(A): R` value-capture closures, and explicit Tier-2 monomorphized generics (`type Box[T]`, `fun by[T](...)`).
- **Open `!T` errors + selective recovery**:

```qi
enum FileError {
    NotFound(str)
    PermissionDenied
}

fun load_config(path: str): !str {
    let text = read_text(path)? {
        FileError.NotFound(_) => "{}"
    }
    ret text
}
```

Unmatched error variants propagate automatically; wildcards are disallowed so unknown errors are never silently swallowed.

- **Ergonomic tooling in one binary**:
  - `qi run main.qi -- args...` (compile, execute, return child exit status, remove temporary executable)
  - `qi check` (self-contained typed diagnostics + JSON mode)
  - `qi lint` (advisory exact/near function-clone detector `W1001`/`W1002`; `--exact-only`, JSON mode)
  - `qi test` (native test runner for integration and E2E workflows as well as focused tests; detects early `exit(0)` false-greens)
  - `qi fmt` (lossless canonical formatter; hoists append-only late imports)
  - `qi --help` / `qi <command> --help` (command-specific usage and options)
  - `qi doc` (predeclared identifiers via `qi doc builtin`, standard-library catalog via `qi doc std`, batch public API extractor from target-filtered package sources)
  - `qi fetch` (offline-by-default pinned Git dependency fetcher via `qi.json`)
- **Opt-in features**: `f"Hello {name}"` typed string interpolation, `pre`/`post` runtime contracts, outer-scope `defer { cleanup() }`, and native `asm` functions with startup CPUID dispatch (`requires("sha")` / `requires("avx2")`) and pure-Qi fallback.

---

## Standard Library (`std/`) & Companion Packages (`lib/`)

**Standard Library Convergence:** provide capabilities common to mature standard libraries, reuse familiar names and signatures, and retain a conventional public entry point when offering an improved API. See [design principle 8](DESIGN.md#1-设计宪章north-star).

Shipped under `std/` (resolved automatically next to `qi.exe`; override with `--std-root`):

| Package | Highlights |
| --- | --- |
| `std/fs` | Persistent `File` handles (`open`, `read`, `write`, `seek`, `size`, `truncate`, `sync`, `close`) plus `read_all`, `read_to_string`, `write_all`, `copy`, `create_dir_all`, `create_temp`, `mkdir_temp`, `remove_dir`, `append`, `list_names`, `stat`, `rename`, `remove`, `exists`, `is_dir` |
| `std/path` | Native-target lexical path cleanup, `join`, `dir`, `base`, `ext`, `is_absolute` |
| `std/io` | Synchronous byte streams (`Reader`, `Writer`, `read_into`, `read_exact`, `read_all`, `write_all`, `copy`, memory/file/TCP/stdin adapters) |
| `std/os` | `platform`, `pid`, `args`, `getenv`, `cwd`, `chdir`, `mkdir`, `sleep_ms`, stdin, platform-explicit `capture_argv` / `capture_command_line` |
| `std/gc` | Explicit GC control (`collect`, `set_auto(bool): bool`, `stats`) |
| `std/bytes` | Growable pure-Qi `Buffer` (`append`, `append_byte`, `to_text`, `snapshot`) |
| `std/strings` | Bytewise `compare`, `contains`, `starts_with`, `ends_with`, `find`, `trim`, `split`, `join`, `replace_all`, `repeat`, ASCII case conversion |
| `std/time` | UTC wall-clock `now_ms`, elapsed-time `monotonic_ns`, bounded RFC 3339 `parse_rfc3339` / `format_rfc3339` |
| `std/net` | Blocking IPv4 TCP (`listen`, `connect`, `accept`, `read`, `write_some`, `write_all`, `close`), explicit `resolve_ipv4` |
| `std/net/url` | Raw URL components, IPv6 authority validation, path and query escaping |
| `std/process` | Synchronous `run`, bounded portable `capture`, and pollable child processes (`spawn`, `try_wait`, `kill`, `close`) |
| `std/flag` | Typed CLI flag parser (`.bool`, `.i64`, `.str`, `.parse`, `.parse_or_exit`) |
| `std/random` | Seeded Park-Miller PRNG; deterministic, noncryptographic, unbiased bounded draws |
| `std/math` | Binary64 constants, classification, rounding, abs/min/max and SSE2 sqrt |
| `std/sort` | In-place heapsort `by[T](xs, less)` (`bool` comparator), `i64s`, `strs` |
| `std/encoding/{json,csv,base64}` | RFC 8259 JSON, RFC 4180 CSV, RFC 4648 Base64 (standard/URL-safe, padded/raw) |
| `std/encoding/hex` | Lowercase hex encoding, strict case-insensitive decoding, typed errors |
| `std/encoding/utf8` | Strict Unicode scalar decoding, validation, counting and encoding |
| `std/encoding/binary` | Fixed-width little/big-endian integer reads, writes and appends |
| `std/compress/flate` | Raw DEFLATE, bounded decode (prefix tables + bulk LZ77), fixed Huffman/LZ77 encode |
| `std/compress/gzip` | RFC 1952 gzip members with CRC32/ISIZE checks and bounded decoding |
| `std/archive/zip` | Classic in-memory ZIP, stored/DEFLATE entries, checked headers and bounded unpacking |
| `std/archive/tar` | In-memory POSIX ustar files/directories, bounded unpacking, composable with gzip |
| `std/crypto/rand` | OS CSPRNG: fill existing bytes or allocate random bytes |
| `std/crypto/hmac` | HMAC-SHA256, raw and lowercase hexadecimal digests |
| `std/crypto/sha256` | FIPS 180-4 SHA-256 (native SHA-NI dispatch + pure-Qi fallback) |
| `std/hash/crc32` | Table-accelerated CRC-32/ISO-HDLC |
| `std/ffi` | Explicit `cstr(str)` NUL-terminated buffer boundary for synchronous C/Win32 calls |

Non-`std` packages in `lib/` (experimental or tool-adjacent): `lib/http`, `lib/netpoll`, `lib/coophttp`, `lib/kv`, `lib/win32`, `lib/gdi`, `lib/qi_fetch` (see [`lib/README.md`](lib/README.md)).

---

## Architecture & Repository Layout

Experimental bootstrap: **Python live-source translator (`bootstrap/seed.py`) → native Qi Gen 1 → native Qi Gen 2**. No frozen source copies, prebuilt Qi or external compiler. The seed runs the live Qi compiler code in Python; the released compiler is byte-identical to the old bootstrap output. Daily builds reuse the last hash-checked native Qi, even after source edits; failed warm builds retry Python. `verify.py --cold` and releases require a source-only bootstrap. `verify.py` checks Gen 2 == Gen 3.

| Directory | Contents |
| --- | --- |
| `src/` | Stage 2 self-hosted compiler (`qi.qi`, `lexer.qi`, `parser.qi`, `ast_walk.qi`, `sema_types.qi`, `sema_builtins.qi`, `sema_expr.qi`, `sema.qi`, `mono.qi`, `ir.qi`, `ir_walk.qi`, `dce.qi`, `lint.qi`, `codegen_core.qi`, `codegen_expr.qi`, `codegen.qi`, `asm.qi`, `pe.qi`, `elf.qi`, `fmt.qi`, `diag.qi`, `decimal.qi`, `common.qi`) |
| `runtime/` | Dual-OS assembly runtime (Windows & Linux OS shims, conservative GC, maps, strings, floats, CPUID) |
| `bootstrap/` | Small Python live-compiler translator, source-only seed |
| `std/` & `lib/` | Standard library packages and non-`std` libraries |
| `tests/` | Language, compiler, stdlib, Linux QEMU VM, and metric/benchmark suites |
| `experiments/` | Standalone R&D prototypes (e.g. `gpu_sm89` pure-Qi SM89 CUBIN generator, `ai_quota_gui`, `qi_win32_callback`) |

---

## Documentation Index

- **[`docs/AI_SPEC.md`](docs/AI_SPEC.md)** — Compact coding-agent guide (~60 lines; write first, verify with `qi check`).
- **[`docs/UNSAFE_FFI.md`](docs/UNSAFE_FFI.md)** — Native `asm` & CPUID dispatch, Linux `syscall`, Windows `extern`, `std/ffi`, and `ptr` callbacks.
- **[`docs/stdlib.html`](docs/stdlib.html)** — Self-contained offline standard-library API reference (verified against source by `tests/docs/run.py`).
- **[`docs/showcase.html`](docs/showcase.html)** — Visual project showcase and verified runnable code demos.
- **[`DESIGN.md`](DESIGN.md)** — Language charter, design philosophy, and milestone history.
- **[`std/README.md`](std/README.md)** — Standard library layout, target-specific `*_windows.qi`/`*_linux.qi` rules, and `qi doc`.
- **[`docs/STAGE2.md`](docs/STAGE2.md)**, **[`docs/STRUCTURED_ASM.md`](docs/STRUCTURED_ASM.md)**, **[`docs/STD_BENCH.md`](docs/STD_BENCH.md)** — Stage 2 bootstrap metrics, structured ASM backend parity, and cold-agent stdlib baseline.

## Advisory Clone Lint (`qi lint`)

`qi lint <file.qi | package-directory>` typechecks the program, then reports advisory warnings (`W1001` exact structural clones including renamed locals; `W1002` shared consecutive top-level statement runs, skippable via `--exact-only`). Warnings exit `0`; invalid programs exit nonzero.

## License

MIT — see [`LICENSE`](LICENSE).
