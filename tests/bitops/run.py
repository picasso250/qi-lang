#!/usr/bin/env python3
"""Bitwise xor `^` and complement `~`: semantics, precedence, formatting and diagnostics."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
COMPILER = Path(os.environ.get('QI_TEST_COMPILER', ROOT / 'build' / 'qi.exe')).resolve()
HOST = 'linux' if sys.platform.startswith('linux') else 'windows'

EXPECTED = """4
0
-1
-1
0
-1
7
-1
0
-9223372036854775808
9223372036854775807
5
239
-1
-256
6
1
2
4
5
-1
-4
"""


def qi(*args: str, ok: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run([str(COMPILER), *[str(x) for x in args]], cwd=ROOT,
                       capture_output=True, text=True, timeout=60)
    assert (p.returncode == 0) == ok, (args, p.returncode, p.stdout[:400], p.stderr[:400])
    return p


def error_case(work: Path, name: str, body: str, message: str) -> None:
    source = work / (name + '.qi')
    source.write_text(body, encoding='utf8')
    out = qi('check', '--error-format=json', source, ok=False)
    diags = json.loads(out.stdout)
    assert diags and diags[0]['code'] == 'E0313', (name, diags[:3])
    assert message in diags[0]['message'], (name, diags[:3])


def main() -> None:
    source = HERE / 'bitops.qi'
    for target in ('windows', 'linux'):
        qi('check', '--target', target, source)
    with tempfile.TemporaryDirectory(dir=ROOT / 'build', prefix='bitops-') as folder:
        work = Path(folder)
        target = work / ('bitops' + ('.exe' if HOST == 'windows' else ''))
        qi('build', '-o', target, source)
        p = subprocess.run([str(target)], cwd=work, capture_output=True, text=True, timeout=10)
        assert p.returncode == 0 and p.stderr == '', (p.returncode, p.stdout, p.stderr)
        assert p.stdout == EXPECTED, (p.stdout, EXPECTED)

        for name, body, message in (
            ('not_bool', 'fun main(): void {\n    let x = ~true\n}\n', "unary '~' requires integer operand"),
            ('xor_str', 'fun main(): void {\n    let x = "a" ^ "b"\n}\n', "operator '^' requires integer operand"),
            ('xor_bool', 'fun main(): void {\n    let x = true ^ false\n}\n', "operator '^' requires integer operand"),
        ):
            error_case(work, name, body, message)

        messy = work / 'messy.qi'
        messy.write_text('fun main():void{\nlet a=1^2\nlet b=~ a\nlet c=a^ ~b\nprintln(itoa(c))\n}\n',
                         encoding='utf8')
        normalized = qi('fmt', '--stdout', str(messy)).stdout
        assert '    let a = 1 ^ 2\n    let b = ~a\n    let c = a ^ ~b\n' in normalized, normalized
        messy.write_text(normalized, encoding='utf8')
        assert qi('fmt', '--stdout', str(messy)).stdout == normalized
        qi('check', str(messy))
    print('PASS bitops: ^ and ~ semantics, precedence, u8 widening, formatting and diagnostics')


if __name__ == '__main__':
    main()
