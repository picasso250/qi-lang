# Tiny agent harness experiments

Reconstructed 2026-12-09 from original local trial directories and JSONL logs. Exact historical task and spec snapshots, runner configurations, generated sources and tool timelines are retained. No new trials or acceptance tests were run during reconstruction.

## Research question

Can compact specifications and compiler feedback make Qi more efficient for coding agents than Go? Go's familiarity and standard library may outweigh these advantages.

## Results

| Trial | Language | Wall s | Provider turns | Input incl. cache | Cache read | Output tokens | Credits | First source write s | Executable |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| [Pilot](2026-12-08-pilot/manifest.json) | Qi | 517.94 | 113 | 2016054 | 1942528 | 64288 | 25.57 | 494.376 | No |
| [AB R1](2026-12-09-ab-r1/manifest.json) | Qi | 83.22 | unknown | unknown | unknown | unknown | unknown | none observed | No |
| AB R1 | Go | 66.41 | 33 | 207533 | 194432 | 10727 | 4.15 | 37.922 | No |
| [AB R2](2026-12-09-ab-r2/manifest.json) | Qi | 181.28 | 38 | 186747 | 153344 | 13217 | 6.17 | none observed | No |
| AB R2 | Go | 208.36 | 27 | 157817 | 127488 | 18279 | 7.31 | 153.670 | Yes |

Independent acceptance: not run in any of these five runs. Model: DeepSeek V4.1 Flash. Provider turns and Credits are reported verbatim, not independently reconciled. First source write is the first observed Write/Edit call targeting source relative to the init event, not a guarantee of successful write. Wall time is from runner status. Missing values are unknown, not zero.

- Pilot: different task, acceptEdits, terminal error Max turns (30) exceeded. Source and tests written, no executable. Exact original launch command and compiler commit unavailable. Not a controlled A/B baseline.
- AB R1: acceptEdits, 30-turn and 900-second caps. Go reported success but reported its build was denied by the permission layer; no executable. Qi has no terminal result. User cancelled the protocol and requested fresh YOLO runs without caps. Exclude from language-efficiency comparison.
- AB R2: medium effort, fresh parallel YOLO sessions, no explicit caps. Both interrupted by HTTP 429 quota exhaustion. Qi made 14 tool calls (2 Read, 12 Bash), investigating APIs without writing source. Go made 8 calls (1 Read, 5 Bash, 2 Write), wrote source, built agent.exe and wrote a local test harness. Build alone does not establish correctness.

## Interpretation and next trial

The R2 evidence shows investigation friction, not a causal language disadvantage. The old AI_SPEC may encourage too much investigation before implementation; unfamiliarity with Qi libraries and Windows process/filesystem requirements are alternatives. Shared quota and interrupted runs prevent a completed-task efficiency comparison.

Proposed A/B/C: old Qi spec, revised Qi spec, Go. Pin compiler, std, task, model, effort, permissions and environment; fresh sessions with sufficient quota. Measure first source write, first build, independent mock-endpoint acceptance, token categories and Credits. Preserve every outcome. The revised canonical spec commits 786b9c0 and 3fb4f97 have not been evaluated. Archive the exact spec actually used in each future trial.

## Evidence and limitations

Each manifest points to metrics and tool-event timelines derived from the original transcript. Raw JSONL logs and binaries remain in their original sibling project directories, identified by paths and SHA-256; they are not published because logs contain local paths and session identifiers. Preserve those directories or privately back them up. Compiler and std hashes describe surviving files at reconstruction time, not independently verified pre-run snapshots. Archived sources are historical evidence, not verified production code. Do not execute them without review. Independent grading remains outstanding.


## R3 — revised specification, single Qi trial (2026-12-09)

[Manifest](2026-12-09-spec-r3/manifest.json) · [Metrics](2026-12-09-spec-r3/qi/metrics.json) · [Independent acceptance](2026-12-09-spec-r3/acceptance.json)

Same task, compiler and std as R2; new canonical AI_SPEC at 08921de (7652 vs 9822 bytes), fresh single medium-effort DeepSeek V4.1 Flash YOLO session. R3 changes the full specification and removes the competing Go session; it is not an isolated causal test of one sentence.

Provider reports success: 188.86 s wall time, 82 turns, 1,034,460 input tokens including 1,008,768 cache reads, 27,967 output tokens, 5.46 Credits. First source write at 111.84 s; first build invocation at 114.382 s and successful result at 114.590 s; no compile errors observed. Executable 112,640 bytes. Agent corrected observation key ordering after its own local tests. No FRICTION.md was delivered.

Independent controller ran the unchanged executable against synthetic loopback HTTP: 11 cases passed, zero failed, one not run (file reparse point; prior symlink creation failed with WinError 1314). Source review confirms std/fs checks reparse attributes, but does not replace a runtime test. Source also accepts non-loopback HTTP endpoints (caller is assumed trusted by TASK) and reads environment variable presence using getenv; real credential behavior was not tested. The result is promising but not full security verification or evidence of general superiority to Go. No new Go run or independent Go grading occurred.

Archive includes exact inputs, source, launch/notification scripts, controller test, acceptance JSON, metrics and tool timeline. Original logs and binary remain in sibling project directory, hashes recorded. Bark server accepted completion notification; user subsequently reported receipt.


## R4 — Go with equivalent guidance, single trial (2026-12-09)

[Manifest](2026-12-09-guidance-r4/manifest.json) · [Metrics](2026-12-09-guidance-r4/go/metrics.json) · [Independent acceptance](2026-12-09-guidance-r4/acceptance.json)

Same common task as Qi R3, Go 1.25.6, fresh single DeepSeek V4.1 Flash medium-effort YOLO session, no explicit caps. GO_SPEC mirrors the generic opening guidance in Qi R3, substituting go doc for qi doc. No additional implementation hints.

| Metric | Qi R3 | Go R4 |
|---|---:|---:|
| Wall seconds | 188.86 | 92.45 |
| First source write (s) | 111.84 | 49.03 |
| First successful build result (s) | 114.590 | 52.333 |
| Provider turns | 82 | 33 |
| Input including cache | 1034460 | 268358 |
| Cache reads | 1008768 | 237312 |
| Output tokens | 27967 | 15911 |
| Credits | 5.46 | 3.46 |
| Tool calls | 27 | 12 |
| Source lines (physical) | 407 | 352 |
| Executable bytes | 112640 | 3408384 |
| Initial independent suite | 11 pass, 0 fail, 1 not run | 11 pass, 0 fail, 1 not run |
| Supplemental null/missing-field suite | 4 pass, 0 fail | 1 pass, 3 fail |

Both compiled successfully on the first attempt. Go is faster and cheaper in this observed pair. After inspecting Go's source, the controller added four supplemental cases and ran identical tests against both unmodified binaries: null final content, null read name, null write content, and missing final content. Go accepts JSON null into a string, allowing an invalid action rather than rejecting it immediately; all three null cases fail, while the missing-field case passes. Qi rejects all four. See [Qi supplemental results](2026-12-09-spec-r3/supplemental_acceptance.json) and [Go supplemental results](2026-12-09-guidance-r4/supplemental_acceptance.json). The added cases were not preregistered, so preserve and report the original suite separately. The contract requires wrong types to fail without another model request. No claim that these case counts are representative of all possible inputs.

The inherited controller's reparse-point skip reason was written for Qi; it does not establish Go's reparse-point handling. No runtime reparse-point test was run for either. Go checks os.Lstat and regularity rather than every reparse attribute. Neither implementation strictly limits endpoints to the stated HTTPS/loopback form; real credentials were not tested. Do not treat either as security-verified. Go's own mock test script was deleted by the agent after running; the transcript preserves its observed output. Original source, binaries and logs have not been modified. This is a more comparable pair of fresh, single-agent runs with equivalent behavioral guidance, but not a randomized or replicated comparison. No causal conclusion about the languages or general productivity is justified.
