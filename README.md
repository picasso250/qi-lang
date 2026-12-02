# Qi (契)

> **契（契约与静态护栏）· 器（全自动 AI 时代的原生利器）**

An AI-first, explicit, zero-dependency self-hosting native x86-64 language and compiler for Windows (PE32+) and Linux (static ELF64, zero libc), bootstrapped from [yi-lang](../yi-lang/README.md).

See [`DESIGN.md`](DESIGN.md) for the full language charter, type system, AI verifier loop, GC architecture, and implemented milestones through M7.

## Quick start

Prerequisites (initial cold bootstrap only): **Python 3.10+** (standard library only, zero external tools).

```powershell
python build.py                                           # stage0 -> seed -> gen1 == gen2
python test.py                                            # stage0 + fixed point + all self-hosted suites (including f32/f64)
.\build\qi.exe check --error-format=json examples\00_hello_world.qi
.\build\qi.exe build -o hello.exe examples\00_hello_world.qi
.\build\qi.exe build --target linux -o hello-linux examples\00_hello_world.qi
.\build\qi.exe test path\to\file_with_tests.qi
```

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

Floats follow IEEE 754 (including NaN, signed zero and infinities). For AI code generation, see the precise conversion, precision and `extern` limitations in [`docs/AI_SPEC.md`](docs/AI_SPEC.md). M7 tests live in [`tests/floats/`](tests/floats/).

## License

[MIT](LICENSE)
