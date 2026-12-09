# Full backend typed-tree IR experiment

Baseline: a4d1595. Scope: every executable expression, statement, function,
closure and block passed to code generation, including generated test runners.
This is a separate backend representation, not yet a syntax-only AST: sema
still mutates the checked AST, and resolved declaration metadata is shared.
No change to user syntax, runtime ABI, instruction selection or target set.

Lowering exhaustively handles AST kinds, rejects missing required operands,
unresolved expression types and layout queries, removes stale operand fields
and type-only arguments to error.as/is, and normalizes method calls to direct
calls. Backend visitors walk normalized operands rather than repeating the AST
shape switch. Codegen no longer guesses missing expression types. IR remains
a flat tagged tree, not a canonical payload union or SSA. Empty sentinels and
empty containers are shared by the lowering invocation and must not be mutated.

Validation: cold self-host fixed point; all 70 regression suites; f-string
and backend parity checks; isolated source-only bootstrap with six kind
mutations and rejection of an AST passed directly to the backend entry.
Both PE and ELF output are byte-identical to baseline for the same ordered
baseline compiler sources. Linux native execution was not measured.

## Measured cost (Windows)

Six alternating samples after one warmup, same ordered source list and std
for common checks/builds; each compiler also built its own ordered source
list and matched its installed binary. Peak working set from Windows process
memory counters, not GC heap size. Medians:

| Metric | Baseline | Experiment |
|---|---:|---:|
| Common check seconds | 0.43247 | 0.43291 |
| Common check peak MiB | 87.10 | 87.16 |
| Common build seconds | 0.83799 | 0.85141 |
| Common build peak MiB | 187.32 | 203.76 |
| Own source build seconds | 0.84906 | 0.86001 |
| Own source build peak MiB | 187.31 | 205.98 |
| Compiler bytes | 1042944 | 1050624 |
| Compiler lines | 20638 | 20890 |
| Compiler tokens (cl100k_base) | 198423 | 201245 |

Initial full copy had much higher build/working-set cost (about 39%/28%,
using directory source discovery); shared empty nodes and vectors substantially
reduced the overhead. The initial benchmark's installed binary equality check
failed because directory order differed from the explicit bootstrap source list;
final comparison uses the exact explicit list and verifies both self builds.

Decision: keep as a reproducible experiment pending review. The boundary is
real and useful, but remaining mutable checked AST, duplicated node taxonomy,
and flat IR fields are not eliminated. Do not call this a finished AST/HIR
redesign or claim a measured agent productivity improvement.
