# Qi AI Spec (Open !T, after M10)

> Use `qi check` for diagnostics and `qi test` to run native tests.

## 1. CLI Workflow

```text
qi check <file.qi | pkg_dir>...
qi test  [--filter substr] [--emit-only] [-o out] <file.qi | pkg_dir>...
qi build [--target windows|linux] [--std-root dir] [-o out] [--asm out.asm] <file.qi | pkg_dir>...
qi fmt   [--check] [--stdout] <file.qi | pkg_dir>...
```

- `qi check`: checks files/packages without `main`. Prints `OK` (exit 0) or up to 15 diagnostics (line, span, types, decl, hint; exit 1). `--error-format=json` emits JSON.
- `qi test`: compiles and runs matching `test "..." { ... }` blocks natively (including `*_test.qi` in dirs), verifies full completion (catches early `exit(0)`), and cleans up. Zero matches exits 1. Cross-target needs `--emit-only`.
- `qi build`: requires `fun main(): void`, skips `*_test.qi`, strips `test` blocks, and emits deterministic Windows PE32+ (8 MiB stack) or static zero-libc Linux ELF64 with conservative Mark-and-Sweep GC.
- **M10 failure diagnostics:** integer `/` and `%` with divisor `0`, and `i64::MIN / -1` or `% -1`, exit `1` with `RUNTIME ERROR: ... at file:line:col`. Bounds checks for `list`, `slice` and `str`, plus invalid float-to-integer casts, also report source location and exit `1`. These are **explicit checks**, not a general exception handler or stack trace. `qi check` rejects excessive delimiter nesting (over 256, `E0120`), excessive tokens on one source line (over 4096, `E0120`), and diagnoses unclosed delimiters at their opener (`E0121`) while still attempting normal error recovery. Floating-point division by zero follows IEEE 754 instead.
- `qi fmt`: canonical 4-space indent, single spaces around binary ops, none in `-x`/`!x`, `0..n`, `a: T`, `f(a, b)`, `x[i]`; verbatim comments; CRLF→LF; blank runs collapsed; token text untouched. `--check` prints `needs formatting: <path>` (exit 1) or `OK`; `--stdout` prints one file; syntax errors leave files untouched.

## 2. Syntax Rules

- Statements end at newlines (`;` is a lex error `E0006`). Comments start with `#`.
- Keywords are `fun type enum extern test import pub let ret if else for match break continue true false`. `as` follows an import path. `pre` and `post` introduce contracts in the function header; they are contextual identifiers, not reserved keywords. `return`, `while`, `new` are rejected.
- Explicit types on function parameters, return types, struct fields, and optional `let x: Type = expr`.
- Every non-`void` function must explicitly `ret <expr>` on all control paths (`E0205`). Do not call `main()`.
- Lexical block scoping: inner `let x = ...` shadows outer `x` without mutating it.
- Any number of parameters per function or method. `u8` widens to `i64`; literals 0..255 fit a `u8` context; other `i64` values need explicit `u8(x)` (low eight bits).
- Memory: portable single-threaded conservative Mark-and-Sweep GC (no `free` or `gc()`).

## 3. Types and expressions

- Primitives: `bool` (`true`/`false`), `i64`, `u8`, `f32` (IEEE 754 binary32), `f64` (IEEE 754 binary64), `str` (immutable: `s.len`, bounds-checked read-only `s[i]: u8` and `s.data[i]: u8`, slice `s[a..b]`, `s1 + s2`, chars `'a'`/`'\n'`), `void`. Writing `s[i]` is `E0317` (use `list[u8]` + `str_new`).
- **M7 floats:** `1.25`, `0.5`, `1e-3`, `2.0e+4` are decimal floating literals (default `f64`, or `f32` in an `f32` expected context such as `let x: f32 = 0.1` / `f32(0.1)`); `-0.0` preserves its sign. Integer literals remain integers (`let x: f32 = 3` is `E0304`); `0..n` stays a range. No literal suffix or implicit integer/float or `f32`/`f64` conversion. Float literals are correctly rounded to nearest/even at their final width (direct `f32` rounding, not via `f64`), including subnormals; nonzero literal overflow and decimal tokens over 2048 bytes are `E0008`, malformed exponent `E0009`.
- **Float ops:** `+ - * /`, unary `-`, `+=`/`-=`, and `== != < <= > >=` on matching floating types. IEEE 754 semantics: division by zero gives infinities/NaNs, `NaN != NaN`, every ordered comparison with NaN is false, and `+0.0 == -0.0`. `%`, bitwise/shift operators and float conditions are rejected. Float fields, `list`/`slice`, `option`/`result`, enum payloads, closures, arguments, returns and nested comparisons work; float types (including nested float-bearing enums) are **not valid map keys** (`E0316`).
- **Numeric casts:** `f32(i64|u8|f32|f64)`, `f64(i64|u8|f32|f64)`, `i64(f32|f64)`; conversions to floating-point use round-to-nearest/even. `i64(float)` truncates toward zero, including negative values; NaN, infinity and out-of-range values print `RUNTIME ERROR: float outside i64 range` and exit 1. `u8(float)` is not supported. Explicit `f32`↔`f64` casting is required even when widening.
- **Float text and bits:** `parse_f32(str): option[f32]`, `parse_f64(str): option[f64]` accept a signed ASCII decimal (including integers/exponents), and signed `inf` / `nan` (lowercase); invalid/overflow returns `none`, with no whitespace trimming. `format_f32(f32): str` / `format_f64(f64): str` emit the **exact decimal value of the stored binary float**, not a shortest-roundtrip string; finite integers include `.0`, signed zero is preserved, NaN/Inf use lowercase. `f32_bits(f32): i64`, `f64_bits(f64): i64`, `f32_from_bits(i64): f32`, `f64_from_bits(i64): f64` expose raw IEEE bit patterns (`f32` uses low 32 bits). Text routines are linked only if used.
- `str` methods (fresh results; literals allowed): `contains`, `starts_with`, `ends_with` (empty matches), `find(sub): option[i64]` (`some(0)` for `""`), `trim` (space/tab/CR/LF), `split(sep): list[str]` (`""` splits bytes).
- Loops (`break`/`continue` allowed): `for cond { ... }`; half-open `for i in 0..n { ... }` (`i: i64`, bounds once, fresh binding per iter); `for x in coll { ... }` on `list[T]`/`slice[T]` (`x: T`) or `str` (`x: u8`; length snapshotted, data reloaded so `push` is safe); **`for k, v in m { ... }` on `map[K,V]`** (`k: K`, `v: V`; two distinct local bindings, no tuple). `in` is contextual (`for in_word > 0` stays conditional). Map pair iteration evaluates `m` once, visits occupied hash slots in unspecified order (O(capacity) time / O(1) extra space, no entries copied); binding `v = ...` does not call `m.set`, although mutating a referenced struct still affects that object. If the map is mutated while iterating, which entries are visited is unspecified; iteration still terminates and is memory-safe (old backing arrays remain GC-rooted). `for true` without a `break` targeting it satisfies `E0205`. `if` expr requires `else` (supports `else if`, value or `ret`/`break`/`continue` per branch). Conditions must be `bool`. `argv: list[str]` has exe path at `0`.
- Ops: `+ - * / %`, `& |`, `<< >>`, `< <= > >= == !=`, `! && ||`. `+=`/`-=` on writable `i64`/`f32`/`f64` locals/fields/list elements (matching float operands; `i64` accepts `u8`) and `str += str`; target/index evaluated once. Bytes: `b = u8(b + x)`. `0x` hex allowed; `-9223372036854775808` / `-0x8000000000000000` is min `i64` (bare magnitude is `E0005`).
- Builtin parametric types (prelude names, not keywords):
  - `list[T]`: bounds-checked `xs[i]`/`xs[i] = v`, `xs.len`, `push(xs, v)`, empty `[]`, pre-filled `list_fill(n, val)` (e.g. `list_fill(n, none)`).
  - `slice[T]`: read-only zero-copy view (`xs[a..b]`, `xs[a..]`, `xs[..b]`, `xs[..]`, bounds-checked, end-exclusive; range on `str` returns `str`).
  - `map[K, V]`: GC hash table, empty `{}`, `m.len`, `m.set(k, v)`, `m.get(k): option[V]`, `m.has(k): bool`, `m.del(k): bool`, `m.keys(): list[K]` (unspecified order). `K` must be immutable (`E0316` for structs/lists/slices/maps/`fun`).
  - `[a, b]` and `{k: v, ...}` accept newlines and trailing commas. Expected types flow into nested `[]`/`{}`/`none`/`ok`/`err`/`0..255`; without context, the first entry sets types; empty literals need context (`E0403`); duplicate map keys keep last value.
  - `option[T]`: `some(v)` / `none`; `!T`: `ret value` for success and `err error_value` for failure (ordinary `match` uses `ok(v)` / `err(e)`). `result[T,E]` and contextual `ok` / `err` remain available only for migrating older code.
- User types: `type Name { f: T ... }` (full-field literal `Name { f: e }`: `E0204` missing, `E0309` unknown, `E0404` dup); `enum Name { Unit, Tuple(T), Struct { a: A } }` (recursive tagged union).
- Strict `bool` on `if`/`for`/`&&`/`||`/`!`/`assert`. Value `==`/`!=` works on scalars, `str`, structs, enums, `option`, `result`; rejected on `void`, `list`, `slice`, `map`, `fun` (`E0313`).
- Function types `fun(A, B): R` and value-capture closures `fun(x: i64): i64 { ret x + base }` (explicit types; writing captured names is `E0317`; `main`/builtins/externs/private imports cannot be taken as values; call expressions directly: `cbs[0](x)`).

## 4. Packages, Exhaustive `match`, `?` & Receiver Methods

- **Folder-as-Package**:
  - All `*.qi` files in a folder share one package namespace; declarations are private unless prefixed with `pub` (`pub fun`, `pub type`, `pub enum`, `pub extern`).
  - Import another package folder with `import "rel/pkg"` (alias = last segment; `as` only when two folders share a name). Access exports via `pkg.fn(...)`, `pkg.Type { ... }`, `pkg.Enum.Variant`, and `pkg.Type` in annotations.
  - Circular imports are `E0501`, missing/empty dirs `E0502`, duplicate aliases `E0503`, private cross-package access `E0504`.
- **M9.1 installed standard-library resolution:** `import "std/fs"`,
  `import "std/os"` and `import "std/flag"` use `std/` installed adjacent to the
  compiler's parent directory, or the directory specified by `--std-root PATH`.
  The `std/` prefix is reserved and does not fall back to a local project folder.
  Common `.qi` files plus `*_windows.qi` / `*_linux.qi` target-specific
  files share one package namespace; `--target` selects the correct variant
  even when cross-compiling. For platform-specific tests both
  `*_windows_test.qi` and `*_test_windows.qi` (likewise Linux) are recognized
  and always excluded from production `qi build`. Prefer the former spelling.
  These packages remain experimental.
- **`match`** works as an expression (`ret match e { ... }`, `let v = match e { ... }`) or statement (`match e { ... }`) over `enum`, `option[T]`, `!T` (and legacy `result[T, E]`), and `bool`:
  - Patterns: `Enum.Unit`, `Enum.Tuple(x)`, `Enum.Struct { a, b }` (and `alias.Enum.Variant`), `some(x)`, `none`, `ok(v)`, `err(e)`, `true`, `false`, `_`.
  - After `=>`, write a value, a statement block, or a single `ret`/`err`/`break`/`continue`/assignment (`=`, `+=`, `-=`); a map literal is a value. A branch that exits on every path fits any peer type in `match` or `if`. An exhaustive match whose arms all return satisfies the function’s return check.
  - Missing variants are `E0401` (lists full variant payload shapes); duplicate/unreachable arms are `E0402`.
- **`?`**: in a function or closure returning `option[U]` or `!U` (legacy `result[U, E]` supported), `expr?` unwraps `some`/`ok` and on `none`/`err` returns that wrapper (`post` still runs). The other wrapper, a plain value, or a mismatched `result` error is `E0406`. Any other return type is `E0405`.
- **Interpolated strings:** opt in with `f"hello {name}, n={count}"`; ordinary `"{name}"` is literal. Interpolation holes use normal Qi expressions (`m["key"] ?? 0`, arithmetic, calls); evaluate each hole exactly once, left to right. Supported hole values: `str`, `i64`, `u8`, `bool`, `f32`, `f64`; others require explicit conversion (`E0304`). `{{` and `}}` escape literal braces. Normal string escapes (`
`, `	`, `\`, `\"`) apply to the literal pieces. There are no formatting specifiers (`:.2f`) or automatic object-to-string conversions. `qi fmt` preserves the full interpolated string and its inner quotes.
- **Selective error recovery:** Inside a function returning open `!T`, use `let x = operation()? { ErrorType.NotFound(path) => fallback_value }`. The scrutinee must itself return open `!T`; only explicitly named nominal enum variants may appear as patterns. On success the operation's `T` value is returned; matching failures use a typed `T` fallback or an explicitly terminating `ret`/`err`; **all unmatched errors propagate unchanged, including the original type, payload, and message**. Multiple patterns are allowed. There is no implicit catch-all (`_` is rejected), and a non-terminating handler block is rejected. Plain `operation()?` still propagates every failure. Existing `match` is used for full explicit handling.
- **Map indexing:** `m[k]` on `map[K,V]` returns `option[V]` (`none` for missing keys); `m[k] = v` inserts/overwrites. Key and value types are statically checked. Map `+=` / `-=` indexing is deliberately unsupported. Existing `m.get(k)` and `m.set(k,v)` remain valid.
- **Open, first-class `!T` (current preferred error model):** `!T` is a tagged success-or-failure value; it is valid in function returns, local annotations, parameters, struct fields, `list[!T]`, and `option[!T]`. A function signature is stable even if the implementation adds a new source of failure. `!T` is represented internally as `result[T, error]`, but source-level `result[T,E]` is **legacy compatibility syntax** and should not be used for new APIs. The previous whole-program inferred closed error sets were removed.
- **Creating and propagating failures:** `fun load(): !str { ret "ready" }` automatically returns success. `err MyError.Bad` is a terminating statement (only in a `!T` function), preserving the nominal error type and payload. It can appear in `if` / `match` branches and after `??` (e.g. `parse_i64(s) ?? err ParseError.Bad`). The obsolete `ret fail(...)` pseudo-call is rejected (`E0114`). In `!void`, bare `ret` succeeds. `let x = read()?` propagates a failure with `?`, and returning another `!T` directly forwards it. When a legacy `result[T,E]` is propagated with `?` into `!T`, its `E` is boxed once as an open `error`. Already-open errors are passed through without reboxing.
- **Handling and inspecting:** `match v { ok(x) => ...; err(e) => ... }` covers every `!T` (the error arm is not enumerated by type). An `error` value has `e.message(): str` (default `Type.Variant` for enums, original text for string errors), `e.is(ErrorType): bool`, and `e.as(ErrorType): option[ErrorType]`; the latter recovers the original value, including enum payload. These are intrinsic, statically checked operations; `e.as` cannot name a private external type. Default messages do not serialize payload fields; call `e.as(Type)` and the type's ordinary `message()` method for application-specific formatting.
- **Tradeoff:** compilation does not enforce exhausting *every future error source* across module boundaries. Code that needs to branch on specific cases should work with a named error enum and an exhaustive `match` on that enum after `e.as(Type)`; no inferred set silently changes the public signature. There is no general exception handler or hidden recovery.
- **`??`**: below `||`, right-associative. Left must be `option[T]` or `result[T, E]` (`E0313`). `some`/`ok` yields `T` and skips the RHS; `none`/`err` evaluates a value in context `T` (`[]`, `{}`, `none`, `ok`, `err`, `0..255`), or one `ret`/`break`/`continue`, or `panic`. A bad value is `E0304`. `a ?? b + c` means `a ?? (b + c)`.
- **Receiver methods** (Go-style static dispatch, no inheritance, no overloading):
  `pub fun (p: Point) sum(): i64 { ret p.x + p.y }` → call as `p.sum()`. Method names cannot collide with struct fields (`E0201`).
- **Function contracts (D):** Write `pre` / `post` clauses **together before the opening `{`**, following the return type. `pre` checks entry conditions and `post` checks every return path (including early `ret` and `?` propagation). Expressions must have type `bool`; `result` in `post` refers to the return value unless a parameter shadows it. Violations print `CONTRACT VIOLATION (pre)` or `(post)` and exit 1. Both are contextual identifiers, so parameter names like `pre` and `post` are valid. Old clause spellings `requires` / `ensures`, or moving `post` after `}`, are rejected with `E0114` migration diagnostics.

```qi
fun clamp_add(a: i64, b: i64): i64
    pre a >= 0
    pre b >= 0
    post result >= a && result >= b
{
    ret a + b
}
```

## 5. Builtins & System Escape Hatches

`u8(i64|u8): u8`, `i64(i64|u8|f32|f64): i64`, `f32(i64|u8|f32|f64): f32`, `f64(i64|u8|f32|f64): f64`, `list_fill(i64, T): list[T]`, `str_new(ptr_u8, i64): str` (e.g. `str_new(buf.data, buf.len)`), `print(str)` / `eprint(str)` (stderr) omit `\n`; `println(str)` / `eprintln(str)` append `\n`; `itoa(i64): str`, `assert(bool[, str])`, `exit(i64)`, `push(list[T], T)`, `extend(list[u8], list[u8]|str)`, `bytes(str): list[u8]`, `str_slice(str, i64, i64): str`, `embed("rel/path"): list[u8]`.

OS primitives: `host_os(): str` (`"windows"`/`"linux"`), `file_exists(str): i64` (`1`/`0`), `read_file(str): list[u8]`, `write_file(str, list[u8]): i64` (bytes written or `-1`), `os_pid(): i64`, `os_is_dir(str): i64` (`1`/`0`), `os_list_dir(str): list[str]`, `os_remove(str): i64` (`0`/`-1`), `os_run(path: str): i64` (run executable path, return exit code or `-1`).

Native OS escape hatches (pass raw pointers via `.data`):
- **Windows**: `extern "user32.dll" fun MessageBoxA(hwnd: i64, text: i64, cap: i64, flags: i64): i64` (PE IAT, `i64`/raw ptr/`void` only; floating extern arguments/returns are rejected `E0107`/`E0106`, since the external XMM ABI is not yet supported; Windows externs are rejected on Linux).
- **Linux**: `syscall(nr [, a1..a6]): i64` (1–7 `i64`/raw ptr args, omitted regs zeroed; direct x86-64 `syscall` on Linux, runtime trap on Windows so `if host_os() == "linux" { syscall(...) }` builds everywhere).

`parse_i64(s: str): option[i64]` parses optional `-` + ASCII decimal digits; invalid text or 64-bit signed overflow returns `none`.

`panic(msg: str): never` prints `PANIC (<file>:<line>): <msg>` and exits `1`. Its `never` type fits any branch (`none => panic("x")`, `if ok { v } else { panic("x") }`, `fun f(): i64 { panic("todo") }`); a `panic` behind `&&`/`||` or in an `assert` message does not satisfy `E0205`.

Build a string in a loop by appending bytes or chunks to one list, then copying the finished buffer once:

```qi
let buf: list[u8] = []
extend(buf, "value=")
extend(buf, itoa(42))
push(buf, 10)
let text = str_new(buf.data, buf.len)
```

### M8 experimental `lib/net` package

- Synchronous blocking IPv4 TCP is provided by the **ordinary Qi folder package**
  `lib/net/` (import relative to the caller, e.g. `import "../../lib/net"`). This
  package is experimental and requires **explicit** socket `.close()` calls.
- `net.listen(ip: str, port: i64): !net.TcpListener` supports
  port `0` for a dynamically chosen listener port; use `listener.local_port()`
  and `listener.accept()` to get `net.TcpStream`.
- `net.connect(ip: str, port: i64): !net.TcpStream` requires a
  dotted-decimal IPv4 literal (no DNS).
- `stream.read(buf: list[u8]): !i64` fills up to `buf.len` bytes,
  where successful `0` **means EOF**. It rejects empty buffers. `stream.write_some(data:
  slice[u8]): !i64` permits partial writes; use
  `stream.write_all(data: slice[u8]): !void` for complete writes.
  `buf[..]` makes a zero-copy slice of a `list[u8]`.
- `net.Error` exposes structured categories and `.message()`. Handles are plain
  copyable structs with **no automatic destructor**; don't copy and double-close
  them. `__net_tcp_*` functions are unstable internal glue; application code
  should only use the `net` package. See `lib/net/README.md` for examples.
- No TLS, DNS, UDP, IPv6, HTTP, timeouts, non-blocking IO or async in M8.

## 6. Diagnostics Reference

JSON diagnostics include `code`, `severity`, `file`, `line`, `col`, `end_col`, `message`, `expected`, `found`, `def`, `hint`.

Key codes: `E0005` out-of-range integer, `E0008` float literal overflow/size, `E0009` malformed decimal float, `E000x` lex, `E01xx` parse, `E0201` duplicate decl/method-field clash, `E0203` unknown type, `E0204` missing struct field / missing main, `E0205` missing return (functions, closures, and `for true` only when that loop has a `break`), `E0301` non-bool cond, `E0304` type mismatch, `E0306` undefined var, `E0309` unknown field/variant, `E0310` invalid index/iterate/range operand, `E0311` call/method/function-value error, `E0312` builtin error, `E0313` binary op / `??` / non-comparable (including `fun`), `E0316` non-hashable map key (including `fun`), `E0317` read-only assignment (slice/map/`str`, captured variables), `E0401` non-exhaustive match, `E0402` duplicate/unreachable arm, `E0403` cannot infer `none`/`ok`/`err`/`[]`/`{}`, `E0404` duplicate field init, `E0405`/`E0406` invalid `?`, `E0501` cyclic import, `E0502` missing package, `E0503` duplicate alias, `E0504` private symbol access.

## 7. Canonical Example

```qi
import "geom"

enum Expr {
    Int(i64)
    Add { lhs: Expr, rhs: Expr }
}

fun (e: Expr) eval(): i64 {
    ret match e {
        Expr.Int(n) => n
        Expr.Add { lhs, rhs } => lhs.eval() + rhs.eval()
    }
}

# Legacy compatibility example; new error-handling APIs should use !T.
fun divide(a: i64, b: i64): result[i64, str] {
    if b == 0 {
        ret err("division by zero")
    }
    ret ok(a / b)
}

fun calc(a: i64, b: i64): result[i64, str] {
    let q = divide(a, b)?
    ret ok(q + 1)
}

test "Qi showcase" {
    let e = Expr.Add { lhs: Expr.Int(40), rhs: Expr.Int(2) }
    assert(e.eval() == 42, "eval == 42")
    let cache: map[Expr, i64] = {}
    cache.set(e, e.eval())
    assert(cache.get(e) == some(42), "immutable enum map key")
    let p = geom.Point { x: 10, y: 32 }
    assert(p.sum() == 42, "cross-package pub method")
    let expected: result[i64, str] = ok(6)
    assert(calc(10, 2) == expected, "? propagation")
}
```
