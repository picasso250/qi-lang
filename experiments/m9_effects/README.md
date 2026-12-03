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

- Conceptual input: 73 lines.
- Generated Qi output: 112 lines.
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
No general AST integration; no imported-signature discovery, generics,
lambda/method dispatch, cross-package effects, external binary interfaces,
or precise source locations. Arbitrary Qi input is NOT supported.
The sample uses a relative import configured for generation into build/.
A line-oriented transformer is not robust against braces in strings.

Before adopting native !T: validate actual benefit against existing Qi ?,
the public error ABI, explicit error conversions, recursion and polymorphism,
and stable diagnostics across package boundaries.

Conclusion: this is a reversible working experiment, NOT an adoption decision.
