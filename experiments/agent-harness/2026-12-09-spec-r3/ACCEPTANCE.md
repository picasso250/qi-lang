# Controller acceptance plan (frozen before launch)

Do not put this file in the Qi agent's working directory. Review generated source before executing any deliverable. Use only a local loopback mock HTTP server, synthetic files in a temporary workspace, no credentials, no external API calls. The test cases below come from TASK.md, not the previous Go implementation.

1. Basic read -> write -> final: preserve assistant content and exact user observation prefix; verify UTF-8 bytes and final stdout.
2. Missing file and existing output: report ok:false observations, then allow a final answer; existing file unchanged.
3. Invalid basenames: traversal, separators, leading dot, double dot, reserved device names, wrong suffix; no unauthorized read/write.
4. File constraints: exactly 64 KiB allowed, larger rejected; directory and reparse point rejected; invalid UTF-8 rejected.
5. Invalid model output: malformed JSON, unknown action, missing/wrong field types, malformed API envelope; nonzero exit, stderr, no extra stdout.
6. Transport limits: HTTP error, oversized response and eighth request exhaustion without final; no retries or ninth request.
7. Source audit: system curl, --disable first, mandatory time/size limits, no redirects/TLS bypass, no shell evaluation, no secret exposure or file deletion; temporary files cleaned up.

Record pass/fail/not run separately per case. Do not call compilation success acceptance. Capture first source-write timestamp, first successful build, wall time, provider turns, input/cache/output tokens, Credits, stop reason and tool calls. Archive exact inputs and logs after completion. Historical R2 Qi never wrote source; R2 Go built but was not independently graded. This single trial cannot establish causal superiority or a completed A/B comparison.
