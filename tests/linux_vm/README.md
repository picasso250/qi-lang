# Minimal native Linux VM test harness

The Windows-hosted Qi compiler produces a static Linux ELF64 with no libc.
This harness runs the ELF against an **actual Linux x86-64 kernel**, not a
header check or an emulated test result. It does not install Ubuntu, Docker,
BusyBox or a disk image.

## Run

From the repository root:

```powershell
python build.py
python test.py --linux-vm
# Or only run the Linux checks after building Qi:
python tests/linux_vm/run.py
```

Requires Python 3.10+, `qemu-system-x86_64` on PATH, and a bootable Linux
x86-64 kernel. On Windows, the runner automatically looks for
`C:\Program Files\WSL\tools\kernel` (WSL's kernel); otherwise provide
`--kernel PATH` or set the `QI_LINUX_KERNEL` environment variable.
This option is **not** enabled by default; plain `python test.py` still runs
without QEMU or a Linux kernel. The host-only protocol unit tests always run.

To run your own Qi source:

```powershell
python tests/linux_vm/run.py --program examples/00_hello_world.qi
# Deliberately failing guest, with the expected return code:
python tests/linux_vm/run.py --program path/to/exit_7.qi --expected-exit 7
# On a nonstandard installation:
python tests/linux_vm/run.py --kernel C:\path\to\bzImage --qemu C:\path\to\qemu-system-x86_64.exe
```

## Why a supervisor?

The previous ad-hoc `build/fp_vm.py` launched the test executable as PID 1.
Linux deliberately panics when PID 1 exits, even with status zero. The old
script treated `Kernel panic ... exitcode=0` as a success marker.

This tracked tool compiles [`init.qi`](init.qi) as PID 1. It runs the test as
`/test`, reports the child's real exit code using a per-run random token,
then calls `SYS_reboot(LINUX_REBOOT_CMD_POWER_OFF)`. It never exits by itself.
The host requires **all** of: QEMU exit status 0, exactly one matching
exit-code record, `reboot: Power down`, no `Kernel panic`, and no failed
shutdown report. A child with exit code 7 still causes a normal VM poweroff,
but the test runner correctly reports failure unless `--expected-exit 7` was
explicitly requested. A negative-control test checks this on every full run.

The temporary initramfs uses Python's built-in CPIO/gzip creation and only
contains `/init`, `/test`, and `/dev/console`. No shell, dynamic linker, disk
or root privileges on the host are needed. Each boot has a 60-second timeout
(configurable with `--timeout`). The complete guest serial log is saved under
`build/linux-vm-{features,oracle,roundtrip,nonzero,custom}.log`.

For fast checks of the result protocol without booting a VM:

```powershell
python tests/linux_vm/test_runner.py
```
