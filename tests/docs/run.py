#!/usr/bin/env python3
"""Ensure the self-contained Go-like stdlib HTML tracks real Qi APIs.

No HTML dependency or external network access required.
"""
from __future__ import annotations

from collections import Counter
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / 'docs/stdlib.html'
COMPILER = ROOT / 'build' / ('qi.exe' if sys.platform.startswith('win') else 'qi')
SOURCES = ('std/fs/fs.qi', 'std/os/os.qi', 'std/os/os_windows.qi',
           'std/os/os_linux.qi', 'std/bytes/bytes.qi', 'std/flag/flag.qi', 'lib/net/net.qi',
           'std/encoding/csv/csv.qi', 'std/encoding/base64/base64.qi',
           'std/encoding/json/json.qi')


class Document(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.duplicate_ids: set[str] = set()
        self.fragment_targets: list[str] = []
        self.source_links: list[tuple[str, int]] = []
        self.signatures: list[str] = []
        self.examples: list[str] = []
        self.in_signature = False
        self.in_pre = False
        self.in_code = False
        self.buffer = ''

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if a.get('id'):
            if a['id'] in self.ids:
                self.duplicate_ids.add(a['id'])
            self.ids.add(a['id'])
        if tag == 'a' and (a.get('href') or '').startswith('#'):
            self.fragment_targets.append(a['href'][1:])
        if tag == 'a':
            link = a.get('href') or ''
            prefix = 'https://github.com/picasso250/qi-lang/blob/master/'
            if link.startswith(prefix):
                match = re.fullmatch(r'([^#]+)#L(\d+)', link[len(prefix):])
                if match:
                    self.source_links.append((match.group(1), int(match.group(2))))
        if tag == 'div' and 'signature' in (a.get('class') or '').split():
            self.in_signature = True
            self.buffer = ''
        if tag == 'pre':
            self.in_pre = True
        if tag == 'code' and self.in_pre:
            self.in_code = True
            self.buffer = ''

    def handle_data(self, data: str) -> None:
        if self.in_signature or self.in_code:
            self.buffer += data

    def handle_endtag(self, tag: str) -> None:
        if tag == 'div' and self.in_signature:
            self.signatures.append(self.buffer.strip())
            self.in_signature = False
        if tag == 'code' and self.in_code:
            self.examples.append(self.buffer)
            self.in_code = False
        if tag == 'pre':
            self.in_pre = False


def main() -> None:
    source = PAGE.read_text(encoding='utf8')
    assert '<script src=' not in source and '<link rel="stylesheet"' not in source
    assert '<meta name="viewport"' in source and '<html lang="zh-CN">' in source
    assert 'import "std/net"' not in source.replace('还不能写 <code>import "std/net"</code>', '')
    doc = Document()
    doc.feed(source)
    assert not doc.duplicate_ids, doc.duplicate_ids
    assert set(doc.fragment_targets).issubset(doc.ids), set(doc.fragment_targets) - doc.ids
    for package in ('fs', 'os', 'bytes', 'net', 'flag', 'csv', 'base64', 'json'):
        assert package in doc.ids, package
    print('PASS docs HTML: offline, responsive, 8 packages and valid anchors')

    # Check in both directions: newly exported APIs must appear in the docs,
    # and documentation must not retain signatures removed from source.
    public_functions: set[str] = set()
    public_types: list[str] = []
    for relative in SOURCES:
        text = (ROOT / relative).read_text(encoding='utf8')
        for line in text.splitlines():
            line = line.strip()
            if line.startswith('pub fun '):
                public_functions.add(line.split(' {', 1)[0].strip())
            if line.startswith(('pub enum ', 'pub type ')):
                public_types.append(line.split('{')[0].strip())
    documented_functions = {x for x in doc.signatures if x.startswith('pub fun ')}
    documented_types = [x.split('{')[0].strip() for x in doc.signatures
                        if x.startswith(('pub enum ', 'pub type '))]
    assert public_functions == documented_functions, (
        'missing docs', public_functions - documented_functions,
        'stale docs', documented_functions - public_functions)
    assert Counter(public_types) == Counter(documented_types), (
        'source types', public_types, 'documented types', documented_types)
    for relative, line in doc.source_links:
        path = ROOT / relative
        assert path.is_file(), relative
        lines = path.read_text(encoding='utf8').splitlines()
        assert 1 <= line <= len(lines), (relative, line)
        assert lines[line - 1].strip().startswith(('pub fun ', 'pub enum ', 'pub type ')), (relative, line)
    print('PASS docs API: every exported function, method, enum and type matches source; source links valid')

    # All complete Qi examples must compile with the real self-hosted compiler.
    # net example explicitly targets a file placed at repository root.
    full_examples = [x for x in doc.examples if x.lstrip().startswith('import ')]
    assert len(full_examples) == 12, len(full_examples)
    with tempfile.TemporaryDirectory(dir=ROOT, prefix='qi-docs-',
                                     ignore_cleanup_errors=True) as work_name:
        for i, example in enumerate(full_examples):
            file = Path(work_name) / f'example{i}.qi'
            # In a temporary root subdirectory, net needs one additional ..
            # path component; preserve the user-visible root-file example.
            example = example.replace('import "lib/net"', 'import "../lib/net"')
            file.write_text(example, encoding='utf8')
            result = subprocess.run([str(COMPILER), 'check', str(file)], cwd=ROOT,
                                    capture_output=True, text=True, timeout=25)
            assert result.returncode == 0, (file, result.stdout, result.stderr)
    print('PASS docs examples: fs, os, bytes, net, flag, csv, base64, json checked by actual Qi compiler')
    # The showcase's principal !T example must not drift into untested pseudocode.
    showcase = (ROOT / 'docs/showcase.html').read_text(encoding='utf8')
    demo = ROOT / 'examples/showcase_open_error.qi'
    assert '01.5 / One Error Pipeline' in showcase and 'examples/showcase_open_error.qi' in showcase
    assert '03 · !T &amp; ? 开放错误' in showcase
    for target in ('windows', 'linux'):
        check = subprocess.run([str(COMPILER), 'check', '--target', target, str(demo)],
                               cwd=ROOT, capture_output=True, text=True, timeout=25)
        assert check.returncode == 0 and check.stdout.strip() == 'OK', (target, check.stdout, check.stderr)
    native = subprocess.run([str(COMPILER), 'test', str(demo)], cwd=ROOT,
                            capture_output=True, text=True, timeout=25)
    assert native.returncode == 0 and '1 passed, 0 failed' in native.stdout, (native.stdout, native.stderr)
    print('PASS showcase !T + ? example: Windows/Linux typecheck + native error-propagation test')

    # Append-only generation is the showcase's main AI workflow claim.
    # Verify that its displayed before/after listings are EXACT Qi source and
    # exact qi fmt output. Both must compile; native behavior must be identical.
    import_demo = ROOT / 'examples/showcase_tail_import.qi'
    assert 'id="append-import"' in showcase and 'href="#append-import"' in showcase
    def shown_code(phase: str) -> str:
        found = re.search(r'<code data-tail-import="' + phase + r'">(.*?)</code>', showcase, re.S)
        assert found, phase
        return unescape(found.group(1)).rstrip('\n') + '\n'

    before = shown_code('before')
    after = shown_code('after')
    assert import_demo.read_text(encoding='utf8') == before, 'showcase source drift'
    fmt = subprocess.run([str(COMPILER), 'fmt', '--stdout', str(import_demo)],
                         cwd=ROOT, capture_output=True, text=True, timeout=25)
    assert fmt.returncode == 0 and fmt.stdout == after, (fmt.stdout, fmt.stderr)
    assert after.startswith('import "std/bytes"\n\n')
    with tempfile.TemporaryDirectory(dir=ROOT, prefix='qi-docs-import-',
                                     ignore_cleanup_errors=True) as folder_name:
        folder = Path(folder_name)
        formatted = folder / 'formatted.qi'
        formatted.write_text(after, encoding='utf8', newline='\n')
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
    print('PASS showcase append-only import: exact source/fmt listings, idempotence, both targets, identical native output')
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
    print('PASS AI_SPEC std/os: explicit args, platform capture APIs and Captured fields')
    print('PASS Qi standard library HTML documentation')


if __name__ == '__main__':
    main()
