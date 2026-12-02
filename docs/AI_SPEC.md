# Qi AI Spec (M1.5 Implemented Subset)

> Compact, authoritative specification of what `qi` **actually compiles and verifies today** (M1.5). Always prefer running `qi check --error-format=json` and `qi test` as the ground-truth verifier loop.

## 1. CLI Workflow

```text
qi check [--error-format=text|json] <file.qi>...
qi test  [--filter substr] [--emit-only] [-o out] [--error-format=text|json] <file.qi>...
qi build [--target windows|linux] [-o out] [--asm out.asm] [--error-format=text|json] <file.qi>...
```

- `qi check` validates all supplied files (no `main` required). Exit `0` prints `[]` (JSON) or `OK` (text). Exit `1` prints all collected independent diagnostics.
- `qi test` validates, compiles, runs matching `test "..." { ... }` blocks natively, verifies full completion (detects early `exit(0)`), and removes temporary files. Zero matched tests exits `1`. Cross-target tests require `--emit-only`.
- `qi build` requires `fun main(): void`, strips `test` blocks, and emits deterministic native Windows PE32+ or static zero-libc Linux ELF64.

## 2. Syntax Rules

- Statements terminate at newlines (`;` is a lex error `E0006`). Comments start with `#`.
- Keywords: `fun`, `type`, `extern`, `test`, `let`, `ret`, `if`, `else`, `for`, `break`, `continue`, `new`, `true`, `false`. (`return` and `while` are rejected.)
- Function parameters, return types, and struct fields require explicit types. Functions accept up to 4 parameters in M1.5.
- All non-`void` functions must explicitly `ret <expr>` on every control-flow path (`E0205`). Do not call `main()` directly.
- Lexical block scoping: inner `let x = ...` shadows outer `x` without mutating it; duplicate `let x` in the same block is `E0307`.

## 3. Types (M1.5)

- Primitives: `bool` (`true`/`false`), `i64`, `u8`, `str`, `void`.
- Containers: `list[T]` (also accepts legacy `T[]`; supports arbitrary nesting like `list[bool]`, `list[list[i64]]`).
- Structs: `type Name { field: Type ... }` (reference semantics).
- Strict `bool`: `if`, `for`, `&&`, `||`, `!`, and `assert` **require `bool`**. Comparison operators (`==`, `!=`, `<`, `<=`, `>`, `>=`) return `bool`. Comparing `void` or incompatible types is rejected (`E0313`).

## 4. Lists, Indexing & Bounds

- Create empty list: `let xs = new list[i64]`.
- Append: `push(xs, val)`. Length: `xs.len`.
- Direct indexing `xs[i]` and `xs[i] = val` are bounds-checked at runtime (`0 <= i < xs.len`; out-of-bounds prints `RUNTIME ERROR: list index out of bounds` and exits `1`).
- Strings: `s.len`, `s + t`, `s == t`, `s != t`, `str_slice(s, start, end)`.

## 5. Builtins

| Signature | Behavior |
| --- | --- |
| `print(s: str): void` | Write string bytes to stdout (no automatic newline) |
| `itoa(n: i64): str` | Format integer as decimal string |
| `assert(cond: bool)` / `assert(cond: bool, msg: str)` | On false, prints `ASSERTION FAILED (file:line): msg` and exits `1` |
| `exit(code: i64): void` | Terminate process with exit code |
| `push(xs: list[T], x: T): void` | Append element to list |
| `extend(dst: list[u8], src: list[u8] \| str): void` | Append bytes |
| `bytes(s: str): list[u8]` | Copy string into mutable byte list |
| `str_slice(s: str, start: i64, end: i64): str` | Copy half-open byte slice `[start, end)` |
| `file_exists(path: str): i64` | `1` if readable, `0` otherwise |
| `read_file(path: str): list[u8]` | Read file bytes (empty on failure) |
| `write_file(path: str, data: list[u8]): i64` | Write bytes, returns byte count or `-1` |
| `host_os(): str` | `"windows"` or `"linux"` |
| `embed("rel/path"): list[u8]` | Embed file bytes at compile time |

## 6. JSON Diagnostic Schema

Each element in `qi check --error-format=json` has keys:
`code`, `severity`, `file`, `line` (1-based), `col` (1-based byte offset), `end_col` (inclusive), `message`, `expected`, `found`, `hint`.

Key error codes: `E000x` lex, `E01xx` parse, `E0201` duplicate decl, `E0203` unknown type, `E0205` missing return, `E0301` non-bool condition, `E0304` assign type mismatch, `E0305` return type mismatch, `E0306` undefined var, `E0309` unknown field (includes available fields hint), `E0311` call error, `E0312` builtin signature error, `E0313` binary op type mismatch.

## 7. Canonical Example

```qi
type Counter {
    value: i64
}

fun sum(xs: list[i64]): i64 {
    let total = 0
    let i = 0
    for i < xs.len {
        total = total + xs[i]
        i = i + 1
    }
    ret total
}

test "sum and shadowing" {
    let xs = new list[i64]
    push(xs, 10)
    push(xs, 20)
    xs[1] = 32
    assert(sum(xs) == 42, "10 + 32 == 42")

    let x = 1
    if true {
        let x = 99
        assert(x == 99, "inner shadow")
    }
    assert(x == 1, "outer preserved")
}

fun main(): void {
    let xs = new list[i64]
    push(xs, 42)
    print(itoa(xs[0]) + "\n")
}
```
