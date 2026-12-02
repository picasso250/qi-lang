# Qi AI Spec (M6.1 Implemented Subset)

> Use `qi check` for diagnostics and `qi test` to run native tests.

## 1. CLI Workflow

```text
qi check <file.qi | pkg_dir>...
qi test  [--filter substr] [--emit-only] [-o out] <file.qi | pkg_dir>...
qi build [--target windows|linux] [-o out] [--asm out.asm] <file.qi | pkg_dir>...
qi fmt   [--check] [--stdout] <file.qi | pkg_dir>...
```

- `qi check` takes a file or package without `main`. Success prints `OK`, exit 0. Failure exits 1 with up to 15 diagnostics: source line, span, types, declaration, hint. `--error-format=json` switches to JSON.
- `qi test` compiles and runs matching `test "..." { ... }` blocks natively (including `*_test.qi` for a directory), proves full completion (catches early `exit(0)`), and cleans up. Zero matches exits `1`. Cross-target needs `--emit-only`.
- `qi build` requires `fun main(): void`, skips `*_test.qi`, strips `test` blocks, and emits deterministic Windows PE32+ or static zero-libc Linux ELF64 with the dual-OS conservative Mark-and-Sweep GC. Windows reserves 8 MiB of stack.
- `qi fmt` rewrites sources to one canonical style (4-space indent, single spaces around binary operators, none in `-x`/`!x`, `0..n`, `a: T`, `f(a, b)`, `x[i]`; verbatim comments; CRLF→LF; blank runs collapsed) and never alters token text. `--check` prints `needs formatting: <path>` and exits 1, else `OK`; `--stdout` prints one file without writing; unparsable input is reported and left untouched.

## 2. Syntax Rules

- Statements end at newlines (`;` is a lex error `E0006`). Comments start with `#`.
- Keywords are `fun type enum extern test import pub let ret if else for match break continue true false`. `as` follows an import path. `requires` and `ensures` introduce contracts. `return`, `while`, `new` are rejected.
- Explicit types on function parameters, return types, struct fields, and optional `let x: Type = expr`.
- Every non-`void` function must explicitly `ret <expr>` on all control paths (`E0205`). Do not call `main()`.
- Lexical block scoping: inner `let x = ...` shadows outer `x` without mutating it.
- Any number of parameters per function or method. `u8` widens to `i64`; literals 0..255 fit a `u8` context; other `i64` values need explicit `u8(x)` (low eight bits).
- Memory: portable single-threaded conservative Mark-and-Sweep GC (no `free` or `gc()`).

## 3. Types and expressions

- Primitives: `bool` (`true`/`false`), `i64` (no floats), `u8`, `str` (immutable: `s.len`, bounds-checked read-only `s[i]: u8` and `s.data[i]: u8`, slice `s[start..end]`, concat `s1 + s2`, char literals `'a'`/`'\n'`), `void`. Writing `s[i] = ...` or `s[i] += ...` is `E0317` (build a new `str` with `list[u8]` + `str_new`).
- Builtin `str` methods (fresh results; receivers may be literals): `contains`, `starts_with`, `ends_with` (empty argument matches), `find(sub): option[i64]` (`some(0)` for empty `sub`), `trim` (space/tab/CR/LF), `split(sep): list[str]` (empty `sep` splits bytes).
- Loops (all allow `break`/`continue`): `for cond { ... }`; half-open `for i in 0..n { ... }` (`i: i64`, bounds once, fresh binding each iteration); `for x in coll { ... }` over `list[T]`, `slice[T]` (`x: T`) or `str` (`x: u8`). Length is read once and list data re-read per iteration, so `push` in the body is safe. `in` is contextual: only `for <name> in` opens a range/iterator loop, so `for in_word > 0 { ... }` still tests a condition. `for true` with no `break` of that loop (an inner loop's `break` does not count) satisfies `E0205`. `if cond { ... }` statements take optional `else`; an `if` expression requires `else`, supports `else if`, and takes one expression or one `ret`/`break`/`continue` per branch: `let n = if ready { 42 } else { ret 0 }`. Conditions must be `bool`. `argv: list[str]` has the executable path at index 0.
- Integer operators: `+ - * / %`, `& |`, `<< >>`, comparisons `< <= > >= == !=`. Boolean: `! && ||`. `+=`/`-=` work on writable `i64` locals, struct fields and list elements with `i64`/`u8` operands; `str += str` concatenates; target object and index evaluate once, before the RHS. For byte arithmetic write `b = u8(b + x)`. `0x` hex is allowed. `-9223372036854775808` and `-0x8000000000000000` are the minimum `i64`; the same digits without `-` are `E0005`.
- Builtin parametric types (prelude names, not keywords):
  - `list[T]`: dynamic list, bounds-checked `xs[i]` / `xs[i] = v`, `xs.len`, `push(xs, v)`, empty literal `let xs: list[T] = []`, pre-filled `list_fill(n, init_val)` (e.g. `list_fill(16, 0)`, `let slots: list[option[Node]] = list_fill(n, none)`).
  - `slice[T]`: read-only zero-copy view. `xs[a..b]`, `xs[a..]`, `xs[..b]`, `xs[..]` are bounds-checked and end-exclusive; a range on `str` returns `str`.
  - `map[K, V]`: GC-managed hash table, empty literal `let m: map[K, V] = {}`; `m.len`, `m.set(k, v)`, `m.get(k): option[V]`, `m.has(k): bool`, `m.del(k): bool`, `m.keys(): list[K]`. Key `K` must be immutable (`i64`, `u8`, `bool`, `str`, immutable `enum`/`option`/`result`); mutable structs/lists/slices/maps are `E0316`.
  - List `[a, b]` and map `{k: v, ...}` literals accept newlines and trailing commas. Expected types flow into nested `[]`, `{}`, `none`, `ok`, `err` and byte literals. Without context, the first entry supplies the types. Empty literals need context (`E0403`). Later equal keys overwrite earlier values. `m.keys()` has unspecified order.
  - `option[T]`: `some(v)` / `none` (inferred from expected `option[T]` context).
  - `result[T, E]`: `ok(v)` (or `ok()` when `T` is `void`) / `err(e)` (inferred from expected `result[T, E]` context).
- User types:
  - `type Name { field: Type ... }` — construct via full-field struct literal `Name { field: expr, ... }` (missing field is `E0204`, unknown field is `E0309`, duplicate field is `E0404`).
  - `enum Name { Unit, Tuple(T), Struct { a: A, b: B } }` — heap-allocated tagged union supporting recursion (`Expr.Add { lhs: Expr, rhs: Expr }`).
- Strict `bool`: `if`, `for`, `&&`, `||`, `!`, `assert` require `bool`.
- Structural equality (`==`/`!=`) works on scalars, `str`, structs, enums, `option[T]`, `result[T, E]` (pure recursive value equality) and is rejected on `void`, `list[T]`, `slice[T]`, `map[K, V]`, `fun(...)`.
- Function types use `fun(A, B): R`: `list[fun(): i64]` stores functions, `fun(): list[i64]` returns a list. Function values cannot be compared or used as map keys.
- Closures: `let add = fun(x: i64, y: i64): i64 { ret x + y }`, explicit parameter and return types; the body has its own scope and return checks. Captures are by value at creation, including through nested closures; assigning a captured name is `E0317`; captures keep objects alive.
- `let f = add` or `let f = lib.add` binds a function; `main`, builtins, externs and package-private imports cannot be taken as values. Call function expressions directly, e.g. `cbs[0](x)` or `h.cb(x)`.

## 4. Packages, Exhaustive `match`, `?` & Receiver Methods

- **Folder-as-Package**:
  - All `*.qi` files in a folder share one package namespace; declarations are private unless prefixed with `pub` (`pub fun`, `pub type`, `pub enum`, `pub extern`).
  - Import another package folder with `import "rel/pkg"` (alias = last segment; `as` only when two folders share a name). Access exports via `pkg.fn(...)`, `pkg.Type { ... }`, `pkg.Enum.Variant`, and `pkg.Type` in annotations.
  - Circular imports are `E0501`, missing/empty dirs `E0502`, duplicate aliases `E0503`, private cross-package access `E0504`.
- **`match`** works as an expression (`ret match e { ... }`, `let v = match e { ... }`) or statement (`match e { ... }`) over `enum`, `option[T]`, `result[T, E]`, and `bool`:
  - Patterns: `Enum.Unit`, `Enum.Tuple(x)`, `Enum.Struct { a, b }` (and `alias.Enum.Variant`), `some(x)`, `none`, `ok(v)`, `err(e)`, `true`, `false`, `_`.
  - After `=>`, write a value, a statement block, or a single `ret`/`break`/`continue`/assignment (`=`, `+=`, `-=`); a map literal is a value. A branch that exits on every path fits any peer type in `match` or `if`. An exhaustive match whose arms all return satisfies the function’s return check.
  - Missing variants are `E0401` (lists full variant payload shapes); duplicate/unreachable arms are `E0402`.
- **`?`**: in a function or closure returning `option[U]` or `result[U, E]`, `expr?` unwraps `some`/`ok` and on `none`/`err` returns that wrapper (`ensures` still runs). The other wrapper, a plain value, or a mismatched `result` error is `E0406`. Any other return type is `E0405`.
- **`??`**: below `||`, right-associative. Left must be `option[T]` or `result[T, E]` (`E0313`). `some`/`ok` yields `T` and skips the RHS; `none`/`err` evaluates a value in context `T` (`[]`, `{}`, `none`, `ok`, `err`, `0..255`), or one `ret`/`break`/`continue`, or `panic`. A bad value is `E0304`. `a ?? b + c` means `a ?? (b + c)`.
- **Receiver methods** (Go-style static dispatch, no inheritance, no overloading):
  `pub fun (p: Point) sum(): i64 { ret p.x + p.y }` → call as `p.sum()`. Method names cannot collide with struct fields (`E0201`).
- Write `requires`/`ensures` clauses between the return type and `{`; each condition must be `bool`. Entry checks `requires`; every return path checks `ensures`, where `result` is the return value unless shadowed by a parameter. A violation prints the clause, function and location, then exits 1.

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

`u8(i64|u8): u8`, `i64(i64|u8): i64`, `list_fill(i64, T): list[T]`, `str_new(ptr_u8, i64): str` (e.g. `str_new(buf.data, buf.len)` for `buf: list[u8]`), `print(str)` and `eprint(str)` (stderr) do not append `\n`; `println(str)` and `eprintln(str)` do, `itoa(i64): str`, `assert(bool[, str])`, `exit(i64)`, `push(list[T], T)`, `extend(list[u8], list[u8]|str)`, `bytes(str): list[u8]`, `str_slice(str, i64, i64): str`, `file_exists(str): i64`, `read_file(str): list[u8]`, `write_file(str, list[u8]): i64`, `host_os(): str`, `embed("rel/path"): list[u8]`.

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

Key codes: `E0005` out-of-range integer, `E000x` lex, `E01xx` parse, `E0201` duplicate decl/method-field clash, `E0203` unknown type, `E0204` missing struct field / missing main, `E0205` missing return (functions, closures, and `for true` only when that loop has a `break`), `E0301` non-bool cond, `E0304` type mismatch, `E0306` undefined var, `E0309` unknown field/variant, `E0310` invalid index/iterate/range operand, `E0311` call/method/function-value error, `E0312` builtin error, `E0313` binary op / `??` / non-comparable (including `fun`), `E0316` non-hashable map key (including `fun`), `E0317` read-only assignment (slice/map/`str`, captured variables), `E0401` non-exhaustive match, `E0402` duplicate/unreachable arm, `E0403` cannot infer `none`/`ok`/`err`/`[]`/`{}`, `E0404` duplicate field init, `E0405`/`E0406` invalid `?`, `E0501` cyclic import, `E0502` missing package, `E0503` duplicate alias, `E0504` private symbol access.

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
