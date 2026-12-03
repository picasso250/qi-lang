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

## M9.1: std/ imports and platform-specific Qi sources

Qi now resolves `import "std/fs"` and `import "std/os"` from the installed
standard-library directory, not the caller's current directory. By default,
`build/qi.exe` looks in `../std/` relative to the compiler executable;
use `--std-root PATH` for another installation layout. These ordinary Qi
packages are experimental; existing `import "../../lib/net"` paths still work.

A directory package may contain shared `.qi` files and target-selected
`*_windows.qi` / `*_linux.qi` implementations. **`--target`**, not the host
OS, selects files during checking, compilation and testing. For example:

```qi
import "std/os"
fun main(): void {
    println(os.build_target())
}
```

The `std/fs` and `std/os` APIs are a first step, not yet a finalized standard
library. `std/net` and the error-model experiment belong to later M9 stages.
See [`std/README.md`](std/README.md) and run `python tests/m9/run.py` for
cross-target, import-shadowing and error diagnostics coverage.

## Optional real Linux VM verification

Plain `python test.py` runs the fast suite and host-only VM protocol tests; it does **not** require QEMU.
To run compiled Linux ELF programs on a real x86-64 kernel without installing a Linux distribution:

```powershell
python test.py --linux-vm
# Or only run the VM integration suite after building Qi:
python tests/linux_vm/run.py
```

Requires `qemu-system-x86_64` and a bootable Linux kernel. Set `QI_LINUX_KERNEL`, pass `--kernel`, or use auto-detection of the Windows WSL kernel. The tiny initramfs contains the Qi-written PID 1 supervisor, `/test`, `/dev/console` and (in batch mode) the independently compiled ELF cases. The supervisor records the child exit status, then calls Linux `reboot(POWER_OFF)`, avoiding the old PID 1 kernel panic. The optional suite checks native floats, exact rounding, TCP networking and a deliberately failing child. The standard QEMU suite batches the independent Qi ELF tests into one kernel boot plus a separate failure-control boot; use `python tests/linux_vm/run.py --isolated` for fresh-kernel isolation between every case. Guest serial logs are saved in `build/linux-vm-*.log`.

See [`tests/linux_vm/README.md`](tests/linux_vm/README.md) for custom programs, options and troubleshooting.

## License

[MIT](LICENSE)
