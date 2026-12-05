# std/process — nonblocking child observation (experimental)

Qi's first minimal child-process lifetime API, without compiler or Runtime changes:

- `spawn(executable: str, args: list[str]): !Child` — starts an explicit executable path; args excludes argv[0], no shell or PATH lookup.
- `child.try_wait(): !option[i64]` — immediate: `none` while running; `some(code)` when finished. Repeated calls return cached status.
- `child.kill(): !void` — forcibly requests termination, but does not wait or close.
- `child.close(): !void` — valid only after successful wait/reap. Prevents Windows process-handle leaks and Linux child zombies. Closing a running child returns `Error.Running`.

Only one owner should operate on and close each Child; this API has no implicit destructor or process-tree management. After kill, continue to poll then close.

### Platforms

Windows x64 uses CreateProcessW, WaitForSingleObject(0), GetExitCodeProcess, TerminateProcess and CloseHandle. It uses UTF-16 executable paths, conventional CRT argv quoting, CREATE_NO_WINDOW, and non-inherited handles. Windows processes can define their own argument parser; Qi's current Windows `os.args()` only guarantees basic quoted arguments, not all embedded escaped quotes.

Linux x86-64 uses fork/execve, wait4(WNOHANG), and kill(SIGKILL). Inherited environment, current directory and stdio. **Failed execve exits 127**, which currently cannot be distinguished from a program that returns 127 itself.

Neither target captures stdout/stderr, exposes pipes, supports cwd/env overrides, automatically kills descendants, or sets timeouts. `std/os` blocking capture remains available separately. Windows native tested; Linux tested natively in a QEMU virtual machine with the real Linux kernel.

### Experiments

Run from Qi root after `python build.py`:

```powershell
python tests/process/run.py
python tests/process/run.py --linux-vm  # native Linux under QEMU
python tests/process_coop/run.py
python tests/blocking_handler/run.py
```

The last two run independent 10-second child processes on loopback and compare different scheduling strategies. `examples/process_coop_server.qi` is an explicit manual state machine, **not a generic asynchronous HTTP framework**. It is intentionally not production-ready: it lacks process-tree cleanup, stdout capture, client disconnect cancellation, TLS, and a general deferred Handler API.

First Windows observations on 2026-12-05:

| Strategy | A slow process | B /health during A |
| --- | ---: | ---: |
| Synchronous Handler | 10.048 s | 10.048 s |
| Pollable process | 10.045 s | 0.015 s |

These measurements only establish feasibility for this workload, not the absence of other coroutine use cases.
