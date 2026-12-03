#!/usr/bin/env python3
"""Native string interpolation: parse, type-check, exact output, and formatting."""
from __future__ import annotations
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
QI = ROOT / 'build' / ('qi.exe' if sys.platform.startswith('win') else 'qi')
HOST = 'windows' if sys.platform.startswith('win') else 'linux'


def run(*args: object, good: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run([str(QI), *(str(x) for x in args)], cwd=ROOT,
                            capture_output=True, text=True, timeout=30)
    assert (result.returncode == 0) == good, (args, result.returncode, result.stdout, result.stderr)
    return result


def main() -> None:
    source = HERE / 'fstring_smoke.qi'
    original = source.read_text('utf8')
    with tempfile.TemporaryDirectory(dir=ROOT / 'build', prefix='qi-fstr-',
                                     ignore_cleanup_errors=True) as td:
        work = Path(td)
        for target in ('windows', 'linux'):
            run('check', '--target', target, source)
            binary = work / ('string.exe' if target == 'windows' else 'string-elf')
            run('build', '--target', target, '-o', binary, source)
            assert binary.read_bytes().startswith(b'MZ' if target == 'windows' else b'\x7fELF')
            if target == HOST:
                result = subprocess.run([str(binary)], cwd=ROOT, capture_output=True,
                                        text=True, timeout=20)
                assert result.returncode == 0 and result.stdout.strip() == 'FSTR_OK', (result.stdout, result.stderr)
        print('PASS f-strings: native Windows/Linux images, i64/u8/bool/str/f32/f64, nested expressions, once-only evaluation')

        formatted = run('fmt', '--stdout', source).stdout
        assert 'f"{m["red"] ?? 0},{m["blue"] ?? 0}"' in formatted, formatted
        assert 'f"{f"{a}"}"' in formatted, formatted
        normalized = work / 'fmt.qi'
        normalized.write_text(formatted, encoding='utf8')
        assert run('fmt', '--stdout', normalized).stdout == formatted
        run('check', normalized)
        assert (chr(92) + 'n{a}') in formatted and '{a},{b}' in formatted
        print('PASS f-strings: fmt preserves nested quotes and escapes, reaches fixed point and recompiles')

        broken_cases = [
            ('let s = f"{}"', 'E0101'),
            ('let s = f"bad }"', 'E0101'),
            ('let s = f"{1"', 'E0001'),
            ('let s = f"' + chr(92) + 'z"', 'E0002'),
            ('let s = f"{1 2}"', 'E0101'),
            ('let xs = [1]\n    let s = f"{xs}"', 'E0304'),
        ]
        for index, (body, expected) in enumerate(broken_cases):
            file = work / f'bad-{index}.qi'
            file.write_text('fun main(): void {\n    ' + body + '\n}\n', encoding='utf8')
            result = run('check', '--error-format=json', file, good=False)
            codes = [d['code'] for d in json.loads(result.stdout)]
            assert expected in codes, (body, expected, codes)
        print('PASS f-strings: rejects empty/unterminated/bad-escape/trailing-token/unsupported-value holes')


if __name__ == '__main__':
    main()
