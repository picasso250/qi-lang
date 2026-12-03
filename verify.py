#!/usr/bin/env python3
"""Qi development gate: one command, feedback first, reproducibility always.

  python verify.py             # rebuild + 5 task oracle + open error regression (~seconds)
  python verify.py --full      # all tests, cold bootstrap, real Linux QEMU
  python verify.py --metrics   # quick gate + Go/Rust/Qi token benchmark
  python verify.py --reuse-stage1  # reuse verified frozen bootstrap, still check fixed point
  python verify.py --perf      # quick gate + repeated *real compiler* benchmarks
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
    parser.add_argument('--perf', action='store_true', help='also benchmark native check, code emission and full compilation')
    parser.add_argument('--reuse-stage1', action='store_true', help='reuse hash-checked frozen Stage1 binary; still compile Stage2 twice')
    args = parser.parse_args()
    if args.full and args.reuse_stage1:
        parser.error('--full always performs a cold bootstrap; do not combine with --reuse-stage1')
    if args.full:
        if not run('full suite + Linux QEMU', [sys.executable, 'test.py', '--linux-vm']):
            return 1
    else:
        build_cmd = [sys.executable, 'build.py']
        if args.reuse_stage1:
            build_cmd.append('--reuse-stage1')
        if not run('bootstrap + fixed point', build_cmd):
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
    if args.perf:
        if not run('real native compiler benchmark (no cache)',
                   [sys.executable, 'tests/metrics/build_perf.py']):
            return 1
    print('\nVERIFIED: all requested gates passed', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
