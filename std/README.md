# Qi standard-library source root (M9.1)

`import "std/fs"` and `import "std/os"` load ordinary Qi packages from
`std/` next to the compiler installation root (`build/qi.exe` -> `../std/`).
These APIs remain experimental. M9.3 introduces checked `fs.read` and
`fs.list_dir` on both targets without changing frozen Stage 1.

The `std/` namespace is reserved: it never resolves to a project's own
`./std` folder. Use `--std-root PATH` to select a custom standard-library root.
The default is `../std` relative to the compiler executable's directory (or
`./std` relative to that executable directory if installed side by side).

A folder package may contain common `*.qi` files and target files named
`*_windows.qi` / `*_linux.qi`. `--target` selects which variant loads;
non-target files are not parsed, checked, emitted, or linked. The same logic
applies to root directory packages and imported relative packages. `qi fmt`
operates on source files independently, without target filtering. Explicitly
named individual root source files are compiled as requested.

Old relative folder imports such as `import "../../lib/fs"` still work.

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
