#!/usr/bin/env python3
"""Run Qi language regressions against an existing compiler (no bootstrap or metrics)."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
COMPILER = ROOT / "build" / ("qi" if sys.platform.startswith("linux") else "qi.exe")
SELF_HOSTED_SUITES = ("self_contained", "examples", "e2e", "assembler", "m1", "m2", "m3", "m4", "ffi_callback", "m5", "m5_2", "m5_3", "import_fmt", "m6_1", "m6_2", "floats", "stdlib", "bytes", "sha256", "defer", "m8", "http", "mcp_probe", "netpoll", "coophttp", "http_coop", "process", "mcp_shell", "m9", "m9_2", "deps", "bitops", "compound_assign", "generics", "open_error", "contracts", "map_pairs", "m10", "docs", "doc_cli", "extern_dedup", "asm_functions", "asm_dispatch", "sha256_asm", "os_capture", "argv_scope")


def run_step(title: str, command: list[str], env: dict[str, str] | None = None) -> bool:
    print(f"\n=== {title} ===", flush=True)
    result = subprocess.run(command, cwd=ROOT, env=env)
    return result.returncode == 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-stage0", action="store_true",
                        help="Skip Python stage-0 unit/e2e tests")
    parser.add_argument("--linux-vm", action="store_true",
                        help="Also run real QEMU Linux integration tests")
    parser.add_argument("--stress", action="store_true",
                        help="Run extended randomized Base64/JSON differential tests")
    parser.add_argument("--skip-build", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()

    failed: list[str] = []

    if not args.skip_stage0:
        if not run_step("stage0 surface tests", [sys.executable, str(ROOT / "stage0" / "test_surface.py")]):
            failed.append("stage0/test_surface")
        if not run_step("stage0 bundled e2e", [sys.executable, str(ROOT / "tests" / "stage0_run.py")]):
            failed.append("tests/stage0_run")

    if not COMPILER.is_file():
        print(f"\nMissing compiler: {COMPILER}. Run `python build.py` first.")
        return 1

    env = os.environ.copy()
    env["QI_TEST_COMPILER"] = str(COMPILER)

    for suite in SELF_HOSTED_SUITES:
        command = [sys.executable, str(ROOT / "tests" / suite / "run.py")]
        if suite == "stdlib" and args.stress:
            command.append("--stress")
        if not run_step(f"self-hosted: {suite}", command, env=env):
            failed.append(suite)
        if suite == "deps":
            if not run_step("qi fetch: pinned Git integration", [sys.executable, str(ROOT / "tests" / "deps" / "fetch_run.py")], env=env):
                failed.append("deps/fetch")

    if not run_step("Linux VM protocol (host-only)",
                    [sys.executable, str(ROOT / "tests/linux_vm/test_runner.py")]):
        failed.append("linux_vm/protocol")

    if args.linux_vm:
        if not run_step("Linux VM subprocess capture (QEMU)", [sys.executable, str(ROOT / "tests/os_capture/run.py"), "--linux-vm"], env=env):
            failed.append("os_capture/linux_vm")
        if not run_step("Linux VM integration (QEMU, clean poweroff)",
                        [sys.executable, str(ROOT / "tests/linux_vm/run.py"),
                         "--compiler", str(COMPILER)]):
            failed.append("linux_vm/integration")

    if failed:
        print(f"\nFAILED: {', '.join(failed)}")
        return 1

    extra = " + Linux QEMU execution" if args.linux_vm else ""
    stage0_label = "Stage 0 skipped" if args.skip_stage0 else "Stage 0"
    mode = " + extended random tests" if args.stress else ""
    print("\nTESTS PASSED (" + stage0_label + " + language suites + Linux VM protocol" + extra + mode + "; metrics separate; no bootstrap performed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
