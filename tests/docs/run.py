#!/usr/bin/env python3
"""Verify docs/stdlib.html matches live `qi doc` output and showcase/AI_SPEC stay valid."""
from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / 'docs/stdlib.html'
COMPILER = ROOT / 'build' / ('qi.exe' if sys.platform.startswith('win') else 'qi')
sys.path.insert(0, str(ROOT / 'docs'))
import gen_stdlib  # noqa: E402


class Document(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.duplicate_ids: set[str] = set()
        self.fragment_targets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if a.get('id'):
            if a['id'] in self.ids:
                self.duplicate_ids.add(a['id'])
            self.ids.add(a['id'])
        if tag == 'a' and (a.get('href') or '').startswith('#'):
            self.fragment_targets.append(a['href'][1:])


def main() -> None:
    source = PAGE.read_text(encoding='utf8')
    expected = gen_stdlib.build_html()
    assert source == expected, 'docs/stdlib.html is out of sync; run `python docs/gen_stdlib.py`'
    assert '<script src=' not in source and '<link rel="stylesheet"' not in source
    assert '<meta name="viewport"' in source and '<html lang="zh-CN">' in source
    doc = Document()
    doc.feed(source)
    assert not doc.duplicate_ids, doc.duplicate_ids
    assert set(doc.fragment_targets).issubset(doc.ids), set(doc.fragment_targets) - doc.ids
    expected_pkgs = [gen_stdlib.slug(pkg) for _, items in gen_stdlib.GROUPS for pkg, *_ in items]
    for package in expected_pkgs:
        assert package in doc.ids, package
    print(f'PASS docs stdlib.html: offline, zero-drift from qi doc, {len(expected_pkgs)} packages, valid anchors')
    # Verify the showcase's companion example programs still check, format, and run.
    demo = ROOT / 'examples/showcase_open_error.qi'
    for target in ('windows', 'linux'):
        check = subprocess.run([str(COMPILER), 'check', '--target', target, str(demo)],
                               cwd=ROOT, capture_output=True, text=True, timeout=25)
        assert check.returncode == 0 and check.stdout.strip() == 'OK', (target, check.stdout, check.stderr)
    native = subprocess.run([str(COMPILER), 'test', str(demo)], cwd=ROOT,
                            capture_output=True, text=True, timeout=25)
    assert native.returncode == 0 and '1 passed, 0 failed' in native.stdout, (native.stdout, native.stderr)
    print('PASS showcase !T + ? example: Windows/Linux typecheck + native error-propagation test')

    import_demo = ROOT / 'examples/showcase_tail_import.qi'
    fmt = subprocess.run([str(COMPILER), 'fmt', '--stdout', str(import_demo)],
                         cwd=ROOT, capture_output=True, text=True, timeout=25)
    assert fmt.returncode == 0 and fmt.stdout.startswith('import "std/bytes"\n\n'), (fmt.stdout, fmt.stderr)
    with tempfile.TemporaryDirectory(dir=ROOT, prefix='qi-docs-import-',
                                     ignore_cleanup_errors=True) as folder_name:
        folder = Path(folder_name)
        formatted = folder / 'formatted.qi'
        formatted.write_text(fmt.stdout, encoding='utf8', newline='\n')
        fixed = subprocess.run([str(COMPILER), 'fmt', '--check', str(formatted)],
                               cwd=ROOT, capture_output=True, text=True, timeout=25)
        assert fixed.returncode == 0, (fixed.stdout, fixed.stderr)
        for target in ('windows', 'linux'):
            for file in (import_demo, formatted):
                check = subprocess.run([str(COMPILER), 'check', '--target', target, str(file)],
                                       cwd=ROOT, capture_output=True, text=True, timeout=25)
                assert check.returncode == 0 and check.stdout.strip() == 'OK', (target, file, check.stdout, check.stderr)
        suffix = '.exe' if sys.platform.startswith('win') else ''
        observed = []
        for label, file in (('before', import_demo), ('after', formatted)):
            output = folder / (label + suffix)
            built = subprocess.run([str(COMPILER), 'build', '-o', str(output), str(file)],
                                   cwd=ROOT, capture_output=True, text=True, timeout=25)
            assert built.returncode == 0 and output.exists(), (label, built.stdout, built.stderr)
            run = subprocess.run([str(output)], cwd=ROOT, capture_output=True, text=True, timeout=10)
            assert run.returncode == 0, (label, run.stdout, run.stderr)
            observed.append(run.stdout)
        assert observed == ['Hello, Qi!\n', 'Hello, Qi!\n'], observed
    print('PASS showcase append-only import: idempotent fmt, both targets, identical native output')
    # Keep the compact AI guide aligned with the actual process APIs.
    ai_spec = (ROOT / 'docs/AI_SPEC.md').read_text(encoding='utf8')
    os_common = (ROOT / 'std/os/os.qi').read_text(encoding='utf8')
    os_linux = (ROOT / 'std/os/os_linux.qi').read_text(encoding='utf8')
    os_windows = (ROOT / 'std/os/os_windows.qi').read_text(encoding='utf8')
    assert '`argv: list[str]`' not in ai_spec, 'stale implicit argv global in AI_SPEC'
    assert 'os.args()[1..]' in ai_spec and 'there is no global `argv`' in ai_spec
    assert 'pub fun args(): list[str]' in os_common and 'args(): list[str]' in ai_spec
    assert 'pub type Captured {' in os_common and 'stdout: list[u8]' in os_common and 'exit_code: i64' in os_common
    for code, name in ((os_linux, 'capture_argv'), (os_windows, 'capture_command_line')):
        assert 'pub fun ' + name + '(' in code and 'os.' + name + '(' in ai_spec, name
    process = (ROOT / 'std/process/process.qi').read_text(encoding='utf8')
    assert 'pub fun capture(executable: str, args: list[str], max_bytes: i64, timeout_ms: i64): !Captured' in process
    assert 'process.capture(exe, args, max_bytes, timeout_ms)' in ai_spec
    print('PASS AI_SPEC: explicit args, portable capture and raw platform escape hatches')
    print('PASS Qi standard library HTML documentation')


if __name__ == '__main__':
    main()
