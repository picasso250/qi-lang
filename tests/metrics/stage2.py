#!/usr/bin/env python3
"""Track evolving Stage 2 source + AI spec token counts across Git commits.

Unlike the toy examples in measure.py, these numbers count the *real compiler*.
Git object contents are measured at each exact revision, never reconstructed
from working tree. Stage 1 is tracked separately and not counted as Stage 2.

Examples:
  python tests/metrics/stage2.py                   # HEAD + previous 9 commits
  python tests/metrics/stage2.py --history 25     # 25 historical points
  python tests/metrics/stage2.py --working-tree    # additionally report uncommitted changes
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'build' / 'metrics' / 'stage2-history.json'
ENCODING = 'cl100k_base'


def git(*args: str) -> bytes:
    result = subprocess.run(['git', *args], cwd=ROOT, capture_output=True)
    if result.returncode:
        raise RuntimeError(f'git {" ".join(args)}: {result.stderr.decode("utf8", errors="replace")}')
    return result.stdout


def classify(path: str) -> str | None:
    if path.startswith('src/') and path.endswith('.qi'):
        return 'stage2_qi'
    if path.startswith('runtime/') and (path.endswith('.asm') or path.endswith('.qi')):
        return 'stage2_runtime'
    if path == 'docs/AI_SPEC.md':
        return 'ai_spec'
    if path.startswith('stage1/') and (path.endswith('.qi') or path.endswith('.asm')):
        return 'frozen_stage1'
    return None


def count_tree(files: dict[str, bytes], encoder) -> dict:
    totals = {'stage2_qi': 0, 'stage2_runtime': 0, 'ai_spec': 0, 'frozen_stage1': 0}
    sizes = {key: 0 for key in totals}
    per_file: dict[str, int] = {}
    for path, raw in sorted(files.items()):
        group = classify(path)
        if group is None:
            continue
        tokens = len(encoder.encode(raw.decode('utf8')))
        totals[group] += tokens
        sizes[group] += len(raw)
        per_file[path] = tokens
    if totals['stage2_qi'] == 0:
        raise RuntimeError('no Stage 2 .qi source in this revision')
    if totals['ai_spec'] == 0:
        raise RuntimeError('no AI_SPEC.md in this revision')
    return {'tokens': totals, 'bytes': sizes, 'file_tokens': per_file,
            'stage2_total_tokens': totals['stage2_qi'] + totals['stage2_runtime']}


def snapshot(commit: str, encoder) -> dict:
    names = git('ls-tree', '-r', '--name-only', commit).decode('utf8').splitlines()
    files = {name: git('show', f'{commit}:{name}') for name in names if classify(name)}
    data = count_tree(files, encoder)
    data['sha'] = commit
    data['subject'] = git('show', '-s', '--format=%s', commit).decode('utf8').strip()
    data['date'] = git('show', '-s', '--format=%as', commit).decode('utf8').strip()
    return data


def working(encoder) -> dict:
    files: dict[str, bytes] = {}
    for group in ('src', 'runtime', 'docs', 'stage1'):
        folder = ROOT / group
        if not folder.is_dir():
            continue
        for file in folder.rglob('*'):
            if file.is_file():
                name = file.relative_to(ROOT).as_posix()
                if classify(name):
                    files[name] = file.read_bytes()
    data = count_tree(files, encoder)
    data['sha'] = 'WORKTREE'
    data['date'] = ''
    data['subject'] = 'uncommitted working tree (not a validated commit)'
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--history', type=int, default=10, help='number of first-parent Git commits to measure (default 10)')
    ap.add_argument('--working-tree', action='store_true', help='also count uncommitted tracked and untracked compiler source')
    args = ap.parse_args()
    if args.history < 1 or args.history > 500:
        ap.error('history must be from 1 to 500')
    try:
        import tiktoken
    except ImportError as e:
        raise RuntimeError('optional token measurement dependency missing: pip install tiktoken==0.12.0') from e
    encoder = tiktoken.get_encoding(ENCODING)
    sha_list = git('rev-list', '--first-parent', '--max-count=' + str(args.history), 'HEAD').decode('ascii').splitlines()
    points = [snapshot(sha, encoder) for sha in reversed(sha_list)]
    if args.working_tree:
        points.append(working(encoder))
    report = {'schema': 1, 'tokenizer': ENCODING, 'tiktoken_version': tiktoken.__version__,
              'scope': 'all stage2 compiler src/*.qi, runtime/* text, docs/AI_SPEC.md; stage1/ separately',
              'commits': points}
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', 'utf8')
    print('Commit    Stage2 Qi    ΔQi     Runtime    AI_SPEC   ΔSpec    Subject')
    previous = None
    for point in points:
        totals = point['tokens']
        qi = totals['stage2_qi']
        spec = totals['ai_spec']
        dq = qi - previous['tokens']['stage2_qi'] if previous else None
        ds = spec - previous['tokens']['ai_spec'] if previous else None
        label = point['sha'][:8]
        print(f'{label:<9} {qi:>9} {dq if dq is not None else "—":>7} {totals["stage2_runtime"]:>11} {spec:>10} {ds if ds is not None else "—":>7}    {point["subject"][:62]}')
        previous = point
    print(f'\nFrozen Stage1 (source + runtime, excluded from Stage2): {points[-1]["tokens"]["frozen_stage1"]:,} tokens')
    compiled = ROOT / 'build' / 'metrics' / 'bootstrap.json'
    if compiled.is_file():
        try:
            b = json.loads(compiled.read_text('utf8'))
            if b.get('schema') == 1 and b.get('fixed_point') is True:
                report['latest_local_bootstrap'] = b
                OUTPUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + chr(10), 'utf8')
                print(f"Latest measured bootstrap (platform={b['platform']}, not historical): {b['total_seconds']:.3f}s")
                for key in ('seed', 'stage1', 'stage2_gen1', 'stage2_gen2'):
                    rec = b['stages'][key]
                    print(f"  {key:<13} {rec['seconds']:.3f}s, {rec['bytes']:,} bytes")
        except (OSError, ValueError, KeyError):
            print('Warning: cannot read latest bootstrap measurements; Git history is still valid')
    print(f'Output: {OUTPUT.relative_to(ROOT)}')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RuntimeError, UnicodeError, OSError) as exc:
        print(f'STAGE2 METRIC FAIL: {exc}', file=sys.stderr)
        sys.exit(1)
