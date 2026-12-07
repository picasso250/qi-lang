# LazyGuard: native ETW proof of concept (Windows x64)

This is a read-only process lifecycle event consumer, not an antivirus or
a driver. It subscribes to an existing ETW session via OpenTraceW,
ProcessTrace and CloseTrace, using Qi's native Win64 function pointer.
The process provider is Microsoft-Windows-Kernel-Process (keyword 0x10).
Only event ID 1/2, PID, parent PID and event version are recorded. No
command lines, executable contents, network data, hooks or enforcement.

Build with the existing compiler:
    build/qi.exe build --target windows -o build/lazyguard-etw.exe experiments/lazyguard_etw/listener.qi

Ordinary-user decoder test:
    build/lazyguard-etw.exe --self-test

For ABI verification, layout.c can be built with an x64 Windows C compiler;
it prints the Windows header structure sizes/offsets used by the listener.
The C file is a development oracle only; the listener uses Qi and the
standard library's native memory helpers, with no linked C/C++ or .NET dependency.
The local provider manifest was inspected with Get-WinEvent -ListProvider.
Supported process-start versions: 0 through 3; stop versions: 0 through 2.
Unknown/truncated layouts are counted, not guessed. Start events include
the designated parent PID, which is not necessarily the creating process.

The callback performs bounded scalar operations and uses a 512-row
fixed-capacity buffer plus counters (overflow explicitly counted).
It does not allocate, print, block or access files inside the callback.
This is a bounded smoke probe, not a permanent monitor: it prints its
buffer at the end. The controller owns the session lifetime.

For actual kernel-event verification, launch smoke.ps1 in an elevated
PowerShell with -ResultDir pointing to a newly created directory. It starts
a uniquely named realtime session with logman, launches five harmless cmd
children, verifies their starts/stops and parent IDs, and stops the
session in finally. It does not alter other sessions, install drivers,
create startup entries or modify security settings. A cancel.flag in the
result directory suppresses the smoke run. This first version uses the
Windows logman controller rather than implementing session creation in Qi.

Current validation: x64 layout probe and synthetic decoder test passed
(all supported versions, invalid provider, truncated/unknown payloads,
buffer overflow). On 2026-12-07, the elevated real-time smoke test passed:
all five test child process starts and stops were received, each start
had the expected parent PID, and the listener exited successfully after
the controller stopped its session. The listener reported 28 events,
15 starts, 13 stops, zero rejected layouts and zero local buffer overflows.
ETW lost-event accounting and sustained performance remain unmeasured.
