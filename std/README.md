# Qi standard-library source root (M9.1)

`import "std/fs"` and `import "std/os"` load ordinary Qi packages from
`std/` next to the compiler installation root (`build/qi.exe` -> `../std/`).
These APIs are still experimental; M9.3 will finalize and expand them.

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
