# Standard-library zero-shot baseline

Every row is one independent session: the agent read only `docs/AI_SPEC.md`
and the existing `std/` sources, then wrote the module, its tests, and
reported its own iteration count. Rows are added as modules are built; the
table is evidence, not a benchmark harness.

| Module | Lines | `qi check` rounds | First-round diagnostics | Wall time | Notes |
| --- | ---: | ---: | --- | ---: | --- |
| `std/hash/crc32` | 109 | 1 | 0 | 8.5 min | Algorithm is common in training data and the rules are rigid. The agent itself called this "a baseline sample rather than strong evidence for the low-corpus-tax claim". |

## What a row does and does not show

A one-round pass on a well-known algorithm proves the language is writable by
an agent that already knows the algorithm. It does not separate "the language
is learnable" from "the task is familiar". Rows for tasks that stress syntax
breadth (closures, `!T` composition, missing generics) carry more weight than
rows for tasks whose difficulty lives in their algorithm.
