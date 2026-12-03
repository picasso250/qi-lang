# Qi M9.1 — Installed standard imports and target-specific Qi source

Implementation scope (2026-12-03): `src/qi.qi` extends the existing
folder-as-package loader. This is a compiler/packaging improvement, **not**
M9.2's `!T` error-propagation syntax experiment and not yet a finalized
standard-library design.

## Rules

1. `import "std/fs"` and `import "std/os"` resolve from an installed `std/`
   source root, rather than a project's directory. The default is `../std`
   relative to the compiler executable's directory, with the sibling `std`
   fallback for stand-alone layouts. `--std-root PATH` overrides that default.
   No implicit current-working-directory fallback is allowed for this reserved
   namespace. Each `std/` segment must be an ASCII identifier, preventing
   traversal and separator ambiguities. Legacy relative paths still work.
2. Directory packages combine shared files (`*.qi`) with at most one target
   implementation per basename: `*_windows.qi` or `*_linux.qi`. Selection
   happens **before parsing** and depends on `--target`, never the host OS.
   The same rule applies to imported packages and root package directories.
   Explicit named root `.qi` inputs remain explicitly compiled as requested.
   `qi fmt` processes source text independently of selection.
3. Missing target-usable imported packages report `E0502`; duplicate exports
   or import aliases use existing `E0201` / `E0503`. Circular imports remain
   `E0501`. No new syntax, prelude names, or runtime binaries.
4. `std/fs` and `std/os` initially mirror the pre-existing experimental
   wrappers in `lib/`; `std/os/os_windows.qi` and `std/os/os_linux.qi` expose
   `build_target()` as a simple real platform-source selection example. These
   packages are not advertised as stable APIs. Existing `lib/net/` stays
   untouched until the M9.3 standard-library migration.

## Verified behaviors

- `python build.py` produces byte-identical Gen1/Gen2.
- `python tests/m9/run.py` checks both output targets, native Windows
  execution, clean external working directories, local import shadowing,
  explicit standard-root relocation, selected and non-selected invalid source,
  directory root packages, `qi test` native and cross-target emission,
  missing implementation, duplicate declarations and import aliases,
  reserved-path traversal rejection, legacy relative imports and cycles.
- `python test.py --linux-vm` includes new `m9_std` actual Linux ELF execution
  in QEMU alongside M8 TCP and existing suites, including the independent
  exit-7 negative control. No kernel/initramfs runtime changes were needed.

## Deferred to later M9 milestones

- Real, stable filesystem/process/network API designs and migration of net.
- Target-specific filesystem capability exposure; `build_target()` is a tiny
  proof of source selection, not a replacement for `host_os()`.
- Type/effect model (`!T`) feasibility PoC, explicit error unions, ABI choices.
- Automatic distribution/installation of the compiler together with std/.

The compiler's default layout contract is documented; packaging a standalone
release must ship the `std` directory or pass `--std-root` explicitly.

## M9.1.1: platform-specific test files

Both `foo_windows_test.qi` and `foo_test_windows.qi` (and their Linux
counterparts) are test-only files. `qi check` and `qi test` on a root directory
select only the files for the chosen `--target`. `qi build` excludes ALL
`*_test.qi`, `*_test_windows.qi`, and `*_test_linux.qi` files. Platform
selection is checked before parsing, so an invalid or unsupported test for
the other platform cannot break cross-compilation.

Prefer `foo_windows_test.qi` / `foo_linux_test.qi` for new files, so test
files consistently end in `_test.qi`. The alternative suffix order is
accepted for compatibility, not encouraged as a style.
