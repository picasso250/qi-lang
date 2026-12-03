#!/usr/bin/env python3
"""Real producer-source evolution must invalidate a stale exhaustive caller."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from check import check
from lower import inspect_functions, lower
from typed_match import extract_effect_manifest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
COMPILER = ROOT / 'build' / ('qi.exe' if sys.platform.startswith('win') else 'qi')


def effects_from(source: str) -> dict:
    effects, _ = inspect_functions(source.splitlines())
    return extract_effect_manifest('app', effects, source)


def invoke(*args: str, expected_code: int = 0) -> subprocess.CompletedProcess[str]:
    result = subprocess.run([str(arg) for arg in args], cwd=ROOT,
                            capture_output=True, text=True, timeout=30)
    assert (result.returncode == 0) == (expected_code == 0), (
        args, result.returncode, result.stdout, result.stderr)
    return result


def main() -> None:
    before_source = (HERE / 'probe.qix').read_text('utf8')
    needle = '    let n = fs.write(path, bytes("Qi M9 effect probe"))?\n    ret n'
    assert before_source.count(needle) == 1
    after_source = before_source.replace(
        needle,
        '    let n = fs.write(path, bytes("Qi M9 effect probe"))?\n'
        '    let _report = net.connect("not-ip", 80)?\n'
        '    ret n', 1)
    assert 'fun write_note(path: str): !i64' in before_source
    assert before_source.count('fun write_note(path: str): !i64') == 1
    assert after_source.count('fun write_note(path: str): !i64') == 1

    old_interface = effects_from(before_source)
    new_interface = effects_from(after_source)
    old = old_interface['functions']['write_note']['error_types']
    new = new_interface['functions']['write_note']['error_types']
    assert old == ['fs.Error'], old
    assert new == ['fs.Error', 'net.Error'], new
    assert new_interface['functions']['combined']['error_types'] == [
        'fs.Error', 'net.Error', 'app.LocalError']

    caller = '''import "app"
import "std/fs"
fun main(): void {
    let value = app.write_note("notes.txt")
    match value {
        ok(n) => println(itoa(n))
        err(e: fs.Error) => println("file write failed")
    }
}
'''
    _, old_errors = check(caller, old_interface)
    assert not old_errors, old_errors
    _, new_errors = check(caller, new_interface)
    assert len(new_errors) == 1, new_errors
    failure = new_errors[0]
    assert failure.code == 'M9201' and failure.function == 'app.write_note'
    assert failure.missing == ('net.Error',), failure
    assert failure.suggested_imports == ('import "<path-to-lib/net>"',)
    print('PASS M9.2 real producer addition changes inferred effect interface without signature edit')

    # No reading source needed to diagnose the consumer: imported interface
    # alone suffices, and reports the precise missing type + suggested import.
    with tempfile.TemporaryDirectory(prefix='qi-m9-evolution-',
                                     ignore_cleanup_errors=True) as dirname:
        dest = Path(dirname)
        original_manifest = dest / 'before.json'
        updated_manifest = dest / 'after.json'
        client = dest / 'client.qix'
        original_manifest.write_text(json.dumps(old_interface), 'utf8')
        updated_manifest.write_text(json.dumps(new_interface), 'utf8')
        client.write_text(caller, 'utf8')
        cli = HERE / 'check.py'
        assert invoke(sys.executable, cli, client, '--import-interface',
                      original_manifest, '--json').stdout.strip() == '[]'
        after_check = invoke(sys.executable, cli, client, '--import-interface',
                             updated_manifest, '--json', expected_code=1)
        actual = json.loads(after_check.stdout)
        assert actual[0]['missing_error_types'] == ['net.Error'], actual
        assert actual[0]['function'] == 'app.write_note', actual
        print('PASS M9.2 unchanged caller fails from interface-only JSON check')

        # Correct source-level handling uses only named error types and
        # existing import statements; nothing must name the generated enum.
        repaired = caller.replace('import "std/fs"\n',
                                  'import "std/fs"\nimport "../../lib/net"\n')
        repaired = repaired.replace(
            '        err(e: fs.Error) => println("file write failed")\n',
            '        err(e: fs.Error) => println("file write failed")\n'
            '        err(e: net.Error) => println("report failed")\n')
        client.write_text(repaired, 'utf8')
        assert invoke(sys.executable, cli, client, '--import-interface',
                      updated_manifest, '--json').stdout.strip() == '[]'
        print('PASS M9.2 adding exact handler and existing import repairs caller')

        # Inference also remains compileable by the unchanged Qi compiler
        # under BOTH targets, rather than only passing the Python checker.
        lowered = dest / 'generated.qi'
        lowered.write_text(lower(after_source), 'utf8')
        # Relative net import in the conceptual fixture targets the build/
        # directory, where this file normally lives. Use build/ for compile.
        output = ROOT / 'build/m9_effects_evolved_generated.qi'
        output.write_text(lower(after_source), 'utf8')
        for platform in ('windows', 'linux'):
            invoke(COMPILER, 'check', '--target', platform, output)
        print('PASS M9.2 evolved producer compiles for Windows and Linux targets')

    # No typed handlers should still be diagnosed for a known function.
    empty = caller.replace('        err(e: fs.Error) => println("file write failed")\n', '')
    _, empty_issues = check(empty, old_interface)
    assert [error.code for error in empty_issues] == ['M9201'], empty_issues
    assert empty_issues[0].missing == ('fs.Error',)
    print('PASS M9.2 missing *all* error arms cannot escape checking')


if __name__ == '__main__':
    main()
