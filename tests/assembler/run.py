#!/usr/bin/env python3
"""Check assembler relocations and compact immediate encodings."""

import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
COMPILER = Path(os.environ["QI_TEST_COMPILER"])
SOURCE = ROOT / "tests" / "assembler" / "reloc.qi"


def main() -> int:
    suffix = "" if sys.platform.startswith("linux") else ".exe"
    executable = ROOT / "build" / "tests" / "bin" / f"tests_assembler_reloc.qi{suffix}"
    executable.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            str(COMPILER),
            "-o",
            str(executable),
            str(SOURCE.relative_to(ROOT)),
            "src/asm.qi",
            "src/common.qi",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode != 0:
        print(f"  FAIL  compile:\n{(result.stdout + result.stderr)[-1000:]}")
        return 1
    run = subprocess.run([str(executable)], cwd=ROOT, timeout=5)
    if run.returncode != 0:
        print(f"  FAIL  relocation addends, exit {run.returncode}")
        return 1
    print("  PASS  RIP-relative memory-immediate addends and compact MOV encodings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
