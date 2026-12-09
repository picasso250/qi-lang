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

## Follow-up: function-granular consuming lowering

Sema now returns IrProgram. After a function has been checked, its executable
body and contracts are lowered and the AST references released. Tests are
checked in all modes but lowered only when selected for the test runner;
the runner itself is built directly in IR. Float text runtime functions are
lowered by the same sema entry. Check/lint do not generate executable IR.
Closures are still lowered in their original ID order at the end of sema.
This removes the final whole-program lower_program pass and avoids keeping
both complete executable trees live. It is not per-expression direct lowering:
sema still annotates and rewrites each function's AST before converting it.

Six rotated samples after one warmup (same ordered master sources, explicit
std root, Windows process peak working set):

| Metric | Master | Full-tree IR (5160320) | Function-granular IR |
|---|---:|---:|---:|
| Check seconds | 0.43198 | 0.43177 | 0.43746 |
| Check peak MiB | 87.13 | 87.19 | 87.21 |
| Build seconds | 0.84400 | 0.85247 | 0.89378 |
| Build peak MiB | 187.31 | 203.73 | 167.72 |
| Compiler bytes | 1042944 | 1050624 | 1051136 |
| Compiler lines | 20638 | 20890 | 20873 |
| Compiler tokens (cl100k_base) | 198423 | 201245 | 201417 |

All three produce byte-identical PE and ELF for common inputs. Cold fixed
point (11.497s), all 70 regression suites, f-string tests, 10 structured vs
legacy backend images, and independent source-only bootstrap passed. Six
exhaustiveness mutations and the AST-to-IR bypass mutation passed. Native
Linux execution was not tested. Compared with full-tree IR, peak working set
is down 17.7% and build time up 4.8%; versus master, down 10.5% and up 5.9%.
Retain experiment for review, no master merge yet. A next architectural
question is whether the remaining mutable per-function syntax tree should be
replaced by direct semantic construction rather than another copying pass.
