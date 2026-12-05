# Qi (契)

> **契（契约与静态护栏）· 器（全自动 AI 时代的原生利器）**

An AI-first, explicit, zero-dependency self-hosting native x86-64 language and compiler for Windows (PE32+) and Linux (static ELF64, zero libc), bootstrapped from [yi-lang](../yi-lang/README.md).

See [`DESIGN.md`](DESIGN.md) for the full language charter, type system, AI verifier loop, GC architecture, and implemented milestones through M7.

## Quick start

Prerequisites (initial cold bootstrap only): **Python 3.10+** (standard library only, zero external tools).

```powershell
python build.py                                           # fast: frozen Stage1 (cached) -> Stage2 gen1
python verify.py                                          # rebuild and verify byte-identical self-hosting
.\build\qi.exe doc std/net                             # public API only (source is shipped)
python test.py                                            # all language and compiler tests, no implicit build
.\build\qi.exe check --error-format=json examples\00_hello_world.qi
.\build\qi.exe build -o hello.exe examples\00_hello_world.qi
.\build\qi.exe build --target linux -o hello-linux examples\00_hello_world.qi
.\build\qi.exe test path\to\file_with_tests.qi
```

## Native assembly functions

Qi supports typed declarations backed by a local x86-64 assembly file:

```qi
pub asm "./arithmetic.asm"
    fun asm_add(a: i64, b: i64): i64
```

The assembly file defines `asm_add:` and returns with `ret`. Relative paths are resolved from the declaring `.qi` source; the same file can provide several functions and is linked once. `qi check` validates source and symbol names; `qi build` links it into native PE or ELF. `qi doc` lists public signatures. See `tests/asm_functions` for end-to-end examples.

Only integer parameters (`i64`) and `i64`/`void` results are supported. On both targets, the internal ABI uses `rcx`, `rdx`, `r8`, `r9` for the first four arguments, returns via `rax`, and requires 32-byte shadow space, 16-byte call-site stack alignment, and preservation of nonvolatile registers. The assembler supports a limited x86-64 instruction subset (including `ror reg, cl` and native SHA-NI/SSSE3/SSE4.1 encodings: `sha256rnds2`, `sha256msg1/2`, `movdqu`, `movdqa`, `paddd`, `pshufb`, `pshufd`, `palignr`, `pblendw`, and XMM0..15). **This is unsafe native code:** the author is responsible for memory safety, GC pointer lifetimes and ensuring the declared ISA requirements cover every instruction used.

For CPU-specific implementations, one `asm` declaration selects the first available backend and falls back to a regular Qi body:

```qi
asm "./compress_shani.asm" requires("sha")
    "./compress_avx2.asm" requires("avx2")
fun compress(state: i64, data: i64, count: i64): void {
    compress_pure(state, data, count)
}
```

Each file must define `compress:` with the same calling convention; Qi gives each candidate an independent internal symbol, even though the source-level function name is shared. At process startup, Qi detects and caches supported CPU features (`sha` and `avx2`) using CPUID, including OSXSAVE/XCR0 checks for AVX2. Each call checks this mask in declaration order. No runtime DLL loading, external toolchain, or variant-specific Qi callsites. The pure Qi body runs only when no candidate matches. Bare single-file `asm "..." fun name(...): i64` remains supported unchanged. See `tests/asm_dispatch/` for forced CPU-mask tests, ABI tests and cross-target builds.

## SHA-256 (pure Qi)

`import "std/hash/sha256"` provides `digest(list[u8]): list[u8]` (32 bytes),
`hex_digest(list[u8]): str`, and `hex_digest_str(str): str`. All 32-bit rounds
use the existing `i64` operations with explicit masks; no `u32`, extern calls,
or new runtime primitives. `qi doc std/hash/sha256` lists the public API.

Run `python tests/sha256/run.py` to check standard vectors and randomized binary
inputs against Python `hashlib`, including multi-block and padding boundaries.
This is an unaudited educational implementation, not a hardened cryptography
library for protecting keys or production secrets.

## Byte buffers and resource cleanup (experimental)

`import "std/bytes"` provides a pure Qi growable binary buffer (`append`,
`append_byte`, `ends_with`, `to_text`, `snapshot`). `defer { cleanup() }`
registers a function-exit cleanup without implicit error suppression:

```qi
let stream = listener.accept()?
defer { stream.close() ?? eprintln("socket close failed") }
serve_stream(stream, handler)?
```

The first `defer` version is intentionally limited to single `void`
expressions in the **outer function body**; no loop/branch registration,
`?` inside cleanup, or panic unwinding. Its block captures values at exit.
Tests: `python tests/bytes/run.py` and `python tests/defer/run.py`.

## HTTP/1.1 proof of concept (pure Qi)

A small, blocking, localhost-only HTTP/1.1 GET/HEAD server now runs on the
standard `std/net` TCP primitives; no runtime additions or foreign libraries.
The example returns correct `Content-Length` and `Connection: close`, handles
malformed headers, and compiles to Windows PE and Linux ELF from one source:

```powershell
.\build\qi.exe build -o build\http_server.exe examples\http_server.qi
.\build\http_server.exe 8080
# Visit http://127.0.0.1:8080/health or use curl -i
python tests/http/run.py
```

Full scope and limitations: [`lib/http/README.md`](lib/http/README.md).
This is not a production internet-facing server (no TLS, concurrency,
keep-alive, request bodies, or configurable socket timeouts).

## Map indexing

`map[K,V]` supports `m[key]` as a read-only `option[V]` lookup; missing
keys produce `none` rather than a default value or an error. Assignment
`m[key] = value` inserts or overwrites. Map compound assignment (`+=`, `-=`)
is deliberately unsupported: write `m[key] = (m[key] ?? 0) + 1` explicitly.
The original `get` and `set` methods remain available for compatibility.
Map keys/values are evaluated exactly once for each indexing operation.

## Selective error recovery (`? { ... }`)

Callers should handle only errors they can responsibly recover from. The
open `!T` carrier makes all other errors propagate without a closed error set
or a catch-all arm:

```qi
enum FileError { NotFound(str), PermissionDenied }
fun load(path: str): !str {
    let config = read(path)? {
        FileError.NotFound(_) => "{}"
    }
    ret config
}
```

`read(path)` is illustrative; real functions must be defined or imported.
If `read` succeeds, its `str` is used. For `NotFound`, `"{}"` replaces it.
Every other error is propagated unchanged. Every arm must explicitly name
an enum variant; a wildcard is prohibited. Handlers must return the successful
value's type or explicitly exit via `ret` / `err`. The operand and enclosing
function must both use open `!T`. See `tests/open_error/selective.qi`.

## Opt-in string interpolation

Only strings prefixed with `f` are interpolated; all ordinary string literals
retain their existing meaning and do not interpret `{name}` as an expression.

```qi
let counts: map[str, i64] = {"red": 3}
let name = "Qi"
println(f"{name}: {counts["red"] ?? 0}")  # Qi: 3
println(f"{{{name}}}")                   # {Qi}
println("{name}")                       # {name}
```

Holes are ordinary Qi expressions, evaluated once from left to right. Values
may be `str`, `i64`, `u8`, `bool`, `f32` or `f64`; other types must be converted
explicitly. There is no implicit object formatting or format-specifier
language. `qi fmt` keeps interpolations intact, including quoted expressions.

## Stage 2: independent compiler source and Git token history

The compiler bootstraps **Stage 0 Python → frozen Stage 1 Qi → evolving
Stage 2 Qi**; verification explicitly checks Stage 2's byte-identical self-compilation. All
new compiler source work remains under `src/`; `stage1/` is a single frozen
bootstrapping snapshot with its own pinned runtime and integrity lock.
**No new language syntax needs to be ported to Python Stage 0** as long as
Stage 2 itself uses syntax the frozen Stage 1 already supports.

```
python tests/metrics/stage2.py --history 20
python tests/metrics/stage2.py --working-tree
```

This tracks **every Git commit's Stage 2 compiler-source tokens**, its native
runtime, and `AI_SPEC.md` separately. Run the history report on demand; CI focuses on native Windows/Linux verification.
See [Stage 2 bootstrapping and metrics](docs/STAGE2.md) for the exact boundary
and its limitations.

## Compiler build speed, binary size, and cold-agent benchmark

Successful `python build.py` runs publish `build/metrics/bootstrap.json`:
individual compiler phases actually run, each output's **byte size** and
SHA-256, and the end-to-end time. The optional Stage 2 → Stage 2 phase
appears only when `python verify.py` successfully proves the fixed point.
`test.py` validates report fields during regression testing. The JSON is
published as a GitHub Actions artifact on each push. Historic build times
must come from actual builds on comparable hardware; they cannot be inferred
from Git source history. Details: [`docs/STAGE2.md`](docs/STAGE2.md).

To test **AI development effort** rather than only code size, use the separate
[`cold-start agent benchmark`](tests/agent_bench/README.md), which prepares
three isolated tasks with hidden IO oracles. It grades real submissions and
allows independently recorded input/output tokens, tool calls, fix iterations
and elapsed time. No AI quota is consumed by the harness itself. Trials of a separate task
family have already been performed and are recorded in the next section.

## Cold-start agent evidence (performed trial)

One isolated trial of a multi-package native JSON parser plus a dot-path query
CLI was run outside this repository and is archived verbatim in
[`tests/agent_bench/reports/json-cli.md`](tests/agent_bench/reports/json-cli.md).
It started from a clean conversation, could read only `AI_SPEC.md` (~1.9k
tokens) and a local `qi` binary, had no access to Qi sources, tests or design
documents, and was explicitly forbidden from writing syntax probes.

| Model | Delivered | `qi check` rounds | First-round diagnostics | `qi test` |
| --- | --- | ---: | --- | --- |
| DeepSeek-v4.1-flash | 843 lines, 8 files, 2 packages | 2 | 1 | 13/13, first run |

It also produced a Windows PE32+ executable and a statically linked Linux
ELF64 binary from the same sources. The one diagnostic was the classic
`-9223372036854775808` lexer corner, since fixed.

**What this number does not show.** One task family, and JSON parsing is among
the most frequent tasks in model training data, so the result is optimistic
relative to less common domains. One trial is not a distribution. It is
published because it is the measurement that exists; the
[`cold-start agent benchmark`](tests/agent_bench/README.md) is the way to
reproduce it with new tasks, pinned specs and recorded model versions.

## Cross-language compiler-speed baselines

Use `python tests/metrics/compile_compare.py --runs 5` to compare compiling
**equivalent small and generated programs** in Qi, GCC C, Go and Rust on the
same machine. The benchmark forces Go to recompile its main package, checks
each executable's output and records source lines, compile times, and binary
sizes in `build/metrics/cross-compiler.json`. This is a *throughput scaling*
probe, not an equivalent implementation of the Qi compiler in C/Go/Rust;
see [benchmark limitations](tests/metrics/README.md#qi-vs-gcc-go-and-rust-controlled-compiler-throughput).

## Structured native assembler backend (Stage 2)

Native `qi build` emits a typed `AsmItem[]` instruction stream and encodes
it directly. The old text-assembly path is retained as `--legacy-asm` for
performance and binary-equivalence comparisons; `--asm <path>` continues to
emit the original readable ASM. Both backends must produce **byte-identical
Windows and Linux outputs**. The independent frozen Stage 1 bootstrap is
unchanged.

```
python tests/metrics/test_structured_asm.py  # PE/ELF parity, full compiler included
python tests/metrics/build_perf.py --runs 5  # repeated typed vs text timings
```

See [the structured-assembly experiment](docs/STRUCTURED_ASM.md) for
architecture, measurement methodology, limitations and source/size trade-offs.

## Compile speed and source LOC

Qi's bootstrap **does not call a C compiler**: Stage 0 is Python and emits
x86-64 directly; Stage 1 and Stage 2 are native Qi compilers. We track
compiler speed separately from development-loop time:

```
python build.py                   # fast: verified frozen Stage 1 reuse, compile Gen 1 once
python build.py --cold            # force a fresh bootstrap, still compile only once
python verify.py                  # rebuild Gen 1, then prove Gen 1 == Gen 2
python verify.py --cold           # same proof from a fresh frozen bridge
python test.py                    # default language regression suite (fast randomized sample)
python test.py --stress           # extended Base64/JSON random and fuzz cases
python test.py --linux-vm         # also execute real Linux QEMU tests
python tests/metrics/run.py      # on-demand metrics and backend parity checks
python tests/metrics/build_perf.py  # repeated real compiler benchmarks
python tests/metrics/stage2.py --history 20  # Git-history LOC + code/spec tokens
```

Source metrics include **code, physical, blank and comment lines** for Stage 0,
Stage 2, frozen Stage 1, runtime, and the AI spec. `build/metrics/compile-perf.json`
records native phase timing without caches; `build/metrics/bootstrap.json`
separately records phase time, binary size and SHA-256 (plus an explicit cache
flag, if applicable). Exact run modes and line-count definitions are in
[`docs/STAGE2.md`](docs/STAGE2.md). Cached startup time is *not* claimed as
an improvement in real compiler throughput.

## Design validation: measure, do not guess

Run `python verify.py` for the self-hosting fixed-point proof. Use
`python test.py` for all language regressions, or `python test.py --linux-vm`
for actual Linux QEMU execution. `python tests/metrics/measure.py` additionally
compiles and executes five behaviorally checked reference tasks in
**Qi, Go, and Rust**, then measures
source token counts with `cl100k_base` (optional Go/Rust/tiktoken install).

`tests/metrics/cases.json` is the executable oracle: 3 input vectors per task,
45 verified executions across the three languages. Baseline numbers and
methodology are in [`tests/metrics/README.md`](tests/metrics/README.md).
The machine-readable report is `build/metrics/latest.json`. To make token
regression a conscious gate rather than a race to shorter incorrect code:

```
python tests/metrics/measure.py --max-qi-growth 0.15
```

Code size is only one component of AI cost; the report also measures
`docs/AI_SPEC.md` and one structured diagnostic. A real claim of 10x agent
productivity will require controlled end-to-end agent/task measurements.

## M10: failure-path reliability

Qi now reports the *source location* for integer divide-by-zero, signed
integer division overflow, list/slice/string bounds checks, and invalid
float-to-integer conversion. Example of an intentional failure:

```text
RUNTIME ERROR: integer division by zero at sample.qi:4:17
```

These explicit runtime checks terminate with exit code `1` on both targets;
they do not recover or install a general signal handler. `qi check` also
recognizes excessive nesting and very long single-line expressions before
recursive analysis (`E0120`), and reports unmatched opening delimiters at
the opening token (`E0121`) without hiding later diagnostics. To reproduce:

```text
python build.py
python tests/m10/run.py
python test.py --linux-vm
# Optional: verify a *failing* program inside real Linux QEMU:
python tests/linux_vm/run.py --program tests/m10/divzero.qi --expected-exit 1
```

## Optional pinned external Qi source dependencies (offline)

Put a `qi.json` next to your root sources:

```json
{"deps":{"http":{"repo":"github.com/example/qi-http","rev":"0123456789abcdef0123456789abcdef01234567"}}}
```

Qi source then uses `import "http"` or `import "http/router"`; build/check/test
resolve the *exact* source revision from `<project>/.qi/pkg/<repo>@<rev>/`
(or `--pkg-cache PATH`). To use a shared cache, pass the same `--pkg-cache`
path for all projects. Fetch pinned sources once from your project root:

```sh
qi fetch                         # requires Git
qi fetch --pkg-cache ./my-cache  # optional shared/custom cache
qi check main.qi                 # offline; no Git invoked
```

Only `qi fetch` invokes Git; `build/check/test/doc` never download anything.
`qi fetch` uses HTTPS and exact 40-character commit IDs, follows transitive
`qi.json` dependencies, detects revision conflicts, and skips existing
cached repositories. A failed download leaves an `.qi-incomplete` marker;
`qi check` rejects it, and rerunning `qi fetch` retries. Manual caches
without Git metadata remain supported; their contents are caller-trusted.

Bare `import "util"` remains a local import if `util` is not in that scope's
`qi.json`. When both a local directory and declared external alias exist, Qi
reports E0505 rather than choosing silently. Use `import "./util"` to make a
local import explicit. Dependency repositories have their own aliases and
transitive pinned manifests; conflicting revisions of the same repository
are rejected. See [DESIGN.md](DESIGN.md) for the exact namespace contract.

## Standard library reference

Browse the [**Qi standard library API documentation**](docs/stdlib.html) — a
self-contained, Go-style Chinese reference for **`fs`**, **`os`**, **`net`**,
**`flag`**, **`csv`**, **`base64`** and **`json`**, with signatures, usage
examples, error handling,
source links, package search, and offline/mobile support. Open `docs/stdlib.html` directly in
a browser; no server or dependency is needed. The filesystem and OS packages import from
`std/`; synchronous IPv4 TCP is available at `std/net`. Documentation accuracy is
checked against exported Qi definitions
and compiler-checked examples by `python tests/docs/run.py`.

## Native floating-point (M7)

Qi supports `f32` and `f64` on both native targets, with correctly rounded decimal literals, SSE2 scalar arithmetic, explicit conversions and `parse_f32` / `parse_f64` / `format_f32` / `format_f64`.

```qi
fun main(): void {
    let price: f32 = 0.1
    let total = f64(price) + 2.0
    assert(f32_bits(price) == 0x3dcccccd)
    println(format_f64(total))
}
```

Floats follow IEEE 754 (including NaN, signed zero and infinities). For AI code generation, the compact [`docs/AI_SPEC.md`](docs/AI_SPEC.md) covers float basics; exact conversion, precision and `extern` boundaries are validated in [`tests/floats/`](tests/floats/).

## 档位 2：极简单态化泛型（2026-12-05）

Qi 支持按需实例化的用户泛型结构体与函数，沿用内置 `list[T]` 等
`[...]` 语法，没有 Trait、反射、vtable 或泛型运行时：

```qi
type Box[T] { value: T }

fun identity[T](x: T): T { ret x }

fun main(): void {
    let n = identity[i64](42)
    let box = Box[str] { value: "hello" }
    assert(n == 42 && box.value == "hello")
}
```

必须显式写出类型实参，支持多个参数、嵌套 `list`/`option`、跨包引用、
具体化后的类型检查、递归函数和递归结构体。同一组具体实参只会生成一个实例，
单次编译最多 256 个实例。当前不做类型推断、泛型方法、泛型枚举或泛型函数体
内部创建的闭包。普通闭包可以调用已实例化的泛型函数。原有的
`xs[i](x)` 函数列表调用仍按索引语义解释。

用 `python tests/generics/run.py` 运行 Windows/Linux 双目标编译、宿主机运行
和诊断测试；`python tests/linux_vm/run.py` 包含真实 Linux 内核执行测试。

## M9.1: std/ imports and platform-specific Qi sources

Qi now resolves `import "std/fs"` and `import "std/os"` from the installed
standard-library directory, not the caller's current directory. By default,
`build/qi.exe` looks in `../std/` relative to the compiler executable;
use `--std-root PATH` for another installation layout. These ordinary Qi
packages have limited APIs; use `import "std/net"` for synchronous IPv4 TCP.

A directory package may contain shared `.qi` files and target-selected
`*_windows.qi` / `*_linux.qi` implementations. **`--target`**, not the host
OS, selects files during checking, compilation and testing. For example:

```qi
import "std/os"
fun main(): void {
    println(os.platform())
}
```

The `std/fs` and `std/os` APIs are a first step, not yet a finalized standard
library. `std/net` is installed (synchronous IPv4 TCP only); the active `!T`
model is described below.
See [`std/README.md`](std/README.md) and run `python tests/m9/run.py` for
cross-target, import-shadowing and error diagnostics coverage.

## M9.3: checked filesystem reads (Stage 2)

The installed `std/fs` uses `fs.read(path): !list[u8]` and
`fs.list_dir(path): !list[str]`. Empty files/directories now return a
**successful empty list**, while missing paths, access errors, invalid paths,
and wrong path kinds return a nominal `fs.Error`; other OS failures retain
an `Os(code)` payload. Use `?`, explicit `match`, or selective recovery.

```qi
import "std/fs"
fun load(path: str): !i64 {
    let contents = fs.read(path)?
    ret contents.len
}
```

Only Stage 2 links the new OS-specific checked primitives, and only when
needed. Stage 1 stays frozen. The old raw `read_file` and `os_list_dir`
builtins remain for bootstrap compatibility; the legacy `lib/fs` package is
unchanged. Checked reads target ordinary seekable files: special pseudo-files
may return an OS error rather than silently return incomplete content.

`python tests/stdlib/checked_run.py` verifies Windows PE and Linux ELF
output plus native behavior; `python test.py --linux-vm` additionally runs
checked FS under a real Linux kernel. Documentation is in
[`docs/stdlib.html`](docs/stdlib.html).

## M9.4: std/flag — typed command-line flags

`std/flag` is a small, type-safe alternative to Go's `flag` package, written in
plain Qi with no globals, no reflection and no external dependencies. Declare
`bool`, `i64` and `str` flags on a `FlagSet`, parse once, then read values or
positionals:

```qi
import "std/flag"
import "std/os"

fun main(): void {
    let cli_args = os.args()
    let flags = flag.new_set()
    flags.bool("verbose", false, "verbose output")
    flags.i64("port", 8080, "listening port")
    flags.string("output", "out.txt", "output file")
    flags.parse_or_exit("app", cli_args[1..])
    println(itoa(flags.get_i64("port")))
    for name in flags.args() {
        println(name)
    }
}
```

`-name=value`, `-name value`, `--name=value` and `--name value` are equivalent;
`--verbose` is a switch that never consumes the next word; `--` ends option
parsing; `-` and the empty string stay positional. Repeated input keeps the
last value, a name registered twice fails `parse` with `DuplicateFlag`, and
every call to `parse` restarts from the registered defaults. Failures use the
existing open `!T` model with a nominal `flag.Error` that carries the flag name,
the offending text and the expected type, so one message is usually enough to
fix the command line. Getter misuse (wrong name or wrong type) is a programming
error and panics with both types named.

`python tests/stdlib/flag_run.py` runs 18 in-process unit tests, builds the same
CLI for Windows PE and Linux ELF, executes the documented example, checks six
usage errors exiting `2`, and checks the two panic messages. Stage 1 remains
frozen: this milestone adds only Qi sources, tests and documentation.

## M9.5: std/encoding/csv — CSV reading and writing

`std/encoding/csv` turns text into rows and rows into text, in plain Qi, with
no compiler, runtime or Stage 1 change. Two functions cover the whole surface:

```qi
import "std/encoding/csv"

fun main(): void {
    let text = "name,note\nada,\"likes commas, quotes \"\" and\nnewlines\"\n"
    let rows = csv.parse(text) ?? panic("bad csv")
    assert(rows[1][1] == "likes commas, quotes \" and\nnewlines")
    print(csv.stringify(rows))
}
```

RFC 4180 is the reference: `,` separates fields, `"` quotes them, `""` is one
literal quote, and a field may contain commas and line breaks. LF and CRLF both
end a record; a bare CR stays data. Field bytes are never rewritten — quoting,
trimming and newline normalization are all absent — so a CRLF inside a quoted
field survives, unlike Go's reader, which rewrites it to LF.

The empty cases are pinned deliberately: empty text is zero records, a blank
line is skipped rather than becoming an empty record, `""` is a record with one
empty field (and `stringify` writes it that way, so `parse(stringify(rows))`
returns `rows`), and a trailing delimiter does add an empty field while a
trailing newline does not. A record with zero fields has no CSV spelling, so
`stringify` panics with the row index instead of emitting an ambiguous line.

Failures use the open `!T` model with `csv.Error` — `BareQuote`,
`ExtraneousQuote`, `UnterminatedQuote` — each carrying 1-based `line()` and
`column()`, where the column counts UTF-8 characters. A quoted field that hits
EOF reports the opening quote, and line numbers advance inside multi-line
fields, so the position points at a real physical line.

`python tests/stdlib/csv_run.py` runs 25 in-process tests, builds the CLI for
Windows PE and Linux ELF, and executes it natively over 30 parse cases, 7 error
positions and 120 randomised round trips. The same run diffs 25 samples against
Python's `csv` module and pins the 7 documented divergences, so neither side can
drift silently.

## M9.6: std/encoding/base64 — RFC 4648 Base64

`std/encoding/base64` converts bytes to padded standard Base64 and back, in
plain Qi, with no compiler, runtime or Stage 1 change. Bytes are the interface,
so anything `fs.read` returns can be encoded, including NUL and invalid UTF-8;
`encode_text` / `decode_text` are thin conveniences for UTF-8 payloads.

```qi
import "std/encoding/base64"

fun main(): void {
    let coded = base64.encode_text("hello, 世界")
    assert(coded == "aGVsbG8sIOS4lueVjA==")
    let raw = base64.decode(coded) ?? panic("bad base64")
    println(str_new(raw.data, raw.len))
}
```

Output uses the standard alphabet (`A-Z a-z 0-9 + /`) and is padded to a
multiple of four, so a one-byte tail becomes `==` and a two-byte tail becomes
`=`. Empty input is valid both ways: `encode([])` is `""` and `decode("")` is an
empty list.

Decoding is strict in four ways. The length must be a multiple of four; padding
must be a suffix of one or two `=`; every other byte must be in the alphabet;
and the unused low bits of the final character must be zero. The last rule keeps
encoding a bijection — one byte string, one spelling — and is the reason
`Zh==` is an error here while Go's default decoder and Python's `b64decode`
quietly return `b"f"`. Whitespace is also an error rather than being skipped:
Go's `encoding/base64` drops CR and LF, which hides truncated or re-wrapped
payloads. Unpadded input (`Zg` for `Zg==`) is rejected too; there is no
`RawStdEncoding` mode.

`base64.Error` has four variants — `InvalidCharacter`, `InvalidLength`,
`InvalidPadding`, `NonZeroTrailingBits` — with a 0-based `offset()` (`-1` when
the complaint is about the length as a whole). As with `csv`, the open error's
`message()` is only the type name; call `e.as(base64.Error)` first for the
readable sentence.

`python tests/stdlib/base64_run.py` runs 16 in-process tests, builds the CLI for
Windows PE and Linux ELF, and executes it natively over 18 fixed vectors and 16
error positions. The default suite diffs 16 seeded random payloads against
Python's `base64` module in both directions, and `--stress` checks all 300
payloads. Five documented divergences remain pinned in both modes.

## M9.7: std/encoding/json — RFC 8259 JSON

`std/encoding/json` parses and prints JSON in plain Qi: `parse(text)` returns
`!Value`, `stringify(value)` returns `!str`, and `Value` is `Null`, `Bool`,
`Number`, `String`, `Array` or `Object`. Nothing is streamed, nothing is bound
to a schema, and no file is opened.

```qi
import "std/encoding/json"

fun main(): void {
    let doc = json.parse("{\"a\":[1,2.50e3],\"b\":true}") ?? panic("bad json")
    println(json.stringify(doc) ?? panic("bad value"))
    # {"a":[1,2.50e3],"b":true}
}
```

The central decision is that **numbers are text**. `Number` holds the bytes that
appeared in the document, so nothing is ever routed through `f64`: `0.1` stays
`0.1`, `1e400` stays `1e400` (Python turns that into `inf`), and a 40-digit
integer keeps all 40 digits. Both directions validate the text against the
RFC 8259 number grammar, so `Number("01")` can neither be parsed *nor* printed;
`stringify` returns `InvalidNumberText` instead of emitting invalid JSON.

Rules worth remembering:

- `Object` is `map[str, Value]`, so member order is not preserved and a
  duplicate name keeps the last value — the same choice Go and Python make.
  `stringify` sorts names by UTF-8 bytes, which makes output canonical: the same
  value always prints the same bytes, on every platform and every run.
- Strings must be valid UTF-8. Raw bytes below 0x20 need escaping, and a
  `\uD800`-`\uDFFF` escape is only accepted as a complete pair. A lone
  surrogate is `LoneSurrogate`; Python would keep an unencodable character and
  Go would silently substitute U+FFFD.
- Any JSON value may be the document root, including a bare number
  (RFC 8259 section 2). Only space, TAB, LF and CR count as whitespace. A
  leading BOM is rejected rather than skipped.
- Nesting stops at 512 levels, checked before recursing, so a hostile document
  cannot exhaust the native stack.
- `json.Error` has twelve parse variants carrying 0-based `offset()`, 1-based
  `line()` and `column()` (counted in code points), plus two printing variants
  whose position methods return `-1` / `0`. As with `csv` and `base64`, the open
  error's own `message()` is only the variant name; call `e.as(json.Error)`
  first for the readable sentence.
- `stringify_indented(value, 2)` is the same printer with one member per line;
  `indent` outside 0-8 is a programming error and panics, because printing data
  never should.

`python tests/stdlib/json_run.py` runs 27 in-process tests, builds the CLI for
Windows PE and Linux ELF, and executes it natively over 43 fixed documents and
62 pinned error positions. It diffs Qi against Python's `json` module in both
directions — the same tree from the same text, Qi's output read back by Python,
Python's canonical rendering matched byte for byte — keeps 29 exact number
spellings, parses 12 seeded random documents and fuzzes up to 16 mutated
inputs by default. `--stress` restores 120 random documents and 150 mutation
attempts (149 in the current seeded sample). Both modes pin 5 documented
divergences and round-trip 512-deep and 2000-wide values. The same Qi
semantics are exercised on real Linux in `python tests/linux_vm/run.py`.

## Direct map iteration: `for k, v in m`

Qi supports two loop bindings directly over any `map[K, V]`, eliminating
`m.keys()` followed by `m.get(k)` and an `option` unwrap:

```qi
let counts = { "alice": 2, "bob": 5 }
for name, count in counts {
    println(name + ": " + itoa(count))
}
```

`name` and `count` are ordinary local bindings (no tuple type and no new
keywords). Iteration evaluates the map once, does not copy entries or allocate
a snapshot, and scans hash slots in O(capacity) time and O(1) extra space.
Order is unspecified. Mutating the map during iteration is **not** given
Go-style semantics: visits become unspecified, though the scan remains finite
and memory-safe even if the map rehashes. Prefer finishing the iteration before
inserting or deleting entries when the exact set matters.

## Function contracts: `pre` / `post`

Qi uses two short **contextual** contract words, with both declarations in the
function header so `}` always ends the function. `pre` checks at entry;
`post` checks **every exit**, including early `ret` and `?` propagation.

```qi
fun double(n: i64): i64
    pre n >= 0
    post result == n * 2
{
    ret n * 2
}
```

The previous clause spellings `requires` and `ensures` are deliberately
rejected with a migration hint, rather than silently accepted as aliases.
Use `qi fmt` to normalize `pre` / `post` indentation.

## Open first-class failures: `!T`

**Qi now has one preferred public error form: `!T`.** It is a first-class
success/failure value, usable in returns, variables, parameters, structs,
`list[!T]`, and `option[!T]`. `ret value` succeeds; `err error_value`
returns a failure; `?` propagates it without rewriting its nominal identity.

```qi
import "std/fs"

fun write_note(path: str): !i64 {
    let n = fs.write(path, bytes("hello"))?
    ret n
}

fun main(): void {
    match write_note("note.txt") {
        ok(n) => println(itoa(n))
        err(e) => {
            eprintln(e.message())   # e.g. "fs.Error.Io"
            if e.is(fs.Error) {
                match e.as(fs.Error) {
                    some(original) => assert(original == fs.Error.Io)
                    none => panic("unreachable")
                }
            }
        }
    }
}
```

The old **whole-program closed error-set inference** was removed; changing
internal error sources does **not** change a `!T` function's public type.
`error` retains the original nominal type and raw payload (recoverable via
`e.as(Type)`); default `e.message()` reports the enum variant or the original
string. A dynamic `error` descriptor contains type identity, payload and
message. A previously-open error is forwarded directly through `?`.

`result[T,E]` is still *accepted* as transitional source compatibility,
not recommended for new code. It has **not** been physically removed from the
compiler yet. `src/effects.qi` and its inference pass are removed. Stage 0
(Python) remains capable of bootstrapping the compiler, and gen1/gen2 are
still byte-identical. The tests under `tests/open_error/` and `tests/m9_2/`
cover the new contract on both native targets.

This change does not magically fix legacy filesystem primitives that cannot
distinguish an empty result from an OS failure; those need separate work.

## Optional real Linux VM verification

Plain `python test.py` runs the fast suite and host-only VM protocol tests; it does **not** require QEMU.
To run compiled Linux ELF programs on a real x86-64 kernel without installing a Linux distribution:

```powershell
python test.py --linux-vm
# Or only run the VM integration suite after building Qi:
python tests/linux_vm/run.py
```

Requires `qemu-system-x86_64` and a bootable Linux kernel. Set `QI_LINUX_KERNEL`, pass `--kernel`, or use auto-detection of the Windows WSL kernel. The tiny initramfs contains the Qi-written PID 1 supervisor, `/test`, `/dev/console` and (in batch mode) the independently compiled ELF cases. The supervisor records the child exit status, then calls Linux `reboot(POWER_OFF)`, avoiding the old PID 1 kernel panic. The optional suite checks native floats, exact rounding, TCP networking and a deliberately failing child. The standard QEMU suite batches the independent Qi ELF tests into one kernel boot plus a separate failure-control boot; use `python tests/linux_vm/run.py --isolated` for fresh-kernel isolation between every case. Guest serial logs are saved in `build/linux-vm-*.log`.

See [`tests/linux_vm/README.md`](tests/linux_vm/README.md) for custom programs, options and troubleshooting.

## License

[MIT](LICENSE)
