#!/usr/bin/env python3
"""Negative and interface-evolution tests for M9.2 type error matching."""
from __future__ import annotations

from copy import deepcopy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from check import check
from lower import inspect_functions
from typed_match import extract_effect_manifest, format_issues, process_typed_matches

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
PRODUCER = HERE / 'probe.qix'


def fixture(*, imports: str, function: str, arms: str) -> str:
    return ('import "app"' + chr(10) + imports + chr(10) +
            'fun main(): void {' + chr(10) +
            '    let outcome = app.' + function + '("some-path")' + chr(10) +
            '    match outcome {' + chr(10) +
            '        ok(value) => assert(true)' + chr(10) + arms +
            '    }' + chr(10) + '}' + chr(10))


def arm(name: str, expression: str = 'assert(true)') -> str:
    return '        err(e: ' + name + ') => ' + expression + chr(10)


def codes(issues):
    return [issue.code for issue in issues]


def main() -> None:
    producer = PRODUCER.read_text('utf8')
    effects, _ = inspect_functions(producer.splitlines())
    manifest = extract_effect_manifest('app', effects, producer)
    standard = 'import "std/fs"' + chr(10) + 'import "../../lib/net"'

    # An externally published interface is sufficient to diagnose a consumer.
    source = fixture(imports=standard, function='combined',
                     arms=arm('fs.Error') + arm('app.LocalError'))
    _, missing = check(source, manifest)
    assert codes(missing) == ['M9201'], missing
    assert missing[0].missing == ('net.Error',), missing
    assert missing[0].suggested_imports == ('import "<path-to-lib/net>"',)
    parsed = json.loads(format_issues(missing, json_output=True))
    assert parsed[0]['missing_error_types'] == ['net.Error']
    assert parsed[0]['function'] == 'app.combined'
    print('PASS M9.2 exact missing handler diagnostic and structured JSON')

    # A dependency change requires revisiting the caller even when the public
    # !T source-level signature remains the same. The checker sees this from
    # interface metadata; it does not inspect the provider's source file.
    consumer = fixture(imports=standard, function='write_note',
                       arms=arm('fs.Error'))
    _, baseline = check(consumer, manifest)
    assert not baseline, baseline
    updated = deepcopy(manifest)
    updated['functions']['write_note']['error_types'].append('net.Error')
    _, changed = check(consumer, updated)
    assert codes(changed) == ['M9201'] and changed[0].missing == ('net.Error',)
    print('PASS M9.2 changed public effect set forces exhaustive client update')

    # Unknown error types must not be silently removed from the contract.
    unknown = deepcopy(manifest)
    unknown['functions']['write_note']['error_types'].append('app.AuthError')
    _, unsupported = check(consumer, unknown)
    assert codes(unsupported) == ['M9206']
    assert unsupported[0].missing == ('app.AuthError',)

    # Wrong aliases are not allowed to masquerade as declaring packages.
    wrong_import = fixture(imports='import "fake/fs" as fs', function='write_note',
                           arms=arm('fs.Error'))
    _, wrong = check(wrong_import, manifest)
    assert codes(wrong) == ['M9202'] and 'import "std/fs"' in wrong[0].suggested_imports
    _, no_import = check(fixture(imports='', function='write_note',
                                 arms=arm('fs.Error')), manifest)
    assert codes(no_import) == ['M9202']
    print('PASS M9.2 missing/wrong imports are identified without import syntax changes')

    # Spurious and duplicate handlers must not be accepted as proof of coverage.
    extra = fixture(imports=standard, function='write_note',
                    arms=arm('fs.Error') + arm('net.Error'))
    _, spurious = check(extra, manifest)
    assert codes(spurious) == ['M9204']
    duplicate = fixture(imports=standard, function='write_note',
                        arms=arm('fs.Error') + arm('fs.Error'))
    _, duplicates = check(duplicate, manifest)
    assert codes(duplicates) == ['M9204']
    # Unsupported multiline handler produces a regular diagnostic, not a
    # traceback or a silently accepted incomplete match.
    multiline = fixture(imports=standard, function='write_note',
                        arms=arm('fs.Error')).replace(
                            'ok(value) => assert(true)',
                            'ok(value) => {' + chr(10) + '            assert(true)' +
                            chr(10) + '        }')
    _, unsupported_match = check(multiline, manifest)
    assert codes(unsupported_match) == ['M9205'], unsupported_match
    # A known effect result is checked even if the match omits all typed
    # branches, or uses a wildcard err(_) to hide the new failure class.
    only_ok = fixture(imports=standard, function='write_note', arms='')
    _, omitted = check(only_ok, manifest)
    assert codes(omitted) == ['M9201'] and omitted[0].missing == ('fs.Error',)
    wildcard = fixture(imports=standard, function='write_note',
                       arms='        err(_) => assert(true)' + chr(10))
    _, wild = check(wildcard, manifest)
    assert codes(wild) == ['M9205'], wild
    print('PASS M9.2 no-handler and wildcard-only matches cannot evade checking')
    print('PASS M9.2 impossible, repeated, and unsupported typed arms rejected')

    # CLI checks and exports the same machine-readable interface as Python API.
    with tempfile.TemporaryDirectory(prefix='m9-diagnostics-',
                                     ignore_cleanup_errors=True) as td:
        base = Path(td)
        manifest_file = base / 'app.json'
        cli = HERE / 'check.py'
        okay = subprocess.run([sys.executable, str(cli), str(PRODUCER),
                               '--module', 'app', '--emit-interface', str(manifest_file),
                               '--json'], capture_output=True, text=True, timeout=15)
        assert okay.returncode == 0 and json.loads(okay.stdout) == []
        assert json.loads(manifest_file.read_text('utf8')) == manifest
        path = base / 'consumer.qix'
        path.write_text(source, encoding='utf8')
        failing = subprocess.run([sys.executable, str(cli), str(path),
                                  '--import-interface', str(manifest_file), '--json'],
                                 capture_output=True, text=True, timeout=15)
        assert failing.returncode != 0
        diag = json.loads(failing.stdout)
        assert diag[0]['code'] == 'M9201' and diag[0]['missing_error_types'] == ['net.Error']
    print('PASS M9.2 error interface exported and checked via standalone CLI JSON')

    # Positive path: lowering preserves existing import lines verbatim.
    all_arms = arm('fs.Error') + arm('net.Error') + arm('app.LocalError')
    complete = fixture(imports=standard, function='combined', arms=all_arms)
    transformed, issues = process_typed_matches(complete, {}, external=manifest, lower=True)
    assert not issues
    assert 'import "std/fs"' in transformed
    assert 'import "../../lib/net"' in transformed
    assert 'err(e: fs.Error)' not in transformed
    assert 'app.M9EffectError_combined.Fs(e)' in transformed
    print('PASS M9.2 stable type arms elaborate without changing import statements')


if __name__ == '__main__':
    main()
