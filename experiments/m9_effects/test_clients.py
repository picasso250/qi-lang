#!/usr/bin/env python3
"""Cross-package !T interface and typed error match, through normal Qi imports."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from check import check
from lower import inspect_functions, lower
from typed_match import extract_effect_manifest, process_typed_matches

ROOT = Path(__file__).resolve().parents[2]
COMPILER = ROOT / 'build' / ('qi.exe' if sys.platform.startswith('win') else 'qi')
PRODUCER = Path(__file__).with_name('probe.qix')


def qi(*args: str, cwd: Path = ROOT, timeout: int = 40) -> str:
    result = subprocess.run([str(x) for x in args], cwd=cwd,
                            text=True, capture_output=True, timeout=timeout)
    assert result.returncode == 0, (args, result.stdout, result.stderr)
    return result.stdout


def consumer_source(with_imports: bool = True) -> str:
    imports = 'import "std/fs"\nimport "../../lib/net"\n' if with_imports else ''
    return ('import "app"\n' + imports + '''
fun main(): void {
    let path = "build/m9-cross-client.tmp"
    if host_os() == "linux" {
        path = "/m9-cross-client.tmp"
    }
    let success = app.combined(path, false)
    match success {
        ok(n) => assert(n == 18)
        err(e: fs.Error) => panic("unexpected file error")
        err(e: net.Error) => panic("unexpected network error")
        err(e: app.LocalError) => panic("unexpected local error")
    }
    let failed = app.combined(path, true)
    match failed {
        ok(_) => panic("missing expected network error")
        err(e: fs.Error) => panic("expected network error, not file error")
        err(e: net.Error) => assert(e == net.Error.InvalidAddr)
        err(e: app.LocalError) => panic("expected network error, not local error")
    }
    assert(os_remove(path) == 0, "cleanup")
    println("QI_M9_CROSS_MATCH_OK")
}
''')


def make_producer(source: str) -> str:
    # Repackage the experimental translated output as a regular Qi package.
    # The public union remains an internal generated detail of the lowered
    # output, while the conceptual client mentions only the stable type names.
    result = lower(source)
    result = result.split('fun main(): void {', 1)[0]
    result = result.replace('import "../lib/net"', 'import "../../../lib/net"')
    result = result.replace('enum LocalError {', 'pub enum LocalError {')
    result = result.replace('enum M9EffectError_', 'pub enum M9EffectError_')
    result = result.replace('fun combined(', 'pub fun combined(')
    return result


def main() -> None:
    raw = PRODUCER.read_text(encoding='utf8')
    errors, _ = inspect_functions(raw.splitlines())
    interface = extract_effect_manifest('app', errors, raw)
    assert interface['functions']['combined']['error_types'] == [
        'fs.Error', 'net.Error', 'app.LocalError']
    assert interface['functions']['write_note']['error_types'] == ['fs.Error']

    source = consumer_source(with_imports=False)
    _, issues = check(source, interface)
    assert len(issues) == 4 and all(d.code == 'M9202' for d in issues), issues
    suggestions = sorted({s for issue in issues for s in issue.suggested_imports})
    assert 'import "std/fs"' in suggestions
    assert 'import "<path-to-lib/net>"' in suggestions
    print('PASS M9.2 cross-package interface reports missing type imports')

    valid = consumer_source(with_imports=True)
    _, issues = check(valid, interface)
    assert not issues, issues
    lowered, issues = process_typed_matches(valid, {}, external=interface, lower=True)
    assert not issues, issues
    assert 'app.M9EffectError_combined.Fs(e)' in lowered
    assert 'app.M9EffectError_combined.Net(e)' in lowered
    assert 'app.M9EffectError_combined.Local(e)' in lowered
    assert 'err(e: fs.Error)' not in lowered
    print('PASS M9.2 typed error patterns hide generated union names')

    with tempfile.TemporaryDirectory(dir=ROOT / 'build', prefix='m9cross-',
                                     ignore_cleanup_errors=True) as work_name:
        work = Path(work_name)
        app = work / 'app'
        app.mkdir()
        (app / 'api.qi').write_text(make_producer(raw), encoding='utf8')
        source_file = work / 'client.qi'
        source_file.write_text(lowered, encoding='utf8')
        (work / 'app.effect.json').write_text(json.dumps(interface, indent=2), encoding='utf8')
        for target in ('windows', 'linux'):
            qi(COMPILER, 'check', '--target', target, source_file)
            executable = work / ('client.exe' if target == 'windows' else 'client')
            qi(COMPILER, 'build', '--target', target, '-o', executable, source_file)
            assert executable.read_bytes().startswith(b'MZ' if target == 'windows' else b'\x7fELF')
            if target == 'windows' and sys.platform.startswith('win'):
                assert qi(executable).strip() == 'QI_M9_CROSS_MATCH_OK'
            if target == 'linux':
                result = qi(sys.executable, ROOT / 'tests/linux_vm/run.py',
                            '--program', source_file, timeout=70)
                assert 'PASS Linux VM custom' in result
                serial = (ROOT / 'build/linux-vm-custom.log').read_text('utf8', errors='replace')
                assert 'QI_M9_CROSS_MATCH_OK' in serial, serial
        print('PASS M9.2 cross-package real Windows PE and Linux QEMU execution')


if __name__ == '__main__':
    main()
