# Stage 1 → Stage 2: a measured compiler evolution

## Source of truth

- `stage0/`: original Python compiler; bootstraps **only the frozen Stage 1**.
- `stage1/*.qi` plus `stage1/runtime/*`: one deliberately frozen, reviewed
  snapshot of the self-hosting compiler and its embedded native runtime.
  Its file digests are checked against `stage1/SNAPSHOT.json` before any build.
  The digests normalize CRLF→LF to work identically after Windows/Linux checkouts.
- `bridges/LOCK.json` plus source-only ZIPs: an ordered chain of frozen
  compiler snapshots. Each includes the complete compiler source, runtime
  and transitive source dependencies, all pinned by SHA-256.
- `src/*.qi` plus `runtime/*`: the **only evolving compiler**: Stage 2. All
  new development goes here; the old `src/` path stays stable for test runners.
- `docs/AI_SPEC.md`: active language reference; not part of the compiler's
  source-token tally, tracked independently to expose prompt-reading cost.

## Build and verification stages

```
Python Stage 0 ──frozen stage1/*.qi──> seed
seed           ──frozen stage1/*.qi──> Stage 1 binary
Stage 1 binary ──locked snapshot 1──> Bridge 1
Bridge 1       ──locked snapshot N (if needed)──> latest frozen bridge
Latest bridge  ──evolving src/*.qi──> Stage 2 gen1 binary
Stage 2 gen1   ──evolving src/*.qi──> Stage 2 gen2 binary (published)
Verification only:
Stage 2 gen2   ──evolving src/*.qi──> Stage 2 gen3 binary
                                     assert gen2 == gen3, byte for byte
```

Use `python build.py` for an ordinary build through Gen 2,
`python verify.py` for the Gen 2/Gen 3 fixed-point proof, and `python test.py`
for language regressions. Add `--cold` to verification to rebuild the bridge;
add `--linux-vm` to tests for real Linux QEMU.
The frozen compiler's own embedded native runtime is stored under
`stage1/runtime/`, so it cannot drift along with Stage 2 runtime updates.

**Rolling-freeze policy:** The frozen compiler chain is immutable during
ordinary development. Only the live Stage 2 source and runtime evolve.
Stage 2 source may use every feature supported by the last frozen compiler.
When that compiler blocks real development, deliberately add a source snapshot
of a previously verified Stage 2 revision, including its dependency closure.
Do not patch an old bridge for every new language feature.

First upgrade (2026-12-07): snapshot `43c54ea`, 48 source files including
`src/`, `runtime/`, `std/encoding/json/` and `lib/qi_fetch/`. It permits
the live JSON dependency to adopt `str(view(buf))` and string ordering
without modifying Stage 0 or Stage 1. Source bytes are extracted into an
isolated directory under `build/bridges/` before compiling that snapshot.
The live source tree is not a dependency of the snapshot.

The archive and every member are checked against `bridges/LOCK.json`
before any cache reuse. The ordered source list is also locked; the build
uses no Git command, download, installed Qi compiler, or prebuilt binary.
A source archive is not a signed release or a proof against a malicious
repository author: lock and archive changes require review.

For a future upgrade:

1. Choose a verified committed revision that the current chain can compile.
2. Export its exact source bytes (including all imported packages, embedded
   files, target-specific files and assembler dependencies), retaining relative
   paths. Append a new archive and its entry to the lock in build order.
3. Review the exported source, its file list, and its SHA-256 digests.
   The snapshot's source list must match that revision's compiler inputs.
4. Run cold verification and the full regression suite. Do not promote a
   snapshot solely because it contains a desirable new feature.
5. Only then adopt the new features in live compiler dependencies.

Cold compilation cost and repository storage grow with the chain. Retain
older snapshots as long as newer snapshots require them; skip redundant
snapshots only after an independent cold rebuild proves that the shortened
chain works. Ordinary cached builds still compile live Stage 2 exactly twice.

Gen 1 may differ from Gen 2 because it was built by a frozen backend.
Gen 2 and Gen 3 both use the evolving backend; their byte equality proves
the fixed point. Do not modify the original `stage1/` to implement a new
Stage 2 feature.

### Intentional bridge migration: Windows UTF-8 paths (2026-12-05)

A native Windows CI runner with a non-Chinese ANSI code page exposed a real
Unicode path bug: the frozen Windows runtime read arguments with
`GetCommandLineA`, turning non-representable filenames into `?`. New Stage 2
runtime alone cannot fix this: Gen 1 embeds the frozen Stage 1 runtime, so
Gen 1 and Gen 2 would no longer be byte-identical.

This reviewed migration changes **only** `stage1/runtime/windows_os.asm` and
the import whitelist in `stage1/pe.qi`, updating their hashes in
`stage1/SNAPSHOT.json`. The `stage0/pe.py` runtime import whitelist is updated
as well. All other frozen source files remain pinned. Both frozen and evolving
Windows runtimes now convert `GetCommandLineW` to UTF-8 and use `CreateFileW`
for compiler input/existence checks; transient UTF-16 path buffers use raw
heap allocations with explicit release. Checked filesystem reads also use the
wide entry point. The behavior remains subject to the full byte-identical
fixed-point gate, including `python verify.py --cold`.

This is **not** a blanket claim that every Win32 API in Qi accepts Unicode
paths; other ANSI-based APIs will need separate audits when required.

## Tokens are a *measurement*, not a target

```
python tests/metrics/stage2.py --history 20
python tests/metrics/stage2.py --history 10 --working-tree
```

The report at `build/metrics/stage2-history.json` contains exact Git commit
hashes, token counts for **all Stage 2 compiler `.qi` files** (`src/`),
separate Stage 2 assembly/float-runtime tokens, **AI_SPEC tokens**, and per-file
source counts. All categories use the same fixed `cl100k_base` tokenizer.
All historical points are computed from actual Git tree objects, not copied
from current files. Stage 1's frozen source/runtime is tracked in a separate
bucket to avoid double-counting the compiler implementation. Token history
is generated on demand; CI instead checks native Windows and Linux compilers.

A change in tokens is **not proof of a performance improvement**. Compare
like-for-like behavior, correctness, self-hosting, end-to-end agent tool calls,
and total context when evaluating the design. Some features rightfully grow
the implementation while making Qi applications dramatically shorter.

## Bootstrap wall-time and binary-size measurements

Every successful `python build.py` also publishes `build/metrics/bootstrap.json`
with the **platform**, a wall-time observation for each compiler phase,
exact **binary file sizes in bytes**, and SHA-256 digests for:
`seed`, `stage1`, each `bridge_N`, `stage2_gen1`, `stage2_gen2`, and `stage2_final`. Only
verification builds also record `stage2_gen3` and set `fixed_point: true`.
Ordinary builds set `fixed_point: null` (not checked), have four plus the number of snapshots
compilation phases on a cold cache, and publish Gen 2. `python tests/metrics/test_bootstrap.py`
validates the recorded files and checks the fixed point when requested.
A failed or interrupted build cannot leave a stale success measurement.

These numbers are **not reproducible constants**: wall time varies by machine,
OS, load, and antivirus. Compare timings on identical hardware, and keep the
platform field. Git history permits exact old source-token counts, but
**does not reconstruct a historical compiled binary size or build time**.
The Windows GitHub Actions job runs the compiler at each pushed commit and
uploads `qi-bootstrap-timing-binary-sizes` containing that commit's real
`bootstrap.json`. Historical timing/size trends require collecting these
artifacts from equivalent CI runners, not extrapolating from source size.

The `stage2.py` JSON report includes `latest_local_bootstrap` only if a
validated build record exists; that observation is clearly separate from
the Git-source history. Run `python tests/metrics/stage2.py --history 20` for source history and `python tests/metrics/measure.py` for cross-language measurements.

## Source LOC and *real* compiler performance

`tests/metrics/stage2.py` now measures, for each exact Git revision,
**physical lines, nonblank lines, code lines, comment-only lines and blank
lines** for Stage 0 Python, Stage 2 Qi, runtime, frozen Stage 1, and the
AI spec. Code LOC excludes whitespace-only lines and full-line comments
(`#` for Python/Qi; `;` for private assembly). It is a stable text metric,
**not** a statement count or a lexical parser. Multiline literals count as
physical lines. `AI_SPEC.md` headings are not code comments; its physical
line count and tokens are shown separately.

Benchmark real compilation using the *same* compiler and source inputs:

```
python tests/metrics/build_perf.py --runs 5
python tests/metrics/build_perf.py     # repeated compiler benchmarks (independent of verify.py)
```

`build/metrics/compile-perf.json` records repeated wall time for native
`qi check` (parse + semantic check), `qi build --asm-only --asm ...`
(parse + semantic check + assembly text generation), and complete native
`qi build` (including assembling and writing the executable). It validates
that the normal build and assembly-only mode generate **identical assembly
bytes** and that the output self-hosts byte-identically. The differences
between medians are rough phase estimates, not instrumented CPU-only timings;
`--asm-only` also writes a multi-megabyte assembly file. CI uploads a separate
`qi-real-compiler-perf` artifact using the same workflow runner for each
individual commit. Compare timings only on similar hardware/OS.

**Important:** Qi directly generates x86-64 PE or ELF machine code. There is
*no C compiler* in the bootstrap pipeline. The Python Stage 0 includes its own
assembler; later stages are native Qi binaries with their own assembler.

## Safe development-mode reuse of the frozen bridge

```
python build.py                     # default: cached frozen chain + two Stage 2 compilations
python build.py --cold              # force fresh seed/Stage 1/bridges; compile through Gen 2
python build.py --clean             # remove build/ and force a fresh bootstrap
python verify.py                    # compile through Gen 3, check Gen 2 == Gen 3
python verify.py --cold             # cold bridge + byte-identical fixed point
python test.py                      # all tests; uses the existing build/qi.exe, never builds
python test.py --linux-vm           # same tests plus real Linux QEMU
```

The default reuse mode (`--reuse-stage1` remains an explicit alias) checks SHA-256 of every frozen compiler binary,
compares a fingerprint of all `stage0/*.py`, the Stage 1 and bridge locks,
build scripts, Python runtime/platform, and repository location. A missing/mismatching
fingerprint falls back to the cold bootstrap. **Stage 2 is compiled twice in an ordinary build**; `verify.py`
compiles it a third time and requires Gen 2 == Gen 3 byte-identical output. Stage 0 reads its runtime
from `stage1/runtime/` rather than mutable `runtime/` so the frozen bridge is
actually independent of future Stage 2 runtime changes.

Cached phases appear in `bootstrap.json` with `seconds: null` and
`cached: true`, plus a top-level `mode` and `reused_stage1` flag.
The report schema is 4, with `frozen_stages`, `bridge_commits` and mode
`reused_frozen_bridge` (the legacy `reused_stage1` flag means the whole chain was reused). A normal build does not claim a verified fixed point;
`fixed_point` is `null` and `stage2_gen3` is absent. The faster
warm-developer-loop number must never be presented as a faster compiler.
Always compare `mode: cold` results separately from cached runs.

10× cold-compilation is **not proven**. The remaining expensive phase is
assembly + relocation/linking of a large intermediate *text* assembly stream;
possible future projects include eliminating that round-trip via direct
machine-code emission and indexing the front end's symbol lookups. Require
controlled measurements and byte-identical behavior before accepting such
changes, rather than adding a complex implementation on speculation.

## Stage 2 structured assembler evolution

The Stage 2 compiler's default backend now encodes `AsmProgram` with typed
`AsmItem`/`AsmOperand` records; old text-assembly mode remains as
`qi build --legacy-asm`. The frozen Stage 1 binary is unaffected.
`tests/metrics/test_structured_asm.py` asserts byte-exact PE and ELF parity
for multiple native tasks and the entire Stage 2 compiler. The native
`build_perf.py` report compares `structured_native` and `legacy_native`
rather than presenting `--asm-only` as a stage of the new path.
See [`STRUCTURED_ASM.md`](STRUCTURED_ASM.md).
