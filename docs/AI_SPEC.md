# Qi · compact guide for coding agents

**Write first, verify quickly.** Use familiar Go/Rust/Python programming patterns as your best guess; Qi deliberately uses recognizable syntax. Don't pre-probe every operator or read an exhaustive specification. When uncertain, write the simplest plausible Qi, run `qi check`, follow its typed diagnostics, and retry. Use package sources or `docs/stdlib.html` only when diagnostics cannot resolve an unfamiliar API. Prefer `!T` and small ordinary functions; avoid inventing features or hiding errors.

## Workflow

```text
qi check <file.qi | directory>...         # typecheck; no main needed
qi test [--filter text] <file | directory>  # run native test "name" { ... }
qi build [--target windows|linux] [-o output] <file | directory>
qi fmt [--check] <file | directory>...
qi doc [--target windows|linux] std/<package>  # public API signatures only
```

- Optional `qi.json` at the project root: `{"deps":{"http":{"repo":"github.com/example/qi-http","rev":"<40-hex-commit>"}}}`. Bare `import "http"` resolves a pinned cached dependency; if a same-named local directory exists, import is ambiguous (E0505). `import "./http"` selects local. Compiler never fetches; default cache `<project>/.qi/pkg/`, override with `--pkg-cache PATH`. External sources have their own qi.json scopes; exact-revision conflicts fail. Run `qi fetch [--pkg-cache PATH]` from the project root to download exact pinned commits with Git (including transitive deps); `build/check/test/doc` stay offline. Interrupted fetches are marked and safely retried.
- `qi check` exits 0 with `OK` or gives line/column/type/hint diagnostics; `--error-format=json` is available. `qi build` needs `fun main(): void`; `qi test` runs `test "description" { ... }`, including `*_test.qi` in packages. For cross-target tests, use `--emit-only`. `qi fmt` rewrites files (`--check` only checks).
- Fix the *first meaningful diagnostic*, then check again. Test real behavior, including failures. No JavaScript/Python runtime dependency: Qi generates native Windows PE or static Linux ELF; Stage 1 is frozen.

## Core syntax

- One statement per line; **no semicolons**. `#` comments. Use `fun`, `let`, `ret` (**not** `return`), `type`, `enum`, `if/else`, `for`, `match`, `import`, `pub`, `test`, `pre`, `post`, `break`, `continue`. There is **no `while`** and no ternary `?:`.
- Typed functions: `fun f(x: i64): i64 { ret x + 1 }`; methods: `fun (x: Point) size(): i64 { ret x.n }`. A non-`void` function must explicitly return; a `void` function may `ret` early to leave. Inner `let` shadows rather than updating an outer variable; use assignment to update.
- Strict boolean conditions; no truthiness. `if` expressions need `else`. `for condition { ... }`, `for i in 0..n { ... }` (half-open), `for x in values { ... }`, `for k, v in map { ... }`. No tuple destructuring for map iteration. Process arguments come from `os.args(): list[str]` (index 0 is the executable); there is no global `argv`.
- Primitives: `i64`, `u8`, `bool`, `str`, `f32`, `f64`, `void`. Numeric casts are explicit, especially int/float and `f32`/`f64`; `u8(x)` keeps the low byte. `panic(msg)` exits; bounds/division errors also terminate with source location.
- String: immutable, byte-indexed UTF-8 `str`; `s.len`, `s[i]: u8`, `s[a..b]`, concatenation with `+`; methods `contains`, `starts_with`, `ends_with`, `find` (returns option), `trim`, `split`. `'x'` is a byte character. `f"Hello {name}"` interpolates `str`/numeric/bool; no format specifiers or automatic formatting of objects.
- Floats follow IEEE 754; `parse_f32`, `parse_f64` return options; `format_f32`, `format_f64` emit exact stored decimal values (not shortest representations). Integer literals do not implicitly become floats; float map keys are forbidden.
- **Operators** (all supported, use them freely): arithmetic `+ - * / %`, comparison `== != < > <= >=`, logical `&& || !`, bitwise `& | ^ << >>`, unary `~`, assignment `= += -= *= /= %= &= |= ^= <<= >>=`. `+=` also appends to `str`. `%` and the bitwise operators are integer-only; floats support `+ - * /` with `+= -= *= /=`.

## Values, containers, types

- `list[T]`: `[]`, `xs.len`, `xs[i]`, `push(xs, v)`, `list_fill(n, v)`; mutable. `slice[T]`: `xs[..]`, `xs[a..b]`, read-only zero-copy view; **`list[T]` does not automatically convert to `slice[T]`**.
- `map[K,V]`: `{}`, `m.get(key): option[V]`, `m.set(key, value)`, `m.has(key)`, `m.del(key)`, `m.keys()`, `m[key]: option[V]`, `m[key] = value`. Iteration order is unspecified. Keys must be hashable immutable values. Literal type context may be required for empty `[]`, `{}`, `none`.
- Structs: `type Person { ... }` with one field per line (`name: str`), no semicolons. Construct with `Person { name: "A", age: 1 }` (all fields required).
- Enums: `enum Error { ... }` with **one variant per line, no commas**; variants may have tuple or struct-like payloads and be recursive. `match` over enums/options/booleans is exhaustive; branch syntax `Enum.Variant(x) => expression` or `=> { statements }`. `option[T]` uses `some(v)`/`none`.
- `fun(A): R` function values and capturing closures are supported, and a function value is called exactly like a function: `less(a, b)`. Captured variables cannot be reassigned. No inheritance, reflection, concurrency, or automatic destructors.

## Errors

- Prefer **open errors**: `fun load(path: str): !str` returns a value with `ret value`, raises with `err MyError.NotFound(path)`, and propagates with `operation()?`. For `!void`, `ret` succeeds. Callers use `match value { ok(v) => ...  err(e) => ... }`.
- `error` supports `.is(MyError)`, `.as(MyError): option[MyError]`, `.message()`. An enum's own `.message()` method can supply a more helpful payload-aware string. `result[T,E]` exists for old code; use `!T` for new APIs.
- `??` is the null-coalescing / fallback operator on option or result; right side is lazy. No special example needed.
- **Selective propagation/recovery** is Qi-specific: `operation()? { ErrorType.Missing(x) => fallback }`; any unmatched error propagates unchanged. Other choices: ordinary `match` or bare `?`.

## Tier-2 minimal generics (explicit instantiation)

- Define `type Box[T] { value: T }` and `fun identity[T](x: T): T { ret x }`; use `Box[str] { value: "hi" }` and `identity[i64](42)`. Multiple parameters use `fun pick[A, B]` / `pick[i64, str](...)`. Generic types may appear inside `list`, `option`, `result`, and function parameter types.
- **Always supply type arguments explicitly.** Each concrete use is compile-time monomorphized and typechecked like ordinary code; no runtime generic dispatch, Trait/bounds, implicit inference, generic methods, or generic enum. A generic function cannot currently create its own closure (but ordinary closures may call generic functions).

## Packages, OS, and libraries

- Every `.qi` file in a folder shares a package; only `pub` declarations are exported. `import "relative/folder"` and `import "std/fs"`/`"std/os"`/`"std/flag"`; imported names use `package.function`. Imports may appear anywhere at file scope; `qi fmt` moves them to the top in original order. `--std-root` overrides installed std location. `_windows.qi` and `_linux.qi` files are target-selected.
- `std/sort`: `sort_generic[T](xs, less)` sorts `list[T]` in place with explicit type arguments. `less: fun(T, T): i64` returns nonzero when the first value precedes the second and zero otherwise; it must define a strict weak order. The heapsort is unstable, O(n log n) worst-case, O(1) auxiliary space. Existing i64-only `sort_i64(xs)` and `sort_by(xs, less)` remain supported. Caller-defined and imported struct types work across packages; strings require an explicit byte comparator.
- `std/fs`: `read(path): !list[u8]`, `list_dir(path): !list[str]`, `write(path, bytes): !i64`, `remove(path): !void`, `exists(path)`, `is_dir(path)`. Empty file/dir is a *successful* empty list. Prefer these checked methods over historical `read_file`/`os_list_dir` builtins, which conflate failure with empty output.
- `std/os`: `platform()`, `pid()`, `args(): list[str]` (independent snapshot), `getenv(name): option[str]`, `cwd(): !str`, `chdir(path): !void`, `mkdir(path): !void`, `unix_ms(): !i64`, `sleep_ms(ms): !void`, `read_stdin_into(buf): !i64`, `read_stdin_all(): !list[u8]`, `run_unchecked(path)` (executable path only, no capture); `std/flag`: `new_set()`, `.bool/.i64/.string(name, default, help)`, `.parse(os.args()[1..])`, `.get_bool/.get_i64/.get_str`, `.args()`, `.usage(prog)`, `.parse_or_exit(prog, os.args()[1..])`.
- Subprocess stdout capture is intentionally platform-explicit: **Linux** `os.capture_argv(executable, arguments: list[str], max_bytes, timeout_ms): !os.Captured` passes the *complete* `execve` argv including `arguments[0]`; **Windows** `os.capture_command_line(executable, command_line: str, max_bytes, timeout_ms): !os.Captured` passes a raw `CreateProcessW` command line, parsed by the target program. No implicit argv quoting, shell, or universal cross-platform `capture()`. `Captured` holds `stdout: list[u8]` and `exit_code: i64`; only stdout is captured (stderr is inherited). Nonzero child exit codes remain results, not OS errors.
- `defer { cleanup() }` (experimental) registers exactly one `void` expression in the **outer function body**, runs in reverse order on normal `ret`, `err`, `?`, and fallthrough. The deferred expression runs at exit (captures live local values), not at registration. Handle cleanup errors inside it with `??` or a helper; `?`, `match`, nested/loop defers, and multiple deferred statements are currently rejected. No cleanup on `panic`/`exit`. It is contextual syntax, not a new reserved keyword.
- `import "std/bytes"`: `bytes.new_buffer()` returns mutable `bytes.Buffer`, with `.append_byte(u8)`, `.append(slice[u8])`, `.append_text(str)`, `.ends_with(str)`, `.to_text()`, `.snapshot()`, `.clear()`, `.len()`; no encoding normalization or UTF-8 validation.
- `std/process`: `spawn(executable, args): !Child`; `.try_wait(): !option[i64]`, `.kill(): !void`, `.close(): !void` after reaping. Windows CreateProcessW/WaitForSingleObject(0); Linux fork/execve/wait4(WNOHANG). No stdout capture, PATH lookup, process-tree control or automatic reaping. Linux TCP sockets use CLOEXEC to avoid execve inheritance; callers must retain/reap canceled children. Windows kill() tolerates an already-finished child.
- `std/net`: synchronous blocking IPv4 TCP (`listen`, `connect`, `accept`, `read`, `write_some`, `write_all`, `close`); no DNS/TLS/async. Pure Qi `lib/http` provides a small GET/HEAD/POST HTTP/1.1 server with both blocking `serve` and experimental cooperative `serve_cooperative` (single-threaded readiness, bounded POST bodies). Experimental `lib/netpoll` provides nonblocking TCP readiness on Windows/Linux; neither package is in `std`. Cooperative HTTP callbacks must not block.
- Useful builtins: `println(str)`, `print(str)`, `eprintln(str)`, `eprint(str)`, `itoa(i64)`, `parse_i64(str): option[i64]`, `bytes(str): list[u8]`, `str_new(bytes.data, bytes.len)`, `extend(list[u8], str|list[u8])`, `assert(bool[, str])`, `host_os()` (low-level compatibility; prefer `os.platform()` in application code).
- System escape hatches: Linux `syscall(number, ...): i64`; Windows `extern "kernel32.dll" fun Name(...): i64` for raw pointer/int ABI. No floating-point Windows extern ABI. Use only when ordinary libraries cannot solve the task.
- Native assembly: `pub asm "./ops.asm" fun add(a: i64, b: i64): i64` statically links a native function. Feature-selected form: `asm "./sha.asm" requires("sha")` then `    "./avx2.asm" requires("avx2")` then `fun compress(...): void { /* Qi fallback */ }` (actual typed parameters required). Candidates are tried in source order; `requires` is contextual, and only `sha` and `avx2` are recognized. The CPU mask is detected once at startup via CPUID; AVX2 also checks OSXSAVE/XCR0. Both candidates and the fallback are built into PE/ELF; no dynamic linker. Each ASM file defines the function's original symbol name, automatically renamed internally to avoid conflicts; paths are relative to the declaring `.qi` file, and each shared file is linked once. Only `i64` parameters and `i64`/`void` results; internal ABI `rcx`, `rdx`, `r8`, `r9` then stack, `rax` return, 32-byte shadow space, 16-byte stack alignment, preserve nonvolatile registers. `qi check` validates files, instructions, symbols and types. The assembler has a restricted x86-64 subset (not yet SHA-NI encoding). ASM is unsafe: pointer/GC lifetimes and ISA claims remain the author's responsibility; no automatic pinning.
- C-string FFI boundary: `import "std/ffi"`, then `let buf = ffi.cstr(s)?` or `?? panic(...)`; pass `buf.data` to synchronous C calls. The result is a separate `list[u8]` ending in NUL; embedded NUL is rejected. Keep `buf` alive until the call returns. This is not a pinned/owned C allocation and cannot be retained by foreign code.
- Windows callbacks: `ptr(top_level_fun)` returns its raw code entry as `i64` (no closure/wrapper). Only i64/u8 parameters and i64/u8/void return; no methods, main, captured closures, float/aggregate ABI. `ptr(value.data)` converts a live raw data pointer to `i64` for native structs. ABI matching, object lifetime, owner-thread callback and GC safety remain the caller’s responsibility.

## Less common Qi features

- Function contracts: `pre condition` and `post condition` appear **after the return type and before `{`**; `result` names the returned value inside `post`.
- Invalid map/index/slice operations and invalid numeric casts emit diagnostics or runtime traps, not catchable exceptions. Binary comparisons do **not** order strings (`<` / `>` on `str` are unsupported); `==` / `!=` work. Compare bytes explicitly if needed.
- When working on library/compiler code, favor a focused end-to-end test and `qi check` over speculative scaffolding. Source and diagnostics are the final authority, not guesses in this document.
