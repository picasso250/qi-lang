#!/usr/bin/env python3
"""Verify Qi self-hosting: rebuild Gen 1 and prove Gen 1 == Gen 2.

Run test.py separately for behavioral tests. --cold rebuilds Stage 0/1.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import subprocess
import sys
import time

from build import BUILD, ROOT, STAGE2_SOURCES, EXE_EXT, compile_self, sha256_file


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cold', action='store_true', help='rebuild the frozen seed and Stage 1 before verifying')
    args = parser.parse_args()
    start = time.perf_counter()
    command = [sys.executable, str(ROOT / 'build.py')]
    if args.cold:
        command.append('--cold')
    print('=== VERIFY: build current Gen 1 ===', flush=True)
    subprocess.run(command, cwd=ROOT, check=True)

    gen1 = BUILD / 'gen1' / f'qi{EXE_EXT}'
    gen2 = BUILD / 'gen2' / f'qi{EXE_EXT}'
    final = BUILD / f'qi{EXE_EXT}'
    print('=== VERIFY: Gen 1 compiles the same Stage 2 sources ===', flush=True)
    seconds = compile_self(gen1, gen2, STAGE2_SOURCES)
    if gen1.read_bytes() != gen2.read_bytes():
        raise RuntimeError(f'Fixed-point mismatch: gen1={sha256_file(gen1)}, gen2={sha256_file(gen2)}')

    # Publish a verification record only *after* byte comparison succeeds.
    # Ordinary build.py always records fixed_point: null.
    report_path = BUILD / 'metrics' / 'bootstrap.json'
    report = json.loads(report_path.read_text('utf8'))
    if report.get('schema') != 2 or report.get('fixed_point') is not None:
        raise RuntimeError('Unexpected build report: expected an unverified schema-2 build')
    report['fixed_point'] = True
    report['phase_count'] = 4
    report['total_seconds'] = round(time.perf_counter() - start, 6)
    report['measured_at_utc'] = datetime.now(timezone.utc).isoformat()
    report['stages']['stage2_gen2'] = {
        'binary': gen2.relative_to(ROOT).as_posix(),
        'seconds': round(seconds, 6),
        'cached': False,
        'bytes': gen2.stat().st_size,
        'sha256': sha256_file(gen2),
    }
    # Gen 2 is byte-identical to the already published Gen 1; no need to
    # replace the compiler used by subsequent tests.
    if sha256_file(final) != sha256_file(gen2):
        raise RuntimeError('Published compiler does not match verified Gen 2')
    temp = report_path.with_suffix('.tmp')
    temp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    temp.replace(report_path)
    print(f'VERIFIED: byte-identical fixed point; {gen2.stat().st_size:,} bytes; {report["total_seconds"]:.3f}s', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
