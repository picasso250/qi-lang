#!/usr/bin/env python3
"""Import aliases keep the user's existing `import .. as ..` syntax."""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from check import check
from lower import inspect_functions
from test_clients import ROOT, COMPILER, PRODUCER, make_producer
from typed_match import extract_effect_manifest, process_typed_matches


def run(*cmd: str) -> str:
    result = subprocess.run([str(arg) for arg in cmd], cwd=ROOT,
                            text=True, capture_output=True, timeout=35)
    assert result.returncode == 0, (cmd, result.stdout, result.stderr)
    return result.stdout


def main() -> None:
    raw = PRODUCER.read_text('utf8')
    effects, _ = inspect_functions(raw.splitlines())
    manifest = extract_effect_manifest('app', effects, raw)
    text = '''import "app" as core
import "std/fs" as filesystem
import "../../lib/net" as sockets
fun main(): void {
    let result = core.combined("bad-dir/something", true)
    match result {
        ok(_) => panic("must fail")
        err(e: filesystem.Error) => assert(e == filesystem.Error.Io)
        err(e: sockets.Error) => panic("unexpected network error")
        err(e: core.LocalError) => panic("unexpected local error")
    }
    println("QI_M9_ALIASES_OK")
}
'''
    _, issues = check(text, manifest)
    assert not issues, issues
    lowered, issues = process_typed_matches(text, {}, external=manifest, lower=True)
    assert not issues, issues
    assert 'core.M9EffectError_combined.Fs(e)' in lowered
    assert 'core.M9EffectError_combined.Net(e)' in lowered
    assert 'core.M9EffectError_combined.Local(e)' in lowered
    assert 'err(e: filesystem.Error)' not in lowered
    print('PASS M9.2 existing import-as syntax resolves typed error arms')

    # Missing ALL handlers must be diagnosed even when the imported producer
    # has a locally chosen alias rather than the original module name.
    empty = text.replace('        err(e: filesystem.Error) => assert(e == filesystem.Error.Io)\n', '')
    empty = empty.replace('        err(e: sockets.Error) => panic("unexpected network error")\n', '')
    empty = empty.replace('        err(e: core.LocalError) => panic("unexpected local error")\n', '')
    _, missing = check(empty, manifest)
    assert len(missing) == 1 and missing[0].code == 'M9201', missing
    assert missing[0].missing == (
        'core.LocalError', 'filesystem.Error', 'sockets.Error'), missing
    print('PASS M9.2 alias-based imported interface checks even zero typed arms')

    # Validate with actual Qi compiler (not just Python-only diagnostics).
    with tempfile.TemporaryDirectory(dir=ROOT / 'build', prefix='m9alias-',
                                     ignore_cleanup_errors=True) as dirname:
        folder = Path(dirname)
        (folder / 'app').mkdir()
        (folder / 'app/api.qi').write_text(make_producer(raw), 'utf8')
        consumer = folder / 'consumer.qi'
        consumer.write_text(lowered, 'utf8')
        for platform in ('windows', 'linux'):
            run(COMPILER, 'check', '--target', platform, consumer)
            binary = folder / ('app.exe' if platform == 'windows' else 'app.elf')
            run(COMPILER, 'build', '--target', platform, '-o', binary, consumer)
            if platform == 'windows' and sys.platform.startswith('win'):
                assert run(binary).strip() == 'QI_M9_ALIASES_OK'
        print('PASS M9.2 aliased imports compile cross-target and execute on Windows')


if __name__ == '__main__':
    main()
