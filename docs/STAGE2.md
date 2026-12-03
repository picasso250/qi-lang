# Stage 1 → Stage 2: a measured compiler evolution

## Source of truth

- `stage0/`: original Python compiler; bootstraps **only the frozen Stage 1**.
- `stage1/*.qi` plus `stage1/runtime/*`: one deliberately frozen, reviewed
  snapshot of the self-hosting compiler and its embedded native runtime.
  Its file digests are checked against `stage1/SNAPSHOT.json` before any build.
  The digests normalize CRLF→LF to work identically after Windows/Linux checkouts.
- `src/*.qi` plus `runtime/*`: the **only evolving compiler**: Stage 2. All
  new development goes here; the old `src/` path stays stable for test runners.
- `docs/AI_SPEC.md`: active language reference; not part of the compiler's
  source-token tally, tracked independently to expose prompt-reading cost.

## Four-stage bootstrap

```
Python Stage 0 ──frozen stage1/*.qi──> seed
seed           ──frozen stage1/*.qi──> Stage 1 binary
Stage 1 binary ──evolving src/*.qi──> Stage 2 gen1 binary
Stage 2 gen1  ──evolving src/*.qi──> Stage 2 gen2 binary
                                     assert gen1 == gen2, byte for byte
```

Use `python build.py` or `python verify.py` (automated quick gate), and
`python verify.py --full` for all historical tests and real Linux QEMU.
The frozen compiler's own embedded native runtime is stored under
`stage1/runtime/`, so it cannot drift along with Stage 2 runtime updates.

**Important limitation:** Stage 2's *source* can use every feature Stage 1
already knows (e.g. `f"..."`, map indexing and `err x`) without teaching
Python Stage 0 that syntax. When Stage 2 implements a *new* syntax unsupported
by the frozen Stage 1, its own source must not require that syntax yet. To
adopt newer syntax in Stage 2's implementation would require an intentional
new bootstrapping bridge or Stage 1 snapshot migration. This architecture
reduces the required Stage 0 maintenance, but it does not repeal the
compiler bootstrapping problem.

Do not edit `stage1/` to fix a Stage 2 bug. If a new bridge is necessary,
record the reason, create/review a new Stage 1 snapshot, update its lock,
and re-run full bootstrap regression.

## Tokens are a *measurement*, not a target

```
python tests/metrics/stage2.py --history 20
python tests/metrics/stage2.py --history 10 --working-tree
```

The report at `build/metrics/stage2-history.json` contains exact Git commit
hashes, token counts for **all 11 Stage 2 compiler `.qi` files** (`src/`),
separate Stage 2 assembly/float-runtime tokens, **AI_SPEC tokens**, and per-file
source counts. All categories use the same fixed `cl100k_base` tokenizer.
All historical points are computed from actual Git tree objects, not copied
from current files. Stage 1's frozen source/runtime is tracked in a separate
bucket to avoid double-counting the compiler implementation. CI runs the
history measurement for each pushed commit and uploads the JSON report.

A change in tokens is **not proof of a performance improvement**. Compare
like-for-like behavior, correctness, self-hosting, end-to-end agent tool calls,
and total context when evaluating the design. Some features rightfully grow
the implementation while making Qi applications dramatically shorter.

## Bootstrap wall-time and binary-size measurements

Every successful `python build.py` also publishes `build/metrics/bootstrap.json`
with the **platform**, a wall-time observation for each compiler phase,
exact **binary file sizes in bytes**, and SHA-256 digests for:
`seed`, `stage1`, `stage2_gen1`, `stage2_gen2`, and `stage2_final`.
`python tests/metrics/test_bootstrap.py` verifies the recorded sizes and
hashes against actual binaries and checks the Stage 2 fixed point.
A failed or interrupted build cannot leave a stale success measurement.

These numbers are **not reproducible constants**: wall time varies by machine,
OS, load, and antivirus. Compare timings on identical hardware, and keep the
platform field. Git history permits exact old source-token counts, but
**does not reconstruct a historical compiled binary size or build time**.
The Windows GitHub Actions job runs the compiler at each pushed commit and
uploads `qi-bootstrap-timing-binary-sizes` containing that commit's real
`bootstrap.json`. Historical timing/size trends require collecting these
artifacts from equivalent CI runners, not extrapolating from source size.

The `stage2.py` JSON report includes `latest_local_bootstrap` only if a
validated build record exists; that observation is clearly separate from
the Git-source history. The full `verify.py --metrics` gate prints both.
