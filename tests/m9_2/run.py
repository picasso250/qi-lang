#!/usr/bin/env python3
"""M9.2 native !T, anonymous error sets, typed matches and backwards compatibility."""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
COMPILER = ROOT / 'build' / ('qi.exe' if sys.platform.startswith('win') else 'qi')
HOST = 'windows' if sys.platform.startswith('win') else 'linux'
EXAMPLES = [
    ('native_smoke.qi', 'QI_M9_2_NATIVE_OK'),
    ('native_vars.qi', 'QI_M9_2_VARS_OK'),
    ('cross_pkg.qi', 'QI_M9_2_CROSS_OK'),
    ('native_net.qi', 'QI_M9_2_NET_OK'),
]


def qi(*args: str, success: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run([str(COMPILER), *map(str, args)], cwd=ROOT,
                          capture_output=True, text=True, timeout=35)
    assert (proc.returncode == 0) == success, (args, proc.stdout, proc.stderr)
    return proc


def negative(source: str, codes: tuple[str, ...], work: Path) -> str:
    file = work / 'bad.qi'
    file.write_text(source, encoding='utf8')
    outcome = qi('check', str(file), success=False)
    for code in codes:
        assert f'error[{code}]' in outcome.stdout, (code, outcome.stdout)
    return outcome.stdout


def main() -> None:
    assert COMPILER.is_file(), 'build Qi with python build.py first'
    with tempfile.TemporaryDirectory(dir=ROOT / 'build', prefix='m9_2-',
                                     ignore_cleanup_errors=True) as dir_name:
        work = Path(dir_name)
        for name, expected in EXAMPLES:
            source = HERE / name
            for target in ('windows', 'linux'):
                qi('check', '--target', target, str(source))
                binary = work / f'{Path(name).stem}-{target}'
                if target == 'windows':
                    binary = binary.with_suffix('.exe')
                qi('build', '--target', target, '-o', str(binary), str(source))
                assert binary.read_bytes().startswith(
                    b'MZ' if target == 'windows' else b'\x7fELF')
                if target == HOST:
                    result = subprocess.run([str(binary)], cwd=ROOT,
                                            capture_output=True, text=True, timeout=20)
                    assert result.returncode == 0 and result.stdout.strip() == expected, (
                        name, result.returncode, result.stdout, result.stderr)
        print('PASS M9.2 native !T filesystem, TCP, local/variable errors and cross-package PE/ELF')

        # Existing ordinary result has *unchanged* matching and propagation.
        normal = '''enum E { Broken }
fun old(): result[i64, E] { ret err(E.Broken) }
fun run(): result[i64, E] {
    let x = old()?
    ret ok(x)
}
fun main(): void {
    match run() {
        ok(_) => panic("expected error")
        err(e) => assert(e == E.Broken)
    }
    println("OLD_RESULT_OK")
}
'''
        legacy = work / 'ordinary_result.qi'
        legacy.write_text(normal, 'utf8')
        image = work / ('ordinary_result.exe' if HOST == 'windows' else 'ordinary_result')
        qi('build', '-o', image, legacy)
        proc = subprocess.run([str(image)], cwd=ROOT, capture_output=True,
                              text=True, timeout=15)
        assert proc.returncode == 0 and proc.stdout.strip() == 'OLD_RESULT_OK'
        print('PASS M9.2 ordinary result[T,E] and ? behavior unchanged')
        common = '''enum FirstError { One }
enum SecondError { Two }
fun first(): !i64 { ret fail(FirstError.One) }
fun second(): !i64 { ret fail(SecondError.Two) }
fun both(): !i64 {
    let a = first()?
    let b = second()?
    ret a + b
}
'''
        incomplete = common + '''fun main(): void {
    match both() {
        ok(_) => {}
        err(e: FirstError) => {}
    }
}
'''
        report = negative(incomplete, ('E0401',), work)
        assert 'err(e: SecondError)' in report, report
        print('PASS M9.2 new error requires explicit new handler (precise E0401)')
        # The caller source is unchanged; only the callee gains an additional
        # propagated error. The compiler must invalidate the old typed match.
        before = '''enum Left { A }
enum Right { B }
fun newly_called(): !i64 { ret fail(Right.B) }
fun service(): !i64 { ret fail(Left.A) }
fun main(): void {
    match service() {
        ok(_) => assert(true)
        err(e: Left) => assert(true)
    }
}
'''
        original = work / 'evolution.qi'
        original.write_text(before, 'utf8')
        qi('check', original)
        after = before.replace('fun service(): !i64 { ret fail(Left.A) }',
                               chr(10).join([
                                   'fun service(): !i64 {',
                                   '    let _ignored = newly_called()?',
                                   '    ret fail(Left.A)',
                                   '}',
                               ]))
        original.write_text(after, 'utf8')
        changed = qi('check', original, success=False)
        assert 'E0401' in changed.stdout and 'err(e: Right)' in changed.stdout, changed.stdout
        print('PASS M9.2 real implementation change invalidates unchanged caller')

        # A wildcard is intentionally not a substitute for typed error arms.
        no_handler = common + '''fun main(): void {
    match both() {
        ok(_) => {}
    }
}
'''
        report = negative(no_handler, ('E0401',), work)
        assert 'FirstError' in report and 'SecondError' in report
        wildcard = common + '''fun main(): void {
    match both() {
        ok(_) => {}
        err(_) => {}
    }
}
'''
        negative(wildcard, ('E0401',), work)
        non_typed = common + '''fun main(): void {
    match both() {
        ok(_) => {}
        _ => {}
    }
}
'''
        negative(non_typed, ('E0401',), work)
        print('PASS M9.2 no handler, wildcard and untyped err cannot silence effects')

        duplicate = common + '''fun main(): void {
    match both() {
        ok(_) => {}
        err(e: FirstError) => {}
        err(e: FirstError) => {}
        err(e: SecondError) => {}
    }
}
'''
        negative(duplicate, ('E0402',), work)
        unknown = common + '''fun main(): void {
    match first() {
        ok(_) => {}
        err(e: FirstError) => {}
        err(e: SecondError) => {}
    }
}
'''
        negative(unknown, ('E0401',), work)
        print('PASS M9.2 duplicate and impossible error handlers rejected')

        # !T return and public error visibility are validated by the real Qi
        # semantic checker, not by the old external Python PoC.
        privacy = '''enum Hidden { Bad }
pub fun expose(): !i64 {
    ret fail(Hidden.Bad)
}
'''
        report = negative(privacy, ('E0504',), work)
        assert 'private error type' in report
        invalid_success = '''fun wrong(): !i64 { ret "unexpected" }
'''
        negative(invalid_success, ('E0305',), work)
        invalid_propagate = '''enum E { Bad }
fun child(): !i64 { ret fail(E.Bad) }
fun parent(): result[i64, str] {
    let x = child()?
    ret ok(x)
}
'''
        negative(invalid_propagate, ('E0406',), work)
        print('PASS M9.2 public private-error escape, wrong success, and invalid ? rejected')

        # Empty closed error set is a valid success-only !T, with exactly one
        # required match arm; no fake enum name or synthetic error appears.
        empty_effect = '''fun only_success(): !i64 { ret 9 }
fun main(): void {
    match only_success() {
        ok(n) => assert(n == 9)
    }
    println("EMPTY_EFFECT_OK")
}
'''
        src = work / 'empty.qi'
        src.write_text(empty_effect, encoding='utf8')
        image = work / ('empty.exe' if HOST == 'windows' else 'empty')
        qi('build', '-o', image, src)
        done = subprocess.run([str(image)], cwd=ROOT, capture_output=True,
                              text=True, timeout=15)
        assert done.returncode == 0 and done.stdout.strip() == 'EMPTY_EFFECT_OK'
        print('PASS M9.2 canonical empty structural error set')
    print('PASS M9.2 native compiler feature, not experimental source transpilation')


if __name__ == '__main__':
    main()
