# Experimental Qi SHA-NI vs Go

This is a **benchmark experiment**, not a production cryptography library.
It stays on a separate worktree/branch and does not change Qi's standard library.

The 1552-byte SHA-NI block core in `std/hash/sha256_shani/sha256_shani.asm`
is pre-assembled as Qi `db` directives. Its algorithm and instruction sequence
were **adapted from Go's SHA-NI implementation** under its BSD-style license;
see `GO_LICENSE.txt`. This is *not* an independent faster SHA design.
`generate_shani.py` recreates it from an installed Go source tree and requires
GCC/binutils **only at generation time**. The resulting Qi project builds via
Qi's existing native assembler with no GCC/LLVM dependency.

The Qi wrapper hashes complete input blocks directly without copying them,
pads a small tail, and returns SHA-256 bytes. It uses the language's
`requires("sha")` guard and calls the pure Qi implementation on machines that
lack the SHA instruction extension. **Caveat**: the translated block also uses
SSSE3 and SSE4.1 instructions; the current `sha` feature guard does not check
these separately. Do not ship this as a general-purpose SHA package until
this extra feature requirement is represented or guarded.

Reproduce on Windows, in the Qi repository worktree:

    python build.py
    python tests/sha256_asm/shani_compare.py
    python tests/sha256_asm/bench_qpc.py

The scripts use the included `go_reference.go`, not a locally cached
baseline. They measure SHA computations **after input has been read**,
alternating execution order and checking digests against Python hashlib.
`bench_qpc.py` uses Windows QueryPerformanceCounter for nanosecond-scale
timestamps in Qi; Go uses `time.Now()`.

Functional dispatch regression:

    .\build\qi.exe build -o dispatch.exe tests/sha256_asm/dispatch_smoke.qi
    .\dispatch.exe

Linux boot test (QEMU required):

    python tests/linux_vm/run.py --program tests/sha256_asm/linux_smoke.qi

A near-1% measured advantage is within plausible timing/frequency variation.
No performance win beyond measurement uncertainty is established.
