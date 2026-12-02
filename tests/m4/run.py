#!/usr/bin/env python3
"""M4.1: unbounded params, slice[T], requires/ensures, enum u8 truncation."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path


TESTS = Path(__file__).resolve().parents[1]
ROOT = TESTS.parent
sys.path.insert(0, str(TESTS))
import qi_runner


LOGIC_SRC = r"""enum E {
    B(u8)
    S { v: u8 }
}

type Box {
    n: i64
}

fun keyword_names(slice: i64, requires: i64, ensures: i64): i64 {
    ret slice + requires + ensures
}

fun sum5(a: i64, b: i64, c: i64, d: i64, e: i64): i64
    requires e >= 0
    ensures result == a + b + c + d + e
{
    ret a + b + c + d + e
}

fun pick6(a: i64, b: i64, c: i64, d: i64, e: i64, f: i64): i64 {
    ret e * 10 + f
}

fun sum8(a: i64, b: i64, c: i64, d: i64, e: i64, f: i64, g: i64, h: i64): i64 {
    if a == 0 {
        ret b + c + d + e + f + g + h
    }
    ret sum8(a - 1, b, c, d, e, f, g, h + 1)
}

fun fifth_u8(a: i64, b: i64, c: i64, d: i64, e: u8): i64 {
    ret e
}

fun id_n(n: i64): i64 {
    ret n
}

fun alloc_n(n: i64): i64 {
    let xs: list[i64] = []
    let i = 0
    for i < n {
        push(xs, i)
        i = i + 1
    }
    ret xs[n - 1]
}

fun (b: Box) four(a: i64, c: i64, d: i64, e: u8): i64 {
    ret b.n + a + c + d + e
}

fun (b: Box) mix(a: i64, s: str, flag: E, k: u8, extra: i64): i64
    requires a >= 0
    ensures result >= b.n
{
    let bit = match flag {
        E.B(v) => v
        E.S { v } => v
    }
    ret b.n + a + s.len + bit + k + extra
}

fun clamp_add(a: i64, b: i64): i64
    requires a >= 0
    requires b >= 0
    ensures result >= a && result >= b
{
    ret a + b
}

test "enum u8 truncation matches as values and map keys" {
    assert(E.B(257) == E.B(1), "tuple trunc")
    assert(E.S { v: 257 } == E.S { v: 1 }, "struct trunc")
    let m: map[E, i64] = {}
    m.set(E.B(257), 7)
    assert(m.get(E.B(1)) == some(7), "tuple key")
    m.set(E.S { v: 257 }, 8)
    assert(m.get(E.S { v: 1 }) == some(8), "struct key")
}

test "calls with 5, 6 and 8 arguments, methods, and nested alloc" {
    assert(keyword_names(1, 2, 3) == 6, "names are not keywords")
    assert(sum5(1, 2, 3, 4, 5) == 15, "sum5")
    assert(pick6(1, 2, 3, 4, 5, 6) == 56, "pick6")
    assert(pick6(id_n(1), id_n(2), id_n(3), id_n(4), id_n(5), id_n(6)) == 56, "nested pick6")
    assert(sum8(3, 1, 1, 1, 1, 1, 1, 1) == 10, "recursive sum8")
    assert(fifth_u8(0, 0, 0, 0, 257) == 1, "stack u8 trunc")
    let box = Box { n: 1 }
    assert(box.four(2, 3, 4, 257) == 11, "method 5 args")
    let wide = Box { n: 10 }
    assert(wide.mix(1, "ab", E.B(257), 3, 4) == 21, "method 6 args")
    assert(clamp_add(2, 3) == 5, "contracts pass")
    assert(sum5(alloc_n(100000), alloc_n(100000), alloc_n(100000), alloc_n(100000), alloc_n(100000)) == 499995, "args survive alloc")
}

fun main(): void {
    print("logic\n")
}

test "str and list and slice ranges, including open ends" {
    let s = "abcdef"
    assert(s[1..4] == "bcd", "str mid")
    assert(s[..2] == "ab", "str head")
    assert(s[3..] == "def", "str tail")
    assert(s[..] == "abcdef", "str all")
    assert(s[2..2] == "", "str empty")

    let xs: list[i64] = []
    push(xs, 10)
    push(xs, 20)
    push(xs, 30)
    push(xs, 40)
    let sl = xs[1..3]
    assert(sl.len == 2, "sl len")
    assert(sl[0] == 20, "sl0")
    assert(sl[1] == 30, "sl1")
    xs[1] = 21
    assert(sl[0] == 21, "zero copy")
    let sl2 = sl[1..2]
    assert(sl2.len == 1, "reslice len")
    assert(sl2[0] == 30, "reslice value")
    let head = xs[..2]
    assert(head.len == 2, "head len")
    assert(head[0] == 10, "head0")
    assert(head[1] == 21, "head1")
    let tail = xs[2..]
    assert(tail[0] == 30, "tail0")
    assert(tail[1] == 40, "tail1")
    let all = xs[..]
    assert(all.len == 4, "all len")
    assert(all[3] == 40, "all last")
    let empty = xs[2..2]
    assert(empty.len == 0, "empty slice")

    let bs = bytes("Az")
    let raw = bs[0..2]
    assert(raw.len == 2, "u8 len")
    assert(raw[0] == 65, "u8 A")
    assert(raw[1] == 122, "u8 z")
    bs[1] = 66
    assert(raw[1] == 66, "u8 zero copy")
}

fun inline_req(ok_flag: bool): i64 requires ok_flag {
    ret 42
}

fun param_named_result(result: i64): i64
    ensures result == 10
{
    ret result + 1
}

fun match_contract(x: option[i64]): option[i64]
    requires match x {
        some(v) => v > 0
        none => false
    }
    ensures match result {
        some(w) => w > 10
        none => false
    }
{
    ret match x {
        some(v) => some(v + 10)
        none => none
    }
}

test "contracts: inline requires, match bindings, and result param shadowing" {
    assert(inline_req(true) == 42, "inline requires")
    assert(param_named_result(10) == 11, "param named result not shadowed")
    assert(match_contract(some(5)) == some(15), "match bindings in requires/ensures")
}
"""

BAD_SRC = """fun bad(): void {
    let xs: list[i64] = []
    push(xs, 1)
    let sl = xs[0..1]
    sl[0] = 1
    sl.len = 2
    push(sl, 1)
    let eq = sl == sl
    let m: map[slice[i64], i64] = {}
}
"""

REQ_FAIL = """fun boom(a: i64): i64
    requires a >= 0
{
    ret a
}

fun main(): void {
    let n = boom(0 - 1)
    print(itoa(n))
}
"""

ENS_FAIL = """fun boom(a: i64): i64
    ensures result > 10
{
    ret a
}

fun main(): void {
    let n = boom(1)
    print(itoa(n))
}
"""

ENS_TRY_FAIL = """fun fail_inner(): result[i64, str] {
    ret err("boom")
}

fun wrap(): result[i64, str]
    ensures match result {
        ok(_) => true
        err(_) => false
    }
{
    let v = fail_inner()?
    ret ok(v)
}

fun main(): void {
    let r = wrap()
    print("UNREACHABLE")
}
"""

LIST_OOB = """fun main(): void {
    let xs: list[i64] = []
    push(xs, 1)
    let sl = xs[0..2]
    print(itoa(sl.len))
}
"""

SLICE_OOB = """fun main(): void {
    let xs: list[i64] = []
    push(xs, 1)
    push(xs, 2)
    let sl = xs[0..2]
    let bad = sl[0..3]
    print(itoa(bad.len))
}
"""

INDEX_OOB = """fun main(): void {
    let xs: list[i64] = []
    push(xs, 1)
    let sl = xs[0..1]
    print(itoa(sl[1]))
}
"""

STR_OOB = """fun main(): void {
    let s = "ab"
    let t = s[0..3]
    print(t)
}
"""

GC_SRC = """fun make_view(): slice[i64] {
    let xs: list[i64] = []
    let i = 0
    for i < 64 {
        push(xs, 1000 + i)
        i = i + 1
    }
    ret xs[8..16]
}

fun churn(): i64 {
    let i = 0
    let acc = 0
    for i < 20000 {
        let junk: list[i64] = []
        let j = 0
        for j < 48 {
            push(junk, i + j)
            j = j + 1
        }
        acc = acc + junk[47]
        i = i + 1
    }
    ret acc
}

fun main(): void {
    let sl = make_view()
    let n = churn()
    assert(sl.len == 8, "len")
    assert(sl[0] == 1008, "first")
    assert(sl[7] == 1015, "last")
    assert(n > 0, "churn")
    print("OK\\n")
}
"""


def run_qi(compiler: Path, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(compiler), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="strict",
        timeout=120,
    )


def expect_codes(compiler: Path, cwd: Path, name: str, source: str, expected: list[str]) -> bool:
    path = cwd / name
    path.write_text(source, encoding="utf-8", newline="\n")
    res = run_qi(compiler, cwd, "check", "--error-format=json", name)
    if res.returncode == 0:
        print(f"  FAIL  {name}: check unexpectedly passed")
        return False
    try:
        codes = [d["code"] for d in json.loads(res.stdout)]
    except json.JSONDecodeError:
        print(f"  FAIL  {name}: expected JSON diagnostics, got:\n{res.stdout}\n{res.stderr}")
        return False
    if codes != expected:
        print(f"  FAIL  {name}: expected {expected}, got {codes}\n{res.stdout}")
        return False
    print(f"  PASS  {name} ({', '.join(codes)})")
    return True


def expect_run(compiler: Path, cwd: Path, name: str, source: str, rc: int, needle: str) -> bool:
    path = cwd / name
    path.write_text(source, encoding="utf-8", newline="\n")
    exe = cwd / (name + ("" if sys.platform.startswith("linux") else ".exe"))
    res = run_qi(compiler, cwd, "build", "-o", str(exe), name)
    if res.returncode != 0:
        print(f"  FAIL  {name}: build failed:\n{res.stdout}\n{res.stderr}")
        return False
    run = subprocess.run([str(exe)], cwd=cwd, capture_output=True, text=True, timeout=60)
    out = run.stdout + run.stderr
    if run.returncode != rc or (needle != "" and needle not in out):
        print(f"  FAIL  {name}: rc={run.returncode} expected {rc}, out={out!r}")
        return False
    print(f"  PASS  {name} (rc={rc})")
    return True


def main() -> int:
    compiler = qi_runner.compiler_path()
    is_linux = sys.platform.startswith("linux")
    cross = "windows" if is_linux else "linux"
    magic = b"MZ" if is_linux else b"\x7fELF"
    failed = False

    logic = LOGIC_SRC

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        work = Path(tmp)
        logic_path = work / "logic.qi"
        logic_path.write_text(logic, encoding="utf-8", newline="\n")
        res = run_qi(compiler, work, "test", "logic.qi")
        if res.returncode != 0 or "4 passed, 0 failed" not in res.stdout:
            print(f"  FAIL  logic.qi:\n{res.stdout}\n{res.stderr}")
            failed = True
        else:
            print("  PASS  logic.qi (4 tests)")

        cross_out = work / "logic_cross"
        res = run_qi(compiler, work, "build", "--target", cross, "-o", str(cross_out), "logic.qi")
        if res.returncode != 0 or not cross_out.is_file() or not cross_out.read_bytes().startswith(magic):
            print(f"  FAIL  logic cross-build ({cross}):\n{res.stdout}\n{res.stderr}")
            failed = True
        else:
            print(f"  PASS  logic cross-build ({cross})")

        if not expect_codes(compiler, work, "bad.qi", BAD_SRC, ["E0317", "E0317", "E0312", "E0313", "E0316"]):
            failed = True
        if not expect_run(compiler, work, "req.qi", REQ_FAIL, 1, "CONTRACT VIOLATION (requires) (req.qi:2): in 'boom'"):
            failed = True
        if not expect_run(compiler, work, "ens.qi", ENS_FAIL, 1, "CONTRACT VIOLATION (ensures) (ens.qi:2): in 'boom'"):
            failed = True
        if not expect_run(compiler, work, "ens_try.qi", ENS_TRY_FAIL, 1, "CONTRACT VIOLATION (ensures) (ens_try.qi:6): in 'wrap'"):
            failed = True
        if not expect_run(compiler, work, "list_oob.qi", LIST_OOB, 1, "RUNTIME ERROR: list slice out of bounds"):
            failed = True
        if not expect_run(compiler, work, "slice_oob.qi", SLICE_OOB, 1, "RUNTIME ERROR: slice range out of bounds"):
            failed = True
        if not expect_run(compiler, work, "index_oob.qi", INDEX_OOB, 1, "RUNTIME ERROR: slice index out of bounds"):
            failed = True
        if not expect_run(compiler, work, "str_oob.qi", STR_OOB, 1, ""):
            failed = True

        gc_path = work / "gc_view.qi"
        gc_path.write_text(GC_SRC, encoding="utf-8", newline="\n")
        gc_exe = work / ("gc_view" if is_linux else "gc_view.exe")
        res = run_qi(compiler, work, "build", "-o", str(gc_exe), "gc_view.qi")
        if res.returncode != 0:
            print(f"  FAIL  gc_view build:\n{res.stdout}\n{res.stderr}")
            failed = True
        else:
            run = subprocess.run([str(gc_exe)], cwd=work, capture_output=True, text=True, timeout=120)
            if run.returncode != 0 or "OK" not in run.stdout:
                print(f"  FAIL  gc_view runtime rc={run.returncode} out={run.stdout!r} err={run.stderr!r}")
                failed = True
            else:
                print("  PASS  slice backing survives GC")
            gc_cross = work / "gc_cross"
            res = run_qi(compiler, work, "build", "--target", cross, "-o", str(gc_cross), "gc_view.qi")
            if res.returncode != 0 or not gc_cross.read_bytes().startswith(magic):
                print(f"  FAIL  gc_view cross-build ({cross}):\n{res.stdout}\n{res.stderr}")
                failed = True
            else:
                print(f"  PASS  gc_view cross-build ({cross})")

    if failed:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
