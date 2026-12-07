#!/usr/bin/env python3
"""Native qi doc regression: real parsed pub API, cross-target, multi-file and no edits."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
QI = ROOT / 'build' / ('qi.exe' if sys.platform.startswith('win') else 'qi')


def cmd(*args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(QI), *args], cwd=cwd, text=True,
                          capture_output=True, timeout=30)


def must_ok(*args: str, cwd: Path = ROOT) -> str:
    p = cmd(*args, cwd=cwd)
    assert p.returncode == 0, (args, p.stdout, p.stderr)
    assert not p.stderr, (args, p.stderr)
    return p.stdout


def main() -> None:
    assert QI.is_file(), QI
    with tempfile.TemporaryDirectory(prefix='qi-doc-cli-') as tmp:
        other = Path(tmp)
        for target in ('linux', 'windows'):
            net = must_ok('doc', 'std/net', '--target', target, cwd=other)
            assert 'pub fun connect(ip: str, port: i64): !TcpStream' in net
            assert 'pub fun (s: TcpStream) read(buf: list[u8]): !i64' in net
            assert 'pub fun (s: TcpStream) write_all(buf: view[u8]): !void' in net
            assert 'pub enum Error {\n' in net and 'Os(i64)' in net
            assert 'from_os_error' not in net and 'fun main' not in net
            assert net == must_ok('doc', 'std/net', '--target', target, cwd=other)
        print('PASS qi doc std/net: self-contained root lookup, API-only, both targets, deterministic')

        sort = must_ok('doc', 'std/sort', cwd=other)
        assert 'pub fun by[T](xs: list[T], less: fun(T, T): bool): void' in sort, sort
        assert 'pub fun i64s(xs: list[i64]): void' in sort and 'pub fun strs(xs: list[str]): void' in sort
        json = must_ok('doc', 'std/encoding/json', cwd=other)
        assert '    Array(list[Value])' in json and '    Object(map[str, Value])' in json
        assert 'pub fun parse(text: str): !Value' in json
        assert 'pub fun (v: Value) as_array(): option[list[Value]]' in json
        assert 'fun at(' not in json and 'fun parse_value(' not in json
        print('PASS qi doc: generic declarations, canonical !T/list/function types, enum payloads')

        win = must_ok('doc', 'std/os', '--target', 'windows', cwd=other)
        linux = must_ok('doc', 'std/os', '--target', 'linux', cwd=other)
        assert 'capture_command_line(' in win and 'capture_argv(' not in win
        assert 'capture_argv(' in linux and 'capture_command_line(' not in linux
        assert 'pub type Captured {' in win and 'pub type Captured {' in linux
        print('PASS qi doc: platform-specific OS public API separation')

        pkg = other / 'demo'
        pkg.mkdir()
        (pkg / 'a.qi').write_text('pub type Box[T] {\n value: T\n}\npub type Widget {\n n: i64\n}\nfun hidden(): void {}\npub fun hello(x: i64): i64 { ret x }\n', encoding='utf8', newline='\n')
        (pkg / 'b.qi').write_text('pub enum State {\n Open\n Failed { code: i64, msg: str }\n}\npub fun (w: Widget) describe(): str { ret "ok" }\n', encoding='utf8', newline='\n')
        (pkg / 'platform_windows.qi').write_text('pub fun win_only(): void {}\n', encoding='utf8', newline='\n')
        (pkg / 'platform_linux.qi').write_text('pub fun linux_only(): void {}\n', encoding='utf8', newline='\n')
        (pkg / 'bad_test.qi').write_text('this is not valid Qi\n', encoding='utf8', newline='\n')
        doc_win = must_ok('doc', str(pkg), '--target', 'windows')
        doc_linux = must_ok('doc', str(pkg), '--target', 'linux')
        for txt in (doc_win, doc_linux):
            assert 'pub type Box[T] {' in txt and 'value: T' in txt
            assert 'pub enum State {' in txt and 'Failed { code: i64, msg: str }' in txt
            assert 'pub fun hello(x: i64): i64' in txt
            assert 'pub fun (w: Widget) describe(): str' in txt
            assert 'hidden(' not in txt
            assert 'this is not valid' not in txt
        assert 'win_only' in doc_win and 'linux_only' not in doc_win
        assert 'linux_only' in doc_linux and 'win_only' not in doc_linux
        assert cmd('doc', str(pkg / 'bad_test.qi')).returncode != 0
        print('PASS qi doc: multi-file directory merge, target filtering, excludes tests and private declarations')

        bad = other / 'invalid.qi'
        bad.write_text('pub fun broken(: void {}\n', encoding='utf8', newline='\n')
        invalid = cmd('doc', str(bad))
        assert invalid.returncode != 0 and 'error[' in invalid.stdout, invalid
        assert cmd('doc').returncode != 0
        assert cmd('doc', 'std/../net').returncode != 0
        print('PASS qi doc: parse diagnostics, explicit input, invalid std path rejection')
    print('PASS qi doc CLI regression')


if __name__ == '__main__':
    main()
