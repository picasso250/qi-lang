# FRICTION

No compile errors or blockers. `go build` succeeded on the first attempt; `go vet` was clean.
Local mock-endpoint tests (Python, test-only) covered the happy path, read/write tool errors,
overwrite refusal, invalid/reserved names, invalid JSON, wrong field types, unknown action,
HTTP 500, >1 MiB response, and the 8-request cap.
