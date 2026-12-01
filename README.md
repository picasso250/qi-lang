# Qi (契)

> **契（契约与静态护栏）· 器（全自动 AI 时代的原生利器）**

An AI-first, explicit, zero-dependency self-hosting native x86-64 language and compiler for Windows (PE32+) and Linux (static ELF64, zero libc), bootstrapped from [yi-lang](../yi-lang/README.md).

See [`DESIGN.md`](DESIGN.md) for the full language charter, type system, AI verifier loop, GC architecture, and milestones (M0–M4).

## Quick start

Prerequisites (initial cold bootstrap only): **Python 3.10+** (standard library only, zero external tools).

```powershell
python build.py                                           # stage0 -> seed -> gen1 == gen2
python test.py                                            # run all tests (stage0 + fixed point + M1 suites)
.\build\qi.exe check --error-format=json examples\00_hello_world.qi
.\build\qi.exe build -o hello.exe examples\00_hello_world.qi
.\build\qi.exe build --target linux -o hello-linux examples\00_hello_world.qi
.\build\qi.exe test path\to\file_with_tests.qi
```

## License

[MIT](LICENSE)
