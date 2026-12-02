# Qi AI Spec (M5.2 Implemented Subset)

> Use `qi check` for diagnostics and `qi test` to run native tests.

## 1. CLI Workflow

```text
qi check <file.qi | pkg_dir>...
qi test  [--filter substr] [--emit-only] [-o out] <file.qi | pkg_dir>...
qi build [--target windows|linux] [-o out] [--asm out.asm] <file.qi | pkg_dir>...
```

- `qi check` accepts a file or package without `main`. Success prints `OK` and exits 0. On failure it exits 1 and shows up to 15 diagnostics with the source line, offending span, types, associated declaration and hint. Use `--error-format=json` for all diagnostics.
- `qi test` validates, compiles, runs matching `test "..." { ... }` blocks natively (including `*_test.qi` when targeting a directory), verifies full completion (detects early `exit(0)`), and cleans up temporary files. Zero matched tests exits `1`. Cross-target requires `--emit-only`.
- `qi build` requires `fun main(): void`, skips `*_test.qi` and strips `test` blocks, and emits deterministic native Windows PE32+ or static zero-libc Linux ELF64 with built-in dual-OS conservative Mark-and-Sweep GC. Windows executables reserve 8 MiB of stack.

## 2. Syntax Rules

- Statements end at newlines (`;` is a lex error `E0006`). Comments start with `#`.
- Keywords are `fun type enum extern test import pub let ret if else for match break continue true false`. `as` follows an import path. `requires` and `ensures` introduce contracts. `return`, `while` and `new` are rejected.
- Explicit types on function parameters, return types, struct fields, and optional `let x: Type = expr`.
- Every non-`void` function must explicitly `ret <expr>` on all control paths (`E0205`). Do not call `main()`.
- Lexical block scoping: inner `let x = ...` shadows outer `x` without mutating it.
- Functions and methods take any number of parameters. `u8` widens to `i64`. Integer literals 0..255 fit a `u8` context. Other `i64` values require an explicit `u8(x)` to keep the low eight bits.
- Automatic memory management: portable single-threaded conservative Mark-and-Sweep GC (no manual `free` or `gc()`).

## 3. Types and expressions

- Primitives: `bool` (`true`/`false`), `i64` (no floating-point type), `u8`, `str` (immutable: `s.len`, read-only byte access `s[i]: u8` (bounds-checked) and `s.data[i]: u8`, slicing `s[start..end]`, concat `s1 + s2`, char literals `'a'`/`'\n'`), `void`. Writing `s[i] = ...` or `s[i] += ...` is `E0317` (build a new string with `list[u8]` + `str_new`).
- Builtin `str` methods (fresh results; the receiver may be a literal, e.g. `"a.b".split(".")`): `contains(sub): bool`, `starts_with(pre): bool`, `ends_with(suf): bool` (an empty argument is always found), `find(sub): option[i64]` (first byte index; `some(0)` for an empty `sub`), `trim(): str` (space/tab/CR/LF), `split(sep): list[str]` (non-overlapping, left to right; `sep == ""` yields 1-byte strings, so `"".split("")` is empty).
- Three loop forms, all supporting `break` / `continue`: `for cond { ... }`; half-open `for i in 0..n { ... }` (`i: i64`, bounds evaluate once, end exclusive, fresh binding per iteration so closures snapshot it); `for x in collection { ... }` over `list[T]`, `slice[T]` (`x: T`) or `str` (`x: u8`). Length is read once and list data is re-read per iteration, so `push` inside the body is safe. `in` is contextual: only `for <name> in` opens a range/iterator loop, so `for in_word > 0 { ... }` still loops on a condition. `if cond { ... }` statements have optional `else`. An `if` expression requires `else`, supports `else if`, and takes one expression or one `ret`/`break`/`continue` per branch. Example: `let n = if ready { 42 } else { ret 0 }`. Conditions must be `bool`. `argv: list[str]` includes the executable path at index 0.
- Integer operators are `+ - * / %`, `& |`, `<< >>` and comparisons `< <= > >= == !=`. Boolean operators are `! && ||`. Use `+=` and `-=` on writable `i64` locals, struct fields, or list elements with `i64`/`u8` operands. `str += str` concatenates. The target object and index evaluate once, before the RHS. For byte arithmetic write `b = u8(b + x)` explicitly.
- Builtin parametric types (prelude names, not keywords):
  - `list[T]`: dynamic list, `xs[i]` / `xs[i] = v` bounds-checked at runtime, `xs.len`, `push(xs, v)`, empty literal `let xs: list[T] = []`, safe pre-filled list `list_fill(n, init_val)` (e.g. `list_fill(16, 0)` or `let slots: list[option[Node]] = list_fill(n, none)`).
  - `slice[T]` is a read-only, zero-copy list view. `xs[a..b]`, `xs[a..]`, `xs[..b]`, `xs[..]` also work on slices. Bounds are checked and the end is exclusive. A slice keeps the backing allocation alive. `sl[i]` and `sl.len` are read-only. A range on `str` returns `str`.
  - `map[K, V]`: GC-managed hash table, empty literal `let m: map[K, V] = {}`; `m.len`, `m.set(k, v)`, `m.get(k): option[V]`, `m.has(k): bool`, `m.del(k): bool`, `m.keys(): list[K]`. Key `K` must be an immutable value type (`i64`, `u8`, `bool`, `str`, or immutable `enum`/`option`/`result`; mutable structs/lists/slices/maps are rejected `E0316`).
  - List `[a, b]` and map `{k: v, ...}` literals accept newlines and trailing commas. Expected types propagate to each entry, including nested `[]`, `{}`, `none`, `ok`, `err` and byte literals. Without context, the first element or pair supplies the types. Empty literals need context (`E0403`). Entries evaluate in source order. Later equal keys overwrite earlier values. `m.keys()` has unspecified order.
  - `option[T]`: `some(v)` / `none` (inferred from expected `option[T]` context).
  - `result[T, E]`: `ok(v)` (or `ok()` when `T` is `void`) / `err(e)` (inferred from expected `result[T, E]` context).
- User types:
  - `type Name { field: Type ... }` — construct via full-field struct literal `Name { field: expr, ... }` (missing field is `E0204`, unknown field is `E0309`, duplicate field is `E0404`).
  - `enum Name { Unit, Tuple(T), Struct { a: A, b: B } }` — heap-allocated tagged union supporting recursion (`Expr.Add { lhs: Expr, rhs: Expr }`).
- Strict `bool`: `if`, `for`, `&&`, `||`, `!`, `assert` require `bool`.
- Structural equality (`==` / `!=`): supported on scalars, `str`, structs, enums, `option[T]`, `result[T, E]` (pure recursive value equality; disallowed on `void`, `list[T]`, `slice[T]`, `map[K, V]`, and `fun(...)`).
- Function types use `fun(A, B): R`. `list[fun(): i64]` stores functions, while `fun(): list[i64]` returns a list. Function values cannot be compared or used as map keys.
- Write closures as `let add = fun(x: i64, y: i64): i64 { ret x + y }`. Parameter and return types are explicit. The body has its own scope and return checks.
- Closures capture referenced outer bindings by value at creation, including through nested closures. Assigning to a captured name is `E0317`. Captured references keep their objects alive.
- `let f = add` or `let f = lib.add` binds a function. `main`, builtins, externs and package-private imports cannot be taken as values. Call function expressions directly, e.g. `cbs[0](x)` or `h.cb(x)`.

## 4. Packages (`import` / `pub`), Exhaustive `match`, `?` & Receiver Methods

- **Folder-as-Package**:
  - All `*.qi` files in a folder share one package namespace. Declarations are package-private by default; prefix with `pub` (`pub fun`, `pub type`, `pub enum`, `pub extern`) to export.
  - Import another package folder with `import "rel/pkg"` (alias = last segment; use `as alias` only when two imports share the same folder name). Access exported items via `pkg.fn(...)`, `pkg.Type { ... }`, `pkg.Enum.Variant`, and `pkg.Type` in annotations.
  - Circular imports are `E0501`, missing/empty dirs `E0502`, duplicate aliases `E0503`, private cross-package access `E0504`.
- **`match`** works as an expression (`ret match e { ... }`, `let v = match e { ... }`) or statement (`match e { ... }`) over `enum`, `option[T]`, `result[T, E]`, and `bool`:
  - Patterns: `Enum.Unit`, `Enum.Tuple(x)`, `Enum.Struct { a, b }` (and `alias.Enum.Variant`), `some(x)`, `none`, `ok(v)`, `err(e)`, `true`, `false`, `_`.
  - After `=>`, write a value, a statement block, or a single `ret`, `break`, `continue` or assignment (`=`, `+=`, `-=`). A map literal is a value. A branch that exits on every path fits any peer type in `match` or `if`. An exhaustive match whose arms all return satisfies the enclosing function’s return check.
  - Missing variants are `E0401` (lists full variant payload shapes); duplicate/unreachable arms are `E0402`.
- **`?` operator**: postfix `expr?` inside a function returning `result[_, E]` unwraps `ok(v)` to `v` or immediately returns `err(e)`. Outside `result` functions is `E0405`; mismatched error type is `E0406`.
- **Receiver methods** (Go-style static dispatch, no inheritance, no overloading):
  `pub fun (p: Point) sum(): i64 { ret p.x + p.y }` → call as `p.sum()`. Method names cannot collide with struct fields (`E0201`).
- Write `requires` and `ensures` clauses between the return type and `{`. Each condition must be `bool`. Entry checks `requires`. Every return path checks `ensures`, where `result` is the return value unless shadowed by a parameter. A violation prints the clause, function and source location and exits 1.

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

`parse_i64(s: str): option[i64]` accepts an optional minus followed by one or more ASCII decimal digits. Invalid text or overflow outside the signed 64-bit range returns `none`.

`panic(msg: str): never` prints `PANIC (<file>:<line>): <msg>` and exits `1`. Because its type is `never`, `none => panic("missing")`, `let x: i64 = if ok { v } else { panic("bad") }` and `fun f(): i64 { panic("todo") }` typecheck without `E0205`; a `panic` hidden behind `&&`/`||` or an `assert` message still does not satisfy the return check.

Build a string in a loop by appending bytes or chunks to one list, then copying the finished buffer once:

```qi
let buf: list[u8] = []
extend(buf, "value=")
extend(buf, itoa(42))
push(buf, 10)
let text = str_new(buf.data, buf.len)
```

## 6. Diagnostics Reference

JSON diagnostics include `code`, `severity`, `file`, `line`, `col`, `end_col`, `message`, `expected`, `found`, `def`, `hint`.

Key codes: `E000x` lex, `E01xx` parse, `E0201` duplicate decl/method-field clash, `E0203` unknown type, `E0204` missing struct field / missing main, `E0205` missing return (functions and closures), `E0301` non-bool cond, `E0304` type mismatch, `E0306` undefined var, `E0309` unknown field/variant, `E0310` invalid index/iterate/range operand, `E0311` call/method/function-value error, `E0312` builtin error, `E0313` binary op / non-comparable (including `fun`), `E0316` non-hashable map key (including `fun`), `E0317` read-only assignment (slice/map/`str`, captured variables), `E0401` non-exhaustive match, `E0402` duplicate/unreachable arm, `E0403` cannot infer `none`/`ok`/`err`/`[]`/`{}`, `E0404` duplicate field init, `E0405`/`E0406` invalid `?`, `E0501` cyclic import, `E0502` missing package, `E0503` duplicate alias, `E0504` private symbol access.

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
