# Qi standard-library source root (M9.1)

`import "std/fs"`, `import "std/os"` and `import "std/flag"` load ordinary Qi
packages from `std/` next to the compiler installation root
(`build/qi.exe` -> `../std/`).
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

## M9.4: `std/flag`

`flag` is a small command-line parser built entirely from ordinary Qi: one
`FlagSet` value, three registration methods (`bool`, `i64`, `string`), one
`parse` call, and typed getters. It has no global state, no reflection and no
external dependency, and every parse failure is a nominal `flag.Error` returned
through the open `!T` model.

```qi
import "std/flag"

fun main(): void {
    let flags = flag.new_set()
    flags.bool("verbose", false, "verbose output")
    flags.i64("port", 8080, "listening port")
    flags.string("output", "out.txt", "output file")
    flags.parse_or_exit("app", argv[1..])
    println(itoa(flags.get_i64("port")))
    println(itoa(flags.args().len))
}
```

Rules worth remembering:

- `-name=value`, `-name value`, `--name=value`, `--name value` are equivalent.
- A bool flag never consumes the next word: `--verbose build.log` leaves
  `build.log` positional. Use `--verbose=false` to turn it off explicitly.
- `--` ends option parsing; `-` alone and `""` are positional.
- Repeated input keeps the last value; a duplicated registration fails `parse`
  with `Error.DuplicateFlag`; every `parse` call restarts from the defaults.
- Getter misuse (unknown name or wrong type) is a programming error and panics
  with the flag name and both types, instead of returning an option.
- `e.message()` on the open error yields only `Type.Variant`; call
  `e.as(flag.Error)` first for the readable text (as `parse_or_exit` does).

Not supported on purpose: subcommands, environment variables, config files,
`-abc` grouping, `-n5` gluing, repeated-flag lists and a built-in `-h`.

Tests: `python tests/stdlib/flag_run.py` (unit blocks, PE/ELF builds, real CLI
and usage errors).
