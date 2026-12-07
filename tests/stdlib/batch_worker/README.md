# Persistent differential-test transport

The flate, gzip, zip and tar drivers run one native worker per suite by
default. The original command-line/stdin-to-EOF interface remains available.
The driver compares the first request of each command mode against an
independently launched process, and retains all existing fixtures/assertions.

Set QI_TEST_ONE_SHOT=1 to use a fresh process for every request (A/B baseline).
Set QI_TEST_BATCH_COMPARE=1 to compare every batched reply byte-for-byte with
a fresh process. Both modes use the same compiler, fixtures and assertions.
Requests are sequential, with a bounded base64 frame, a reserved response
terminator, a 30-second request deadline, stderr drain, EOF/exit validation,
and kill/reap on failures. This is a local test-only transport, not an API.
The four suites still compile both Windows and Linux targets and execute the
host target.

Do not apply this transport to tests that deliberately require a process
restart, e.g. tests/kv/run.py recovery and persistence checks.

## Windows baseline, 2026-12-07

Same compiler SHA256 41D2375B8D2A3855E70AAC841AE6CC07A92B7DFAADFAA58DF2EC5275BCAA9FA1.
All 1746 responses matched the original one-shot transport byte-for-byte.
The four-suite one-shot/batch wall times were 10.501 / 2.710 seconds (3.87x).
Default mode: 4 workers + 10 independent CLI mode checks instead of 1746
fresh processes. Both modes built and ran all original fixtures/assertions.

Full default python test.py: baseline 72.667 seconds (main aac7559),
batch 64.754 seconds (worktree based on 6b934b9, docs-only intervening commit),
both exit 0, zero lost ETW events. Process tree records 4784 -> 3086,
file open requests 157622 -> 131006, delete requests 1764 -> 1751.
Direct physical disk write requests 29.93 -> 36.71 MiB, whole-machine C:
74.82 -> 83.27 MiB. This is not a controlled SSD-write improvement:
different worktrees, initial file caches and background activity; process
counts also differ outside the changed suites. The benchmark demonstrates
fewer process starts and faster tests, not reduced physical write bytes.
Real Linux guest execution, bootstrap and optional stress tests not run.

## JSON, Base64 and CSV — phase 2

The file-oriented drivers now pass payloads through the same persistent
transport. Replies use base64 framing to preserve arbitrary bytes, embedded
newlines and output without a trailing newline. Real file-input CLI checks
remain for every mode, and QI_TEST_ONE_SHOT retains all original file-input
calls. CSV zero-field panic remains a separate process.

Default differential calls: JSON 276, Base64 177, CSV 164 (617 total).
Default batch: 3 workers + 8 one-shot file checks instead of 617 fresh
processes; 609 input file writes avoided (447 temporary-file creations for
JSON/Base64 and 162 repeated CSV writes).

Windows A/B with identical compiler: JSON 2.134 -> 0.543 s;
Base64 1.251 -> 0.294 s; CSV 1.142 -> 0.330 s.
Total 4.527 -> 1.167 s (3.88x).
Full response parity: JSON stress 625, Base64 stress 1029, CSV 164;
1818 responses identical to one-shot file-input mode.
All default python test.py suites passed in 59.872 s, exit 0.
This final run used ordinary permissions because the dedicated ETW probe
was awaiting UAC; no new physical SSD-write measurement is claimed.
Real Linux execution and bootstrap were not run.
