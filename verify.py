#!/usr/bin/env python3
"""Qi development gate: one command, feedback first, reproducibility always.

  python verify.py             # rebuild + 5 task oracle + open error regression (~seconds)
  python verify.py --full      # all tests, cold bootstrap, real Linux QEMU
  python verify.py --metrics   # quick gate + Go/Rust/Qi token benchmark
"""
from __future__ import annotations
import argparse
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def run(name: str, command: list[str]) -> bool:
    print(f'\n=== VERIFY: {name} ===', flush=True)
    start = time.perf_counter()
    result = subprocess.run(command, cwd=ROOT)
    print(f'{"PASS" if result.returncode == 0 else "FAIL"} {name}: {time.perf_counter()-start:.2f}s', flush=True)
    return result.returncode == 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true', help='run full self-hosting suite and real Linux QEMU')
    parser.add_argument('--metrics', action='store_true', help='also verify Go/Rust benchmarks and report token ratios')
    args = parser.parse_args()
    if args.full:
        if not run('full suite + Linux QEMU', [sys.executable, 'test.py', '--linux-vm']):
            return 1
    else:
        if not run('bootstrap + fixed point', [sys.executable, 'build.py']):
            return 1
        if not run('first-class errors', [sys.executable, 'tests/open_error/run.py']):
            return 1
        if not run('language-design behavioral oracle', [sys.executable, 'tests/metrics/run.py']):
            return 1
        if not run('cross-package error compatibility', [sys.executable, 'tests/m9_2/run.py']):
            return 1
    if args.metrics:
        if not run('cross-language token density', [sys.executable, 'tests/metrics/measure.py']):
            return 1
        if not run('Stage 2 compiler source + AI_SPEC Git token history',
                   [sys.executable, 'tests/metrics/stage2.py', '--history', '10', '--working-tree']):
            return 1
    print('\nVERIFIED: all requested gates passed', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
