# Qi · Agent Quick Reference

Read this specification once, then start implementing. Prefer compiler feedback over speculation.

Use `qi doc std/<pkg>` to look up APIs when needed. Read library implementations only when public signatures and diagnostics are insufficient. Do not exhaustively investigate the standard library before writing code.

Build early, iterate on concrete errors, and verify behavior with end-to-end tests.

## CLI

```text
qi check [--error-format=json] <file.qi | dir>...
qi lint [--exact-only] [--error-format=json] <file.qi | dir>... # advisory exact/near duplicate warnings
qi test [--filter text] [--emit-only] <file.qi | dir>
qi build [--target windows|linux] [-o out] <file.qi | dir>
qi run <file.qi | dir> [-- args...]
qi fmt [--check] <file.qi | dir>...
qi doc [--target windows|linux] std/<package>
qi fetch [--pkg-cache PATH]
```

- `qi build` and `qi run` require `fun main()` (or explicit `fun main(): void`); run compiles a temporary native executable, inherits stdio/cwd/env, forwards arguments after `--` and returns its exit status; `qi test` runs `test "name" { ... }` (including `*_test.qi`). Prefer real cross-module integration and E2E workflows; test blocks are not limited to unit tests.
- Optional root `qi.json`: `{"deps":{"pkg":{"repo":"...","rev":"<40-hex>"}}}` (`qi fetch` downloads offline cache `<root>/.qi/pkg/`; `import "./pkg"` disambiguates a local dir).

## Syntax & Types

- Newline-terminated statements (**no `;`**), `#` comments, no ternary `?:`, no `while`.
- Keywords (20): `fun type enum extern asm test import pub let ret err if else for match break continue defer true false`.
- Functions & methods: `fun f(x: i64): i64 { ret x + 1 }`; `fun (p: Point) len(): i64 { ret p.n }`. Omit the return annotation for a void body: `fun hello() { println("hi") }`; explicit `: void` is equivalent. Applies to named functions, methods and closures with bodies. No inference: value returns and `!void` require explicit annotations; function types and bodyless extern/asm declarations retain explicit return types. Non-`void` functions must explicitly `ret` on all paths. Local `let` bindings may be reassigned; inner declarations shadow outer names.
- Control flow: strict `bool` conditions; `if` expressions require `else`. Loops: `for cond { ... }`, `for i in 0..n { ... }` (half-open), `for x in coll { ... }`, `for k, v in m { ... }` (no tuple destructuring).
- Package bindings: top-level `let name = expression` (optional scalar type annotation, optional `pub`) is a compile-time constant, visible throughout the package; no runtime calls or mutable values. Supports scalar/str literals, constant references (including forward and imported public names), layout queries, integer/boolean/string operators and float literals/signs (not float arithmetic). No runtime initialization or new GC roots.
- Primitives: `i64`, `u8`, `u16`, `u32`, `bool`, `str`, `f32`, `f64`, `void`. Integer literals default to i64; fitting literals use context. Lossless u8→u16→u32→i64 widening is implicit; u8/u16/u32(x) explicitly truncate low N bits. Ordinary integer arithmetic yields i64; ints do not implicitly become floats; floats have `+ - * /` (no `%`, bitwise, or map keys); `parse_f32`/`parse_f64` return `option`, `format_f32`/`format_f64` emit exact stored decimals.
- Compound assignments `+= -= *= /= %= &= |= ^= <<= >>=` evaluate the target once. On unsigned targets RHS is any integer; compute as i64 then store low 8/16/32 bits. Shift counts must be 0..63; division/remainder by zero fail. Ordinary assignment forbids implicit narrowing.
- Strings: immutable byte-indexed UTF-8 `str`; `s.len`, `s[i]: u8`, `s[a..b]`, `+`/`+=`, `'x'` byte char; methods `contains`, `starts_with`, `ends_with`, `find` (`option[i64]`), `trim`, `split`. String comparisons `== != < <= > >=` use unsigned byte lexicographic order, shorter prefix first. Opt-in interpolation: `f"hi {x}"` (same conversion as `str(x)`; `{{` escapes `{`; no format specifiers).
- Explicit `str(x)`: string identity, integer/float/bool text, raw byte view copy, or a declared receiver method `fun (x: T) str(): str` (static dispatch, ordinary visibility). Interpolation uses the same rules. Other types fail to compile; no implicit conversion except explicit f-strings.
- Containers:
  - `list[T]`: `[]`, `xs.len`, `xs[i]`, `push(xs, v)`, `pop(xs): option[T]`, `truncate(xs,n)` (shrink only, clears removed slots), `list_fill(n, v)`.
  - `view[T]`: explicit zero-copy read-only window: `view(xs)`, `xs[a..b]`, `view(s): view[u8]`; `view(v)` returns v. Fixed range, follows owner buffer on growth; reads beyond current owner length fail. No implicit conversions. `bytes(s)` copies into a mutable list; `str(view[u8])` copies raw bytes into an immutable string (no UTF-8 validation); `s[a..b]` returns str.
  - `map[K, V]`: `{}`, `m.len`, `m[k]: option[V]`, `m[k] = v`, methods `m.has(k)`, `m.del(k)`, `m.keys()`. Empty `[]`/`{}`/`none` need type context.
- Structs & enums: `type P { ... }` (one `field: Type` per line; construct with all fields `P { x: 1, y: 2 }`). `enum E { ... }` (**one variant per line, no commas**; unit, `Tuple(T)`, or `Struct { a: A }`; recursive allowed). Exhaustive `match` arms: `E.V(x) => expr` or `=> { stmts }` (or single `ret`/`err`/`break`/`continue`/assign). `option[T]` uses `some(v)`/`none`. In ordinary match, unit variants of the same enum can share an arm: `E.A | E.B => expr`. No payload bindings or wildcards in alternatives; all alternatives count toward duplicate/exhaustiveness checks.
- First-class `fun(A): R` and value-capture closures `fun(x: i64): i64 { ret x + n }` (captures are read-only).
- Explicit Tier-2 generics: `type Box[T] { v: T }`, `fun id[T](x: T): T { ret x }`. **Always pass `[T]` explicitly** (`Box[str]`, `id[i64](1)`). No inference, traits, generic methods, generic enums, or closures inside generic functions.
- Contracts & `defer`: `pre cond` / `post cond` (`result` = return value) go between return type and `{`. Experimental `defer { expr() }` takes one expression (ordinary return values discarded; unhandled results forbidden) in the outer function body only (runs LIFO on `ret`/`err`/`?`, not `panic`/`exit`; no `?`/`match`/loops/branches inside).

## Errors (`!T` & `error`)

- Prefer open `!T`: `fun load(p: str): !str` succeeds with `ret val` (bare `ret` for `!void`) and fails with `err MyErr.Bad(p)`.
- **`!T` is a return contract only** (including `fun(): !T`). Every fallible call must be consumed immediately via `?`, `? { ... }`, `??`, `match call() { ok(v) => ... err(e) => ... }`, or direct `ret call()` with the same contract. No bare calls, `let x = call()`, `!T` fields/params/containers, or `!!T`.
- **Typed error arms**: in open `!T` matches, `err(e: MyError) => ...` matches the exact concrete error type and binds its original value. Put typed arms before catch-all `err(e)`; typed arms alone never exhaust the open error set. Duplicate types and typed arms after catch-all are rejected.
- **Selective recovery**: `read(p)? { FileErr.NotFound(_) => "{}" }` handles named enum variants only (no wildcard); unmatched errors propagate unchanged.
- `error` is a first-class value (store, pass, re-raise via `err e`) with `.is(MyErr)`, `.as(MyErr): option[MyErr]`, `str(e)` (lazily dispatches to the original value's zero-argument `str(): str` method; if absent, fallback text: raw string, enum variant or type name).
- `??` is lazy fallback on `option` or `!T`/`result` (`call() ?? default` or `?? ret ...` / `?? panic(...)`). Legacy `result[T, E]` still compiles for old code (never discard in statements; `result[T, error]` is internal).

## Packages, `std/` & Builtins

- Modules: extensionless `import "path/name"` resolves either `path/name.qi` or directory `path/name/` (both exist = error); same rule for std and cached dependency submodules. Directory modules own their immediate selected .qi files; a source cannot belong to two modules. Export with `pub`. Imports may appear anywhere at file scope; `qi fmt` hoists them. Target files `*_windows.qi` / `*_linux.qi` auto-select by `--target`.
- Shipped `std/` packages (use **`qi doc std/<pkg>`** for exact signatures):
  `std/fs`, `std/path`, `std/io`, `std/os`, `std/gc`, `std/bytes`, `std/strings`, `std/time`, `std/net`, `std/process`, `std/flag`, `std/sort`, `std/encoding/json`, `std/encoding/csv`, `std/encoding/base64`, `std/encoding/utf16`, `std/encoding/binary`, `std/compress/flate`, `std/compress/gzip`, `std/archive/zip`, `std/archive/tar`, `std/hash/sha256`, `std/hash/crc32`, `std/ffi`.
- Key OS/CLI rules: process args come from `os.args(): list[str]` (e.g. `flag_set.parse(os.args()[1..])`; there is no global `argv`), platform/pid from `os.platform()`/`os.pid()`, and filesystem operations from `std/fs` (`fs.exists`/`read_all`/`write_all`/`is_dir`/`list_names`/`remove`). Subprocess stdout capture is platform-explicit: Linux `os.capture_argv(exe, argv, max_bytes, timeout_ms)` vs Windows `os.capture_command_line(exe, cmdline, max_bytes, timeout_ms)` (both return `!os.Captured` with `stdout`/`exit_code`).
- Global builtins: `print`/`println`/`eprint`/`eprintln`, `parse_i64` (`option[i64]`), `bytes(str)`, `str(x)`, `push`, `extend(dst: list[T], src: view[T] | list[T])` (same element type; str also accepted for byte lists), `list_fill`, `assert(bool[, str])`, `panic(str)`, `exit(i64)`.
- Unsafe native interfaces (`asm`, `extern`, `syscall`, `std/ffi`, `ptr`): see `docs/UNSAFE_FFI.md`.

- Ordinary type fields use declaration-order natural alignment (u8/bool 1, u16 2, u32/f32 4, others/references 8); list[u8/u16/u32] packed at 1/2/4 bytes, view/data same stride; other container and call slots unchanged. Compile-time i64 sizeof(T), alignof(T), offsetof(T, field); ptr(struct_value) exposes its payload address under unsafe FFI rules.

- Unsafe ptr(top_level_fun) callback parameters also accept nonempty scalar-only structs by payload address; no C by-value ABI, no foreign ownership or lifetime checking. Native caller supplies valid matching storage; normal field access applies.
