# Qi (契)

> **契（契约与静态护栏）· 器（全自动 AI 时代的原生利器）**

An AI-first, explicit, zero-dependency, self-hosting native x86-64 programming language and compiler targeting **Windows (PE32+)** and **Linux (static zero-libc ELF64)**, with a portable conservative Mark-and-Sweep GC, built-in assembler, formatter, test runner, and doc extractor in a single native binary under 1 MiB.

No GCC, no LLVM, no NASM, no MSVC, no libc.

---

## Quick Start

Download the standalone Windows x86-64 ZIP or Linux x86-64 tar.gz from
[GitHub Releases](https://github.com/picasso250/qi-lang/releases).
Extract it and keep the bundled `std/` next to `qi.exe` / `qi`. No Python or
installer is required to use the prebuilt compiler. See the included
`AI_SPEC.md` for the agent quick reference.

To build from source, cold bootstrap requires only **Python 3.10+** (standard library only):

```powershell
python build.py                                           # reuse frozen compiler chain -> build/qi.exe
python verify.py                                          # prove byte-identical Stage 2 Gen 2 == Gen 3 fixed point
python test.py                                            # run language, compiler & stdlib suites
python test.py --linux-vm                                 # optional: also execute Linux ELF binaries in QEMU

.\build\qi.exe check --error-format=json examples\00_hello_world.qi
.\build\qi.exe test std\hash\sha256
.\build\qi.exe fmt --check src\fmt.qi
.\build\qi.exe doc std\net
.\build\qi.exe build -o hello.exe examples\00_hello_world.qi
.\build\qi.exe build --target linux -o hello-linux examples\00_hello_world.qi
```

For maintainers, `python release.py` builds verified archives and SHA-256
checksums in `build/release/` from a clean Git checkout.

---

## Language At a Glance

- **19 active keywords, zero `null`, zero semicolons**: `fun type enum extern asm test import pub let ret if else for match break continue defer true false` (contextual words: `as`, `in`, `pre`, `post`, `requires`, `err`).
- **Explicit types & containers**: `bool`, `i64`, `u8`, `f32`, `f64`, `str`, `void`; `list[T]`, `view[T]`, `map[K, V]` (with `m[k]: option[V]`, `m[k] = v`, `for k, v in m`), `option[T]`, `result[T, E]`, first-class `fun(A): R` value-capture closures, and explicit Tier-2 monomorphized generics (`type Box[T]`, `fun sort_generic[T](...)`).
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
  - `qi check` (self-contained typed diagnostics + JSON mode)
  - `qi test` (native test runner that detects early `exit(0)` false-greens)
  - `qi fmt` (lossless canonical formatter; hoists append-only late imports)
  - `qi doc` (public API extractor from target-filtered package sources)
  - `qi fetch` (offline-by-default pinned Git dependency fetcher via `qi.json`)
- **Opt-in features**: `f"Hello {name}"` typed string interpolation, `pre`/`post` runtime contracts, experimental outer-scope `defer { cleanup() }`, and native `asm` functions with startup CPUID dispatch (`requires("sha")` / `requires("avx2")`) and pure-Qi fallback.

---

## Standard Library (`std/`) & Companion Packages (`lib/`)

Shipped under `std/` (resolved automatically next to `qi.exe`; override with `--std-root`):

| Package | Highlights |
| --- | --- |
| `std/fs` | Checked `read`, `write`, `list_dir`, `remove`, `exists`, `is_dir` on Windows & Linux |
| `std/os` | `platform`, `pid`, `args`, `getenv`, `cwd`, `chdir`, `mkdir`, `unix_ms`, `sleep_ms`, stdin, platform-explicit `capture_argv` / `capture_command_line` |
| `std/bytes` | Growable pure-Qi `Buffer` (`append`, `append_byte`, `to_text`, `snapshot`) |
| `std/net` | Blocking IPv4 TCP (`listen`, `connect`, `accept`, `read`, `write_some`, `write_all`, `close`) |
| `std/process` | Pollable child processes (`spawn`, `try_wait`, `kill`, `close`) |
| `std/flag` | Typed CLI flag parser (`.bool`, `.i64`, `.string`, `.parse_or_exit`) |
| `std/sort` | Explicit generic in-place heapsort `sort_generic[T](xs, less)` + `sort_i64` / `sort_by` |
| `std/encoding/{json,csv,base64}` | RFC 8259 JSON, RFC 4180 CSV, RFC 4648 Base64 |
| `std/encoding/binary` | Fixed-width little/big-endian integer reads, writes and appends |
| `std/compress/flate` | Raw DEFLATE, bounded decode, fixed Huffman/LZ77 encode |
| `std/compress/gzip` | RFC 1952 gzip members with CRC32/ISIZE checks and bounded decoding |
| `std/archive/zip` | Classic in-memory ZIP, stored/DEFLATE entries, checked headers and bounded unpacking |
| `std/archive/tar` | In-memory POSIX ustar files/directories, bounded unpacking, composable with gzip |
| `std/path` | Native-target lexical path cleanup, join, parent, basename, extension and absolute-path test |
| `std/hash/{sha256,crc32}` | FIPS 180-4 SHA-256 (native SHA-NI dispatch + pure-Qi fallback) and CRC-32/ISO-HDLC |
| `std/ffi` | Explicit `cstr(str)` NUL-terminated buffer boundary for synchronous C/Win32 calls |

Non-`std` packages in `lib/` (experimental or tool-adjacent): `lib/http`, `lib/netpoll`, `lib/coophttp`, `lib/qi_fetch` (see [`lib/README.md`](lib/README.md)).

---

## Architecture & Repository Layout

Bootstrapping follows a three-stage chain: **Stage 0 (Python, `stage0/`) → frozen hash-locked Stage 1 (`stage1/`) → locked source snapshots (`bridges/`) → evolving modular Stage 2 (`src/`)**. `build.py` caches the verified frozen compiler chain and builds Gen 1 and then publishes Gen 2; `verify.py` proves `Gen 2 == Gen 3` byte-identical self-hosting.

| Directory | Contents |
| --- | --- |
| `src/` | Stage 2 self-hosted compiler (`qi.qi`, `lexer.qi`, `parser.qi`, `sema_types.qi`, `sema_builtins.qi`, `sema_expr.qi`, `sema.qi`, `mono.qi`, `codegen_core.qi`, `codegen_expr.qi`, `codegen.qi`, `asm.qi`, `pe.qi`, `elf.qi`, `fmt.qi`, `diag.qi`, `decimal.qi`) |
| `runtime/` | Dual-OS assembly runtime (Windows & Linux OS shims, conservative GC, maps, strings, floats, CPUID) |
| `stage0/` & `stage1/` | Cold-start Python bootstrapper and frozen Stage 1 snapshot (`SNAPSHOT.json`) |
| `bridges/` | SHA-256-locked rolling source-only compiler snapshots with dependencies |
| `std/` & `lib/` | Standard library packages and non-`std` libraries |
| `tests/` | Language, compiler, stdlib, Linux QEMU VM, and metric/benchmark suites |
| `experiments/` | Standalone R&D prototypes (e.g. `gpu_sm89` pure-Qi SM89 CUBIN generator, `ai_quota_gui`, `qi_win32_callback`) |

---

## Documentation Index

- **[`docs/AI_SPEC.md`](docs/AI_SPEC.md)** — Compact coding-agent guide (~3.3k tokens; write first, verify with `qi check`).
- **[`docs/UNSAFE_FFI.md`](docs/UNSAFE_FFI.md)** — Native `asm` & CPUID dispatch, Linux `syscall`, Windows `extern`, `std/ffi`, and `ptr` callbacks.
- **[`docs/stdlib.html`](docs/stdlib.html)** — Self-contained offline standard-library API reference (verified against source by `tests/docs/run.py`).
- **[`docs/showcase.html`](docs/showcase.html)** — Visual project showcase and verified runnable code demos.
- **[`DESIGN.md`](DESIGN.md)** — Language charter, design philosophy, and milestone history.
- **[`std/README.md`](std/README.md)** — Standard library layout, target-specific `*_windows.qi`/`*_linux.qi` rules, and `qi doc`.
- **[`docs/STAGE2.md`](docs/STAGE2.md)**, **[`docs/STRUCTURED_ASM.md`](docs/STRUCTURED_ASM.md)**, **[`docs/STD_BENCH.md`](docs/STD_BENCH.md)** — Stage 2 bootstrap metrics, structured ASM backend parity, and cold-agent stdlib baseline.

## License

MIT — see [`LICENSE`](LICENSE).

### Advisory clone lint

`qi lint <file.qi | package-directory>` checks the program, then reports W1001
for structurally identical nontrivial checked function bodies, including
renamed local variables. `--error-format=json` emits structured warnings.
Warnings exit 0; invalid programs still exit nonzero. `qi check` is unchanged.
The analysis compares the loaded package graph (only reports pairs involving
the root), not every directory on disk or unimported standard packages. It
keeps types, literals, operators, resolved names and contracts, ignores source
spans and local names, and skips closures, match arms, embeds, generic
instances, assembly definitions and very small functions. This is a reuse
candidate detector, not a semantic equivalence proof or automatic rewrite.

By default `qi lint .` also reports W1002 for substantial
shared runs of consecutive top-level statements in functions with matching
parameter and receiver types. It requires at least 3 statements, 24 AST
nodes, and 70% of the shorter function's top-level statements; it reports
at most one near candidate per function and examines at most 32 indexed
occurrences per window. Exact duplicates are not reported again as near
pairs. Use `qi lint --exact-only .` to skip near detection. Both rules are
advisory and deliberately incomplete. Keep independent
implementations when a shared helper would make the code harder to understand.
