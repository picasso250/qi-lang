#!/usr/bin/env python3
"""Native qi doc regression: real parsed pub API, cross-target, multi-file and no edits."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
QI = ROOT / 'build' / ('qi.exe' if sys.platform.startswith('win') else 'qi')


def cmd(*args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(QI), *args], cwd=cwd, text=True, encoding="utf8",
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
        json_doc = must_ok('doc', 'std/encoding/json', cwd=other)
        assert '    Array(list[Value])' in json_doc and '    Object(map[str, Value])' in json_doc
        assert 'pub fun parse(text: str): !Value' in json_doc
        assert 'pub fun (v: Value) as_array(): option[list[Value]]' in json_doc
        assert 'fun at(' not in json_doc and 'fun parse_value(' not in json_doc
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

        # User-visible type spelling, independent of the compiler's internal representation.
        mismatch = other / "type_mismatch.qi"
        for typ in ("list[i64]", "list[u8]", "list[str]", "i64", "u16", "u32"):
            mismatch.write_text(f"fun main(): void {{ let x: {typ} = true }}\n", encoding="utf8")
            result = cmd("check", "--error-format=json", str(mismatch))
            assert result.returncode != 0, result
            errors = json.loads(result.stdout)
            assert any(d["code"] == "E0304" and d.get("expected") == typ for d in errors), errors
        print("PASS canonical type names in structured diagnostics")

        contracts = other / 'contracts.qi'
        contracts.write_text("""pub fun bounded(n: i64): i64
    pre n >= 0
    pre n < 100
    post result == n + 1
{
    ret n + 1
}
pub fun inline(n: i64): i64 pre n >= 0
    post result >= n { ret n }
pub fun identity[T](x: T): T
    post true
{
    ret x
}
pub fun quoted(s: str): bool
    pre s != "a#b"
    post result == (s == "你好")
{
    ret s == "你好"
}
pub fun multiline(n: i64): i64
    pre match true {
        true => n >= 0
        false => false
    }
    post result == n
{
    ret n
}
fun private(n: i64): i64
    pre n == 666
{ ret n }
""", encoding='utf8', newline='\r\n')
        for target in ('windows', 'linux'):
            txt = must_ok('doc', str(contracts), '--target', target)
            assert 'pub fun bounded(n: i64): i64\n    pre n >= 0\n    pre n < 100\n    post result == n + 1\n' in txt, txt
            assert 'pub fun inline(n: i64): i64\n    pre n >= 0\n    post result >= n\n' in txt, txt
            assert 'pub fun identity[T](x: T): T\n    post true\n' in txt, txt
            assert '    pre s != "a#b"\n    post result == (s == "你好")\n' in txt, txt
            assert '    pre match true {\n        true => n >= 0\n        false => false\n    }\n    post result == n\n' in txt, txt
            assert '666' not in txt and 'private(' not in txt and '{ ret n }' not in txt, txt
            assert txt == must_ok('doc', str(contracts), '--target', target)
        print('PASS qi doc: source-exact pre/post, inline and multiline clauses, CRLF, generic templates, private exclusion')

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
