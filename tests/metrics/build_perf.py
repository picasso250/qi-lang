#!/usr/bin/env python3
"""Benchmark real Qi compiler phases; does not count cache hits as speedups.

All measurements use the same Stage2 compiler, sources and machine. Each
command starts a fresh process. Check and --asm-only are lower-cost subsets,
not precise stage timers; differences include output I/O and process startup.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
COMPILER = ROOT / 'build' / ('qi.exe' if sys.platform == 'win32' else 'qi')
OUTPUT = ROOT / 'build/metrics/compile-perf.json'
FILES = ('qi.qi', 'diag.qi', 'fmt.qi', 'lexer.qi', 'decimal.qi',
         'parser.qi', 'sema.qi', 'codegen.qi', 'asm.qi', 'pe.qi', 'elf.qi')


def measure(command: list[str]) -> float:
    start = time.perf_counter()
    result = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=45)
    elapsed = time.perf_counter() - start
    if result.returncode:
        raise RuntimeError(f'compiler failed ({result.returncode}): {result.stderr.decode("utf8", errors="replace")[:1000]}')
    return elapsed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs', type=int, default=5)
    args = parser.parse_args()
    if not (2 <= args.runs <= 30):
        parser.error('--runs must be 2..30')
    source = ['src/' + name for name in FILES]
    folder = ROOT / 'build/perf'
    folder.mkdir(parents=True, exist_ok=True)
    asm_only = folder / 'only.asm'
    asm_full = folder / 'full.asm'
    exe = folder / ('compiler.exe' if sys.platform == 'win32' else 'compiler')
    steps = {
        'check': [str(COMPILER), 'check', *source],
        'emit_asm_only': [str(COMPILER), 'build', '--asm-only', '--asm', str(asm_only), *source],
        'full_native': [str(COMPILER), 'build', '--asm', str(asm_full), '-o', str(exe), *source],
    }
    # One warm-up before timing; reverse order on alternating rounds.
    for cmd in steps.values():
        measure(cmd)
    samples: dict[str, list[float]] = {name: [] for name in steps}
    for i in range(args.runs):
        names = list(steps)
        if i % 2 == 1:
            names.reverse()
        for name in names:
            samples[name].append(round(measure(steps[name]), 6))
    if asm_only.read_bytes() != asm_full.read_bytes():
        raise RuntimeError('--asm-only and normal build generated different assembly')
    expected = hashlib.sha256(COMPILER.read_bytes()).hexdigest()
    actual = hashlib.sha256(exe.read_bytes()).hexdigest()
    if expected != actual:
        raise RuntimeError('self-hosted compiler output differs from active compiler (fixed-point failure)')
    result = subprocess.run([str(exe), 'check', 'tests/metrics/cases/even_sum/qi.qi'],
                            cwd=ROOT, capture_output=True, timeout=15)
    if result.returncode or result.stdout.strip() != b'OK':
        raise RuntimeError('benchmarked compiler binary fails ordinary source check')
    medians = {name: round(statistics.median(times), 6) for name, times in samples.items()}
    record = {
        'schema': 1, 'platform': sys.platform,
        'measured_at_utc': datetime.now(timezone.utc).isoformat(),
        'runs': args.runs, 'source_files': list(source), 'compiler_sha256': expected,
        'source_sha256': hashlib.sha256(b''.join((ROOT / p).read_bytes() for p in source)).hexdigest(),
        'samples_seconds': samples, 'median_seconds': medians,
        'binary_bytes': exe.stat().st_size, 'asm_bytes': asm_only.stat().st_size,
        'fixed_point': True, 'asm_equivalence': True,
        'measurement_note': 'Real compilation, no caches. Phase differences are approximate; --asm-only writes assembly to disk.',
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(record, indent=2) + '\n', 'utf8')
    for name, value in medians.items():
        print(f'{name:<16} median {value:.3f}s ({args.runs} runs)')
    print(f"Fixed-point: yes; assembly equal: yes; binary {record['binary_bytes']:,} bytes")
    print(f'Report: {OUTPUT.relative_to(ROOT)}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f'PERF FAIL: {exc}', file=sys.stderr)
        sys.exit(1)
