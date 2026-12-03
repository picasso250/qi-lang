# M9.2 research — restricted !T to ordinary result[T,E]

Status: working proof of concept, NOT a Qi compiler or syntax feature.
This experiment is confined to a separate branch.

## Reproduce

From the project root, with an existing Qi compiler and QEMU Linux runner:

    python experiments/m9_effects/test.py

The test lowers the conceptual probe.qix into build/m9_effects_generated.qi,
compiles it using the UNCHANGED Qi compiler, runs native Windows and a real
Linux ELF in QEMU. The fixture confirms success, fs.write failures,
net.connect invalid-address failures, and LocalError.Empty propagation.

## Per-function error-set inference

- write_note(path)       -> Fs(fs.Error)
- require_nonzero(n)     -> Local(LocalError)
- combined(path, flag)   -> Fs(fs.Error) | Net(net.Error) | Local(LocalError)

The external elaborator infers effects using a deliberately tiny hardcoded
registry of known real Qi API signatures and a local static call graph. It
computes a least fixed point, emits one closed error enum per function, and
inserts adapter functions to widen callee errors into caller unions.

Example conceptual source:

    fun write_note(path: str): !i64 {
        let n = fs.write(path, bytes("Qi M9 effect probe"))?
        ret n
    }

Generated Qi uses result[i64, M9EffectError_write_note] and a match wrapping
the native fs.Error in M9EffectError_write_note.Fs. Existing result[T,E]
remains an independent storable, matchable data representation.

## Actual tradeoffs (one fixture, not a benchmark)

- Conceptual input: 71 lines.
- Generated Qi output: 126 lines.
- Source sugar hides explicit match/ret propagation, generated per-function
  enums, and error-widening adapters.
- The first attempt used a single module-wide union; this incorrectly
  advertised Net and Local errors on write_note, which can only fail with Fs.
  Per-function closed inference fixes that at the cost of more compiler work.
- This external Python elaborator is NOT a production Qi type checker. It
  is not evidence native implementation would be simple.

## Explicit limitations

Static top-level named functions only; return types like !i64.
Only direct let name = call(...)? is supported; known external signatures
are fs.write and net.connect. An internal !T call is also supported.
ret value is transformed to success, and ret fail(LocalError.Tag) adds a
local error variant. These are proposed spellings, not official Qi grammar.
No general AST integration, no automatic imported-signature discovery,
generics, lambda/method dispatch, automatically inferred cross-package
contracts, stable external binary interfaces, or precise source locations.
Cross-package checks work only when a prototype manifest has been explicitly
provided. Arbitrary Qi input is NOT supported.
The sample uses a relative import configured for generation into build/.
A line-oriented transformer is not robust against braces in strings.

Before adopting native !T: validate actual benefit against existing Qi ?,
the public error ABI, explicit error conversions, recursion and polymorphism,
and stable diagnostics across package boundaries.

Conclusion: this is a reversible working experiment, NOT an adoption decision.

## M9.2 caller-side type matching and effect interfaces (next PoC)

The normal Qi `import "path"` syntax is **not changed**. Experimental source
may write typed handler arms such as:

```qi
import "app"
import "std/fs"
import "../../lib/net"

fun main(): void {
    let got = app.combined("some-file", true)
    match got {
        ok(n) => println(itoa(n))
        err(e: fs.Error) => println("file error")
        err(e: net.Error) => println(e.message())
        err(e: app.LocalError) => println("local error")
    }
}
```

The standalone experimental `typed_match.py` checker uses an imported JSON
**effect interface** to determine the expected error types without opening the
implementation. If a new error type appears in the interface, an existing
caller's incomplete match is rejected. This is deliberate: compile errors
prompt AI-authored callers to reconsider each newly possible failure.

The source-level handler uses stable type names (`fs.Error` etc.), **not**
`M9EffectError_combined`. The elaborator lowers typed arms into ordinary Qi
`match result` followed by an exhaustive match over the generated enum.
Cross-package builds through `import "app"` really compile and run on Windows
and the actual Linux QEMU guest. No change to Qi's parser, type checker,
compiler ABI, or existing `import` grammar is required for the experiment.

Run these three independent suites from the repository root:

```shell
python experiments/m9_effects/test.py
python experiments/m9_effects/test_clients.py
python experiments/m9_effects/test_diagnostics.py
```

Export a preliminary machine-readable effect interface from the provider:

```shell
python experiments/m9_effects/check.py experiments/m9_effects/probe.qix \
  --module app --emit-interface build/m9_effects_interface.json --json
```

Validate a client separately with its imported interface:

```shell
python experiments/m9_effects/check.py path/to/client.qix \
  --import-interface build/m9_effects_interface.json --json
```

The checker currently emits these **experimental, non-official** diagnostic
codes: `M9201` missing error handlers, `M9202` missing/wrong type imports,
`M9203` unresolved effect-producing function, `M9204` unexpected/duplicate
handlers, `M9205` unsupported syntax, `M9206` unknown error type in an imported
interface. Structured JSON provides missing error types and suggested imports.
A path suggestion for `net` is only a placeholder until `std/net` is installed;
relative paths must be chosen from the caller's location.

**Critical unresolved issue:** The *source* API no longer mentions generated
union names, but the *lowered Qi* still exposes public generated union types
across a package boundary so the unchanged Qi compiler can link them. This
prototype therefore demonstrates source-level ergonomics, **not** a stable
binary ABI or a solution for private type identities. The interface metadata
also identifies types using aliases (`fs.Error`), not canonical package IDs.
A production implementation must solve these separately, including import
aliasing, generics, and package-versioned public effect identities.

The sample now has 71 conceptual lines and 126 generated Qi lines. This is a
single fixture, not an efficiency or performance benchmark. Because AI agents
can tolerate boilerplate, the actual decision criterion is correctness,
clarity of compiler diagnostics, and stable published interfaces—not saving
keystrokes.

## M9.2 follow-up: real producer evolution and existing import aliases

The later negative regression now changes **real conceptual producer source**:
`write_note(path): !i64` grows a `net.connect(...)?` call while its declared
return type stays identical. Re-running static inference changes the exported
interface for that function from `[fs.Error]` to `[fs.Error, net.Error]`.
A caller which previously handled only `fs.Error` passes against the old
interface and **fails against the new one**, emitting `M9201` with exactly
`net.Error` in `missing_error_types`. This behavior requires only the JSON
interface, without access to the producer source. Adding `err(e: net.Error)`
and the ordinary `import "../../lib/net"` makes the caller pass again. The
newly elaborated producer still passes both Windows/Linux cross-checks.

The checker also recognizes **existing** `import "path" as alias` syntax:
`import "std/fs" as filesystem` permits `err(e: filesystem.Error)`, and
`import "app" as core` permits `err(e: core.LocalError)`. The generated Qi
can be checked and built for both output targets; the Windows executable
has actually run. This is a proof of the caller's source spelling and alias
handling. Manifest type identities still use prototype aliases (`fs.Error`,
`net.Error`), and the implementation uses limited path heuristics to resolve
aliases. Canonical package IDs and a stable public ABI are NOT solved.

The experiment refuses wildcard-only `err(_)` matches and empty handlers for
known effect-producing functions: introducing an error must not be silently
suppressed by a catch-all in this PoC. It also rejects unknown imported effect
types instead of dropping them from the inferred set.

Reproduce the additional checks:

```shell
python experiments/m9_effects/test_evolution.py
python experiments/m9_effects/test_aliases.py
```

This is still a **restricted line-oriented tool**, not a real parser or
control-flow checker; code outside its supported subset must be handled by
an actual Qi compiler implementation before any production adoption. The
standalone checker uses temporary diagnostic codes M9201–M9206 only.
