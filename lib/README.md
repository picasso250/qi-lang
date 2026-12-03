# Qi standard package experiment (not yet a stable standard library)

`lib/fs/` and `lib/os/` are ordinary folder-as-package Qi modules with no
compiler privileges, global import search path, new builtins, or changes to
current bootstrap behavior. Import them using paths relative to the caller;
for example, from `tests/stdlib/smoke.qi`:

```qi
import "../../lib/fs"
import "../../lib/os"
```

Provisional API surface:

- `fs.exists(path): bool`, `fs.is_dir(path): bool` are wrappers over existing
  OS primitives; `fs.exists` follows `file_exists`'s open/readability-based
  semantics, **not** a reliable test for every kind of filesystem node.
- `fs.write(path, bytes): result[i64, fs.Error]` and
  `fs.remove(path): result[void, fs.Error]` have coarse `Io` errors.
- `fs.read_unchecked(path): list[u8]` cannot distinguish an empty file from
  a failed read. `fs.list_dir_unchecked(path): list[str]` has the same problem
  for empty directories vs failed enumeration.
- `os.pid(): i64` and `os.run_unchecked(path): i64`. Linux `os_run` returns
  child status 127 when `execve` fails, indistinguishable from a program
  legitimately exiting 127; Windows launch failures return -1. It would be
  unsound to claim `os.run` returns a reliable `result` until the raw OS
  operation supplies an unambiguous status.

**What this experiment establishes:** Qi can organize basic capabilities in
namespaced packages without any language or compiler changes. **What remains
open:** reliable, cross-platform error reporting; path/permission semantics;
package discovery (`std/` search); platform-specific `.qi` files; and how to
expose low-level capabilities without growing public global builtins. Avoid
freezing API details until these are tested across both OSes.

Tests: `python test.py` (Windows host smoke plus cross-target build), or
`python test.py --linux-vm` (also runs the same fixture in an actual Linux
QEMU guest). The legacy global builtins remain for bootstrapping.
