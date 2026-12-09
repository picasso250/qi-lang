# Qi · Agent Quick Reference

Read this specification once, then start implementing. Use your best guess. Prefer compiler feedback over speculation.

Use `qi doc builtin` for predeclared identifiers and `qi doc std/<pkg> ...` for package APIs when needed. Read library implementations only when public signatures and diagnostics are insufficient. Do not exhaustively investigate the standard library before writing code.

Build early, iterate on concrete errors, and verify behavior with end-to-end tests.

## CLI

```text
qi check [--error-format=json] <file.qi | dir>...
qi lint [--exact-only] [--error-format=json] <file.qi | dir>... # advisory exact/near duplicate warnings
qi test [--filter text] [--emit-only] <file.qi | dir>
qi build [--target windows|linux] [-o out] <file.qi | dir>
qi run <file.qi | dir> [-- args...]
qi fmt [--check] <file.qi | dir>...
qi doc [--target windows|linux] builtin | std | std/<package>...
qi fetch [--pkg-cache PATH]
```

- `qi build` and `qi run` require `fun main()`; `qi test` runs `test "name" { ... }` (including `*_test.qi`; prefer real cross-module and E2E tests).
- Optional root `qi.json`: `{"deps":{"pkg":{"repo":"...","rev":"<40-hex>"}}}` (`qi fetch` caches under `<root>/.qi/pkg/`; `import "./pkg"` selects local).

## Syntax & Types

- Newline-terminated statements (**no `;`**), `#` comments, no ternary `?:`, no `while`.
- Keywords (20): `fun type enum extern asm test import pub let ret err if else for match break continue defer true false`.
- Functions & methods: `fun f(x: i64): i64 { ret x + 1 }`; `fun (p: Point) len(): i64 { ret p.n }`. Omit `: void` on void function/method/closure bodies (`fun hello() { ... }`); value returns, `!void`, function types, and `extern`/`asm` declarations require explicit return types. Non-`void` functions must explicitly `ret` on all paths. Local `let` bindings are reassignable and shadow outer names.
- Control flow: strict `bool` conditions; `if` expressions require `else`. Loops: `for cond { ... }`, `for i in 0..n { ... }` (half-open), `for x in coll { ... }`, `for k, v in m { ... }` (no tuple destructuring).
- Package constants: top-level `[pub] let name = expr` (optional scalar type) is a compile-time constant visible package-wide (scalars, `str`, other constants, layout queries, int/bool/str ops; no runtime calls, float arithmetic, or mutable values).
- Primitives: `i64`, `u8`, `u16`, `u32`, `bool`, `str`, `f32`, `f64`, `void`. Lossless `u8→u16→u32→i64` widening is implicit; `u8`/`u16`/`u32(x)` truncate low N bits; ordinary int math yields `i64`; no implicit int↔float or narrowing. Floats support `+ - * /` (no `%`, bitwise, or map keys); `parse_f32`/`parse_f64` return `option`.
- Compound assignments `+= -= *= /= %= &= |= ^= <<= >>=` evaluate target once (unsigned targets compute in `i64` and wrap to low 8/16/32 bits; shift counts 0..63; div/mod by zero traps).
- Strings & `str(x)`: immutable byte-indexed UTF-8 `str`; `s.len`, `s[i]: u8`, `s[a..b]`, `+`/`+=`, `'x'` byte char; string algorithms in `std/strings` (`strings.split(s, sep)`, `strings.trim(s)`, `strings.find(s, sub)` returns `option[i64]`); unsigned byte ordering `< <= > >=`. Explicit `str(x)` converts `str`, ints, floats, `bool`, `view[u8]` (raw byte copy, no UTF-8 check), `error`, or any type with `fun (x: T) str(): str`. Opt-in `f"hi {x}"` uses the same `str(x)` rules (`{{` escapes `{`; no format specifiers).
- Containers:
  - `list[T]`: `[]`, `xs.len`, `xs[i]`, `push(xs, v)`, `pop(xs): option[T]`, `truncate(xs, n)` (shrink only), `list_fill(n, v)`.
  - `view[T]`: explicit zero-copy read-only window (`view(xs)`, `xs[a..b]`, `view(s): view[u8]`); fixed range, follows owner growth, traps if read past owner length; no implicit conversions. `bytes(s)` copies into `list[u8]`.
  - `map[K, V]`: `{}`, `m.len`, `m[k]: option[V]`, `m[k] = v`, methods `m.has(k)`, `m.del(k)`, `m.keys()`. Empty `[]`/`{}`/`none` require type context.
- Structs & enums: `type P { ... }` (one `field: Type` per line; construct all fields `P { x: 1, y: 2 }`). `enum E { ... }` (**one variant per line, no commas**; unit, `Tuple(T)`, or `Struct { a: A }`; recursive allowed). Exhaustive `match` arms: `E.V(x) => expr` or `=> { stmts }` (or single `ret`/`err`/`break`/`continue`/assign); unit variants may share an arm `E.A | E.B => expr`. `option[T]` uses `some(v)`/`none`.
- First-class `fun(A): R` and read-only value-capture closures `fun(x: i64): i64 { ret x + n }`.
- Explicit Tier-2 generics: `type Box[T] { v: T }`, `fun id[T](x: T): T { ret x }`. **Always pass `[T]` explicitly** (`Box[str]`, `id[i64](1)`). No inference, traits, generic methods, generic enums, or closures inside generic functions.
- Contracts & `defer`: `pre cond` / `post cond` (`result` = return value) sit between return type and `{`. `defer { expr() }` takes one expression (no unhandled results, `?`, `match`, loops, or branches) at outer function scope and runs LIFO on `ret`/`err`/`?` (not `panic`/`exit`).

## Errors (`!T` & `error`)

- Open `!T`: `fun load(p: str): !str` succeeds with `ret val` (bare `ret` for `!void`) and fails with `err MyErr.Bad(p)`.
- **`!T` is a return contract only** (including `fun(): !T`). Consume every fallible call immediately via `?`, `? { ... }`, `??`, `match call() { ok(v) => ... err(e) => ... }`, or `ret call()`. No bare calls, `let x = call()`, `!T` fields/params/containers, or `!!T`.
- **Typed error arms & selective recovery**: in `!T` `match`, `err(e: MyError) => ...` binds the concrete error before a catch-all `err(e) => ...` (typed arms alone do not exhaust `!T`). Inline `read(p)? { FileErr.NotFound(_) => "{}" }` recovers named enum variants and propagates the rest.
- `error` is first-class (store, pass, re-raise via `err e`) with `.is(MyErr)`, `.as(MyErr): option[MyErr]`, and lazy `str(e)` (calls receiver `str(): str` if defined, else fallback text). `??` is lazy fallback on `option` or `!T` (`call() ?? default` / `?? ret ...` / `?? panic(...)`).

## Packages, `std/` & Builtins

- Modules: extensionless `import "path/name"` resolves `path/name.qi` or `path/name/` (both = error; same for `std/` and cached dep submodules). Directory modules own immediate selected `.qi` files (no file in two modules). Export with `pub`. File-scope imports may appear anywhere (`qi fmt` hoists them). `*_windows.qi`/`*_linux.qi` auto-select by `--target`.
- Shipped `std/` packages (`qi doc std` lists packages and one-line summaries; **`qi doc std/<pkg>`** gives exact signatures):
  `std/fs`, `std/path`, `std/io`, `std/os`, `std/gc`, `std/bytes`, `std/strings`, `std/time`, `std/net`, `std/process`, `std/flag`, `std/sort`, `std/encoding/json`, `std/encoding/csv`, `std/encoding/base64`, `std/encoding/utf16`, `std/encoding/binary`, `std/compress/flate`, `std/compress/gzip`, `std/archive/zip`, `std/archive/tar`, `std/crypto/sha256`, `std/hash/crc32`, `std/ffi`.
- Key OS/CLI rules: process args come from `os.args(): list[str]` (e.g. `flag_set.parse(os.args()[1..])`; there is no global `argv`), platform/pid from `os.platform()`/`os.pid()`, and filesystem operations from `std/fs` (`fs.exists`/`read_all`/`write_all`/`is_dir`/`list_names`/`remove`). Prefer `process.capture(exe, args, max_bytes, timeout_ms): !process.Captured` (`stdout: list[u8]`, `exit_code: i64`); `process.run`/`spawn`/`capture` take an explicit executable path and args excluding argv[0]. Raw platform-specific capture: `os.capture_argv(exe, argv, max_bytes, timeout_ms)` / `os.capture_command_line(exe, cmdline, max_bytes, timeout_ms)`.
- Global builtins: `print`/`println`/`eprint`/`eprintln`, `parse_i64` (`option[i64]`), `bytes(str)`, `str(x)`, `push`, `extend(dst: list[T], src: view[T] | list[T])` (also `str` into byte lists), `list_fill`, `assert(bool[, str])`, `panic(str)`, `exit(i64)`.
- Unsafe native interfaces (`asm`, `extern`, `syscall`, `std/ffi`, `ptr`, `sizeof`/`alignof`/`offsetof`, struct layout & callbacks): see `docs/UNSAFE_FFI.md`.
