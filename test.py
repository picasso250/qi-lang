#!/usr/bin/env python3
"""Run all stage-0 tests, bootstrap fixed-point verification, and self-hosted suites."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
COMPILER = ROOT / "build" / ("qi" if sys.platform.startswith("linux") else "qi.exe")
SELF_HOSTED_SUITES = ("self_contained", "examples", "e2e", "assembler", "m1", "m2", "m3", "m4", "ffi_callback", "m5", "m5_2", "m5_3", "m6_1", "m6_2", "floats", "stdlib", "m8", "m9", "m9_2", "bitops", "compound_assign", "generics", "open_error", "metrics", "contracts", "map_pairs", "m10", "docs")


def run_step(title: str, command: list[str], env: dict[str, str] | None = None) -> bool:
    print(f"\n=== {title} ===", flush=True)
    result = subprocess.run(command, cwd=ROOT, env=env)
    return result.returncode == 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-build", action="store_true",
                        help="Skip bootstrap build and reuse existing build/qi.exe")
    parser.add_argument("--skip-stage0", action="store_true",
                        help="Skip Python stage-0 unit/e2e tests")
    parser.add_argument("--linux-vm", action="store_true",
                        help="Also boot Qi floating-point and TCP-loopback tests in QEMU (optional)")
    parser.add_argument("--no-reuse-stage1", "--cold", action="store_true",
                        help="Force a cold four-stage bootstrap instead of the default verified Stage 1 reuse")
    args = parser.parse_args()

    failed: list[str] = []

    if not args.skip_stage0:
        if not run_step("stage0 surface tests", [sys.executable, str(ROOT / "stage0" / "test_surface.py")]):
            failed.append("stage0/test_surface")
        if not run_step("stage0 bundled e2e", [sys.executable, str(ROOT / "tests" / "stage0_run.py")]):
            failed.append("tests/stage0_run")

    if not args.skip_build:
        build_command = [sys.executable, str(ROOT / "build.py"), "--verify-fixed-point"]
        if args.no_reuse_stage1:
            build_command.append("--no-reuse-stage1")
        if not run_step("bootstrap + fixed point", build_command):
            print("\nBootstrap failed; aborting self-hosted test suites.")
            return 1

    if not COMPILER.is_file():
        print(f"\nMissing compiler: {COMPILER}. Run `python build.py` first.")
        return 1

    env = os.environ.copy()
    env["QI_TEST_COMPILER"] = str(COMPILER)

    for suite in SELF_HOSTED_SUITES:
        if not run_step(f"self-hosted: {suite}", [sys.executable, str(ROOT / "tests" / suite / "run.py")], env=env):
            failed.append(suite)

    if not run_step("Linux VM protocol (host-only)",
                    [sys.executable, str(ROOT / "tests/linux_vm/test_runner.py")]):
        failed.append("linux_vm/protocol")

    if args.linux_vm:
        if not run_step("Linux VM integration (QEMU, clean poweroff)",
                        [sys.executable, str(ROOT / "tests/linux_vm/run.py"),
                         "--compiler", str(COMPILER)]):
            failed.append("linux_vm/integration")

    if failed:
        print(f"\nFAILED: {', '.join(failed)}")
        return 1

    extra = " + Linux QEMU execution" if args.linux_vm else ""
    bootstrap_state = "fixed point not rebuilt (--skip-build)" if args.skip_build else "byte-identical fixed point"
    print("\nALL TESTS PASSED (stage0 + " + bootstrap_state + " + self-hosted suites + Linux VM protocol" + extra + ")")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
