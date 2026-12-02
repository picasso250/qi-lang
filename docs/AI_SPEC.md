# Qi AI Spec (M2 Implemented Subset)

> Compact, authoritative specification of what `qi` **actually compiles and verifies today** (M2). Always use `qi check` and `qi test` as the ground-truth verifier loop.

## 1. CLI Workflow

```text
qi check <file.qi>...
qi test  [--filter substr] [--emit-only] [-o out] <file.qi>...
qi build [--target windows|linux] [-o out] [--asm out.asm] <file.qi>...
```

- `qi check` validates all supplied files (no `main` required). Exit `0` prints `OK`. Exit `1` prints compact self-contained diagnostics (verbatim source line, `at:` exact offending slice, `expected`/`found`, associated `def:` declaration, and `hint`, capped at 15 errors) so fixes require no extra file reads. Pass `--error-format=json` only when integrating external scripts/tools.
- `qi test` validates, compiles, runs matching `test "..." { ... }` blocks natively, verifies full completion (detects early `exit(0)`), and cleans up temporary files. Zero matched tests exits `1`. Cross-target requires `--emit-only`.
- `qi build` requires `fun main(): void`, strips `test` blocks, and emits deterministic native Windows PE32+ or static zero-libc Linux ELF64.

## 2. Syntax Rules

- Statements end at newlines (`;` is a lex error `E0006`). Comments start with `#`.
- Keywords: `fun`, `type`, `enum`, `match`, `extern`, `test`, `let`, `ret`, `if`, `else`, `for`, `break`, `continue`, `new`, `true`, `false`. (`return` and `while` are rejected.)
- Explicit types on function parameters, return types, struct fields, and optional `let x: Type = expr`.
- Every non-`void` function must explicitly `ret <expr>` on all control paths (`E0205`). Do not call `main()`.
- Lexical block scoping: inner `let x = ...` shadows outer `x` without mutating it.
- Functions accept up to 4 parameters (receiver counts as 1 of the 4 in M2).

## 3. Types (All Builtins Lowercase & Orthogonal)

- Primitives: `bool` (`true`/`false`), `i64`, `u8`, `str`, `void`.
- Builtin parametric types (prelude names, not keywords):
  - `list[T]`: dynamic list, `xs[i]` / `xs[i] = v` bounds-checked at runtime, `xs.len`, `push(xs, v)`, empty literal `let xs: list[T] = []`.
  - `option[T]`: `some(v)` / `none` (inferred from expected `option[T]` context).
  - `result[T, E]`: `ok(v)` (or `ok()` when `T` is `void`) / `err(e)` (inferred from expected `result[T, E]` context).
- User types:
  - `type Name { field: Type ... }` — construct via full-field struct literal `Name { field: expr, ... }` (missing field is `E0204`, unknown field is `E0309`, duplicate field is `E0404`).
  - `enum Name { Unit, Tuple(T), Struct { a: A, b: B } }` — heap-allocated tagged union supporting recursion (`Expr.Add { lhs: Expr, rhs: Expr }`).
- Strict `bool`: `if`, `for`, `&&`, `||`, `!`, `assert` require `bool`.
- Structural equality (`==` / `!=`): supported on scalars, `str`, structs, enums, `option[T]`, `result[T, E]` (pure recursive value equality; disallowed on `void` and `list[T]`).

## 4. Exhaustive `match`, `?` Propagation & Receiver Methods

- **`match`** works as an expression (`ret match e { ... }`, `let v = match e { ... }`) or statement (`match e { ... }`) over `enum`, `option[T]`, `result[T, E]`, and `bool`:
  - Patterns: `Enum.Unit`, `Enum.Tuple(x)`, `Enum.Struct { a, b }`, `some(x)`, `none`, `ok(v)`, `err(e)`, `true`, `false`, `_`.
  - Missing variants are `E0401` (lists missing variants); duplicate/unreachable arms are `E0402`.
- **`?` operator**: postfix `expr?` inside a function returning `result[_, E]` unwraps `ok(v)` to `v` or immediately returns `err(e)`. Outside `result` functions is `E0405`; mismatched error type is `E0406`.
- **Receiver methods** (Go-style static dispatch, no inheritance, no overloading):
  `fun (p: Point) sum(): i64 { ret p.x + p.y }` → call as `p.sum()`. Method names cannot collide with struct fields (`E0201`).

## 5. Builtins

`print(str)`, `itoa(i64): str`, `assert(bool[, str])`, `exit(i64)`, `push(list[T], T)`, `extend(list[u8], list[u8]|str)`, `bytes(str): list[u8]`, `str_slice(str, i64, i64): str`, `file_exists(str): i64`, `read_file(str): list[u8]`, `write_file(str, list[u8]): i64`, `host_os(): str`, `embed("rel/path"): list[u8]`.

## 6. Diagnostics Reference

Default `qi check` text format includes the verbatim source line, `at:` exact offending slice (BPE-friendly, no 2D `^^^` whitespace alignment), `expected`/`found`, `def:` (struct fields / enum variants / function signature with file:line), and `hint`. Optional `--error-format=json` emits objects with keys:
`code`, `severity`, `file`, `line`, `col`, `end_col`, `message`, `expected`, `found`, `def`, `hint`.

Key codes: `E000x` lex, `E01xx` parse, `E0201` duplicate decl/method-field clash, `E0203` unknown type, `E0204` missing struct field / missing main, `E0205` missing return, `E0301` non-bool cond, `E0304` type mismatch, `E0306` undefined var, `E0309` unknown field/variant, `E0311` call/method error, `E0312` builtin error, `E0313` binary op error, `E0401` non-exhaustive match (prints full variant payload shapes), `E0402` duplicate/unreachable arm, `E0403` cannot infer `none`/`ok`/`err`/`[]`, `E0404` duplicate field init, `E0405`/`E0406` invalid `?`.

## 7. Canonical M2 Example

```qi
type Node {
    val: i64
    next: option[Node]
}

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

test "M2 showcase" {
    let e = Expr.Add { lhs: Expr.Int(40), rhs: Expr.Int(2) }
    assert(e.eval() == 42, "eval == 42")
    assert(e == Expr.Add { lhs: Expr.Int(40), rhs: Expr.Int(2) }, "structural eq")
    let expected: result[i64, str] = ok(6)
    assert(calc(10, 2) == expected, "? propagation")
}
```
