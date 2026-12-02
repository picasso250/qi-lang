# Qi AI Spec (M4.3 Implemented Subset)

> Compact, authoritative specification of what `qi` **actually compiles and verifies today** (M4.3). Always use `qi check` and `qi test` as the ground-truth verifier loop.

## 1. CLI Workflow

```text
qi check <file.qi | pkg_dir>...
qi test  [--filter substr] [--emit-only] [-o out] <file.qi | pkg_dir>...
qi build [--target windows|linux] [-o out] [--asm out.asm] <file.qi | pkg_dir>...
```

- `qi check` validates all supplied files or package directory (no `main` required). Exit `0` prints `OK`. Exit `1` prints compact self-contained diagnostics (verbatim source line, `at:` exact offending slice, `expected`/`found`, associated `def:` declaration, and `hint`, capped at 15 errors) so fixes require no extra file reads. Pass `--error-format=json` only when integrating external scripts/tools.
- `qi test` validates, compiles, runs matching `test "..." { ... }` blocks natively (including `*_test.qi` when targeting a directory), verifies full completion (detects early `exit(0)`), and cleans up temporary files. Zero matched tests exits `1`. Cross-target requires `--emit-only`.
- `qi build` requires `fun main(): void`, skips `*_test.qi` and strips `test` blocks, and emits deterministic native Windows PE32+ or static zero-libc Linux ELF64 with built-in dual-OS conservative Mark-and-Sweep GC.

## 2. Syntax Rules

- Statements end at newlines (`;` is a lex error `E0006`). Comments start with `#`.
- 17 Keywords: `fun`, `type`, `enum`, `extern`, `test`, `import`, `pub`, `let`, `ret`, `if`, `else`, `for`, `match`, `break`, `continue`, `true`, `false` (`as` is contextual after `import "..."` for name-collision disambiguation only; `requires` / `ensures` are contextual between a return type and `{`; `return`, `while`, and `new` are removed and rejected with `E0114`). `slice` is a builtin type name, not a keyword. `..` is the range token. `fun` is also the function-type and closure-literal introducer; it is not a new keyword.
- Explicit types on function parameters, return types, struct fields, and optional `let x: Type = expr`.
- Every non-`void` function must explicitly `ret <expr>` on all control paths (`E0205`). Do not call `main()`.
- Lexical block scoping: inner `let x = ...` shadows outer `x` without mutating it.
- Functions and methods take any number of parameters (the receiver is argument 0). The first four arguments use `rcx`, `rdx`, `r8`, `r9`; the rest are passed on the stack (32-byte shadow space, 16-byte alignment). Implicit lossy `i64` to `u8` conversions are compile errors (including arguments, assignments, returns, containers and `?`). Integer literals 0..255 can be contextually typed as `u8`; `u8(x)` explicitly keeps the low 8 bits, so check the range first when loss is unintended. Lossless `u8` to `i64` widening remains allowed; `i64(x)` is also available.
- Automatic memory management: portable single-threaded conservative Mark-and-Sweep GC (no manual `free` or `gc()`).

## 3. Types (All 4 Builtin Parametric Types Lowercase & Orthogonal)

- Primitives: `bool` (`true`/`false`), `i64` (no floating-point type), `u8`, `str` (immutable: `s.len`, read-only byte access `s.data[i]: u8`, slicing `s[start..end]`, concat `s1 + s2`, char literals `'a'`/`'\n'`), `void`.
- Control flow: `if cond { ... } else if cond { ... } else { ... }`, `for cond { ... }` (`break` / `continue`; no `for..in` range loop). Global CLI arguments: `argv: list[str]` (`argv.len`, `argv[i]`).
- Builtin parametric types (prelude names, not keywords):
  - `list[T]`: dynamic list, `xs[i]` / `xs[i] = v` bounds-checked at runtime, `xs.len`, `push(xs, v)`, empty literal `let xs: list[T] = []`, safe pre-filled list `list_fill(n, init_val)` (e.g. `list_fill(16, 0)` or `let slots: list[option[Node]] = list_fill(n, none)`).
  - `slice[T]`: immutable zero-copy view of a `list[T]` or `slice[T]`. `xs[start..end]`, `xs[start..]`, `xs[..end]`, and `xs[..]` (omitted ends are `0` and `.len`). Layout is `{ backing, len, start }` where `backing` is the exact allocation base of the list buffer (not an interior pointer). `sl.len` is read-only (`E0317` if assigned). `sl[i]` is bounds-checked. `sl[a..b]` is another `slice[T]` (`0 <= a <= b <= sl.len`, offsets accumulate). `sl[i] = v` is `E0317`. `push(sl, v)` is a type error. Not comparable (`E0313`) and not a map key (`E0316`). A `str` range `s[start..end]` (same omitted forms) returns `str`; out of range exits nonzero.
  - `map[K, V]`: GC-managed hash table, empty literal `let m: map[K, V] = {}`; `m.len`, `m.set(k, v)`, `m.get(k): option[V]`, `m.has(k): bool`, `m.del(k): bool`, `m.keys(): list[K]`. Key `K` must be an immutable value type (`i64`, `u8`, `bool`, `str`, or immutable `enum`/`option`/`result`; mutable structs/lists/slices/maps are rejected `E0316`).
  - `option[T]`: `some(v)` / `none` (inferred from expected `option[T]` context).
  - `result[T, E]`: `ok(v)` (or `ok()` when `T` is `void`) / `err(e)` (inferred from expected `result[T, E]` context).
- User types:
  - `type Name { field: Type ... }` — construct via full-field struct literal `Name { field: expr, ... }` (missing field is `E0204`, unknown field is `E0309`, duplicate field is `E0404`).
  - `enum Name { Unit, Tuple(T), Struct { a: A, b: B } }` — heap-allocated tagged union supporting recursion (`Expr.Add { lhs: Expr, rhs: Expr }`).
- Strict `bool`: `if`, `for`, `&&`, `||`, `!`, `assert` require `bool`.
- Structural equality (`==` / `!=`): supported on scalars, `str`, structs, enums, `option[T]`, `result[T, E]` (pure recursive value equality; disallowed on `void`, `list[T]`, `slice[T]`, `map[K, V]`, and `fun(...)`).
- **Function types** `fun(T1, T2, ...): R` (zero parameters allowed; `R` may be `void`). Readable form has spaces (`fun(i64, i64): i64`); nested commas inside `()` do not split `map` / `result` arguments. A function type is not comparable (`E0313`) and not a map key (`E0316`). `list[fun(...)]` is a list of functions; `fun(): i64[]` is a function that returns `list[i64]`.
- **Closures** are expressions: `let add = fun(x: i64, y: i64): i64 { ret x + y }`. Parameters and the return type are explicit. The body is its own scope (locals, `match`, `?` when the closure returns `result[T, E]`, nested closures) and must `ret` on every path (`E0205`).
- **Value capture** is a creation-time snapshot. Referencing an outer local, parameter, receiver, match binding, or outer capture records it (first use wins). Later assignments to that outer variable do not change the closure. The closure cannot assign to a captured name (`E0317`: `cannot assign to captured variable '<name>'`). Nested closures bubble a capture up through each enclosing closure. Captured `list` / `str` pointers stay exact GC roots inside the closure object.
- **Named functions are values.** `let f = add` and `let f = lib.add` (a `pub fun`) become function values with the same call ABI as closures. `main`, builtins, `extern`, and package-private functions (`E0504`) cannot be used as values. Call any function expression: `make_adder(10)(32)`, `cbs[0](x)`, `h.cb(x)` when the field type is `fun(...)`. Direct calls of declared functions stay direct.

## 4. Packages (`import` / `pub`), Exhaustive `match`, `?` & Receiver Methods

- **Folder-as-Package**:
  - All `*.qi` files in a folder share one package namespace. Declarations are package-private by default; prefix with `pub` (`pub fun`, `pub type`, `pub enum`, `pub extern`) to export.
  - Import another package folder with `import "rel/pkg"` (alias = last segment; use `as alias` only when two imports share the same folder name). Access exported items via `pkg.fn(...)`, `pkg.Type { ... }`, `pkg.Enum.Variant`, and `pkg.Type` in annotations.
  - Circular imports are `E0501`, missing/empty dirs `E0502`, duplicate aliases `E0503`, private cross-package access `E0504`.
- **`match`** works as an expression (`ret match e { ... }`, `let v = match e { ... }`) or statement (`match e { ... }`) over `enum`, `option[T]`, `result[T, E]`, and `bool`:
  - Patterns: `Enum.Unit`, `Enum.Tuple(x)`, `Enum.Struct { a, b }` (and `alias.Enum.Variant`), `some(x)`, `none`, `ok(v)`, `err(e)`, `true`, `false`, `_`.
  - Missing variants are `E0401` (lists full variant payload shapes); duplicate/unreachable arms are `E0402`.
- **`?` operator**: postfix `expr?` inside a function returning `result[_, E]` unwraps `ok(v)` to `v` or immediately returns `err(e)`. Outside `result` functions is `E0405`; mismatched error type is `E0406`.
- **Receiver methods** (Go-style static dispatch, no inheritance, no overloading):
  `pub fun (p: Point) sum(): i64 { ret p.x + p.y }` → call as `p.sum()`. Method names cannot collide with struct fields (`E0201`).
- **Runtime contracts** (contextual `requires` / `ensures`, any number of clauses between the return type and `{`). Conditions are `bool`. `result` inside `ensures` binds the return value (unless shadowed by a parameter named `result`). A failing check prints `CONTRACT VIOLATION (requires|ensures) (<file>:<line>): in '<fn>'` and exits `1`. `requires` runs on entry; `ensures` runs on every return path (`ret`, `?` early return, and `void` fallthrough).

```qi
fun clamp_add(a: i64, b: i64): i64
    requires a >= 0
    requires b >= 0
    ensures result >= a && result >= b
{
    ret a + b
}
```

## 5. Builtins

`u8(i64|u8): u8`, `i64(i64|u8): i64`, `list_fill(i64, T): list[T]`, `str_new(ptr_u8, i64): str` (e.g. `str_new(buf.data, buf.len)` for `buf: list[u8]`), `print(str)`, `itoa(i64): str`, `assert(bool[, str])`, `exit(i64)`, `push(list[T], T)`, `extend(list[u8], list[u8]|str)`, `bytes(str): list[u8]`, `str_slice(str, i64, i64): str`, `file_exists(str): i64`, `read_file(str): list[u8]`, `write_file(str, list[u8]): i64`, `host_os(): str`, `embed("rel/path"): list[u8]`.

## 6. Diagnostics Reference

Default `qi check` text format includes the verbatim source line, `at:` exact offending slice (BPE-friendly, no 2D `^^^` whitespace alignment), `expected`/`found`, `def:` (struct fields / enum variants / function signature with file:line), and `hint`. Optional `--error-format=json` emits objects with keys:
`code`, `severity`, `file`, `line`, `col`, `end_col`, `message`, `expected`, `found`, `def`, `hint`.

Key codes: `E000x` lex, `E01xx` parse, `E0201` duplicate decl/method-field clash, `E0203` unknown type, `E0204` missing struct field / missing main, `E0205` missing return (functions and closures), `E0301` non-bool cond, `E0304` type mismatch, `E0306` undefined var, `E0309` unknown field/variant, `E0311` call/method/function-value error, `E0312` builtin error, `E0313` binary op / non-comparable (including `fun`), `E0316` non-hashable map key (including `fun`), `E0317` read-only assignment (slice/map/`str` and captured variables), `E0401` non-exhaustive match, `E0402` duplicate/unreachable arm, `E0403` cannot infer `none`/`ok`/`err`/`[]`/`{}`, `E0404` duplicate field init, `E0405`/`E0406` invalid `?`, `E0501` cyclic import, `E0502` missing package, `E0503` duplicate alias, `E0504` private symbol access.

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
