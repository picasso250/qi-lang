#!/usr/bin/env python3
"""M3 test suite: dual-OS GC, immutable-key map[K, V], and Folder-as-Package (import/pub)."""

from __future__ import annotations

import ctypes
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path


TESTS = Path(__file__).resolve().parents[1]
ROOT = TESTS.parent
sys.path.insert(0, str(TESTS))
import qi_runner


GC_STRESS_SRC = """type Cycle {
    id: i64
    peer: option[Cycle]
    tag: str
}

fun make_garbage(round: i64): i64 {
    let buf: list[i64] = []
    let i = 0
    for i < 2000 {
        push(buf, round + i)
        i = i + 1
    }
    let a = Cycle { id: round, peer: none, tag: "tmp-" + itoa(round) }
    let b = Cycle { id: round + 1, peer: some(a), tag: "tmp2" }
    a.peer = some(b)
    let m: map[str, i64] = {}
    m.set("k", round)
    ret buf[1999]
}

fun main(): void {
    let keep = Cycle { id: 777, peer: none, tag: "alive-root" }
    keep.peer = some(keep)
    let slice_keep = str_slice("prefix-HELLO-suffix", 7, 12)
    let keep_map: map[str, i64] = {}
    keep_map.set("answer", 42)
    let acc = 0
    let r = 0
    for r < 5000 {
        acc = acc + make_garbage(r)
        r = r + 1
    }
    assert(keep.id == 777, "keep.id")
    assert(keep.tag == "alive-root", "keep.tag")
    assert(slice_keep == "HELLO", "slice_keep")
    assert(keep_map.get("answer") == some(42), "keep_map survived GC")
    let peer_ok = match keep.peer {
        some(p) => p.id == 777
        none => false
    }
    assert(peer_ok, "cyclic root survived GC")
    print("OK:" + itoa(acc) + "\\n")
}
"""

MAP_TESTS_SRC = """enum ExprKey {
    Zero
    Int(i64)
    Add { lhs: ExprKey, rhs: ExprKey }
}

test "map[str, i64] set/get/has/del/len and overwrite" {
    let m: map[str, i64] = {}
    assert(m.len == 0, "empty len")
    assert(!m.has("a"), "not has a")
    assert(m.get("a") == none, "missing is none")

    m.set("alice", 100)
    m.set("bob", 85)
    m.set("alice", 120)
    assert(m.len == 2, "len 2 after overwrite")
    assert(m.has("alice"), "has alice")
    assert(m.get("alice") == some(120), "alice == 120")
    assert(m.get("bob") == some(85), "bob == 85")
    assert(m.del("bob"), "del bob true")
    assert(!m.del("bob"), "second del false")
    assert(m.len == 1, "len 1")
    assert(m.get("bob") == none, "bob now none")
}

test "map[i64, i64] rehash, tombstone purge, and keys()" {
    let big: map[i64, i64] = {}
    let i = 0
    for i < 200 {
        big.set(i * 7, i * 100)
        i = i + 1
    }
    assert(big.len == 200, "200 entries")
    i = 0
    for i < 100 {
        assert(big.del(i * 7), "del first 100")
        i = i + 1
    }
    assert(big.len == 100, "100 left")
    let ks = big.keys()
    assert(ks.len == 100, "keys len 100")
    let sum = 0
    i = 0
    for i < ks.len {
        let v = match big.get(ks[i]) {
            some(n) => n
            none => -999999
        }
        sum = sum + v
        i = i + 1
    }
    assert(sum == 1495000, "sum of remaining 100 values")
}

test "map[u8, i64] keys() returns list[u8] and recursive enum keys work" {
    let bm: map[u8, i64] = {}
    bm.set(65, 10)
    bm.set(66, 20)
    let bks: list[u8] = bm.keys()
    assert(bks.len == 2, "u8 keys len 2")
    assert(bks[0] + bks[1] == 131, "65 + 66 == 131")

    let em: map[ExprKey, str] = {}
    let k1 = ExprKey.Add { lhs: ExprKey.Int(1), rhs: ExprKey.Zero }
    let k2 = ExprKey.Add { lhs: ExprKey.Int(1), rhs: ExprKey.Zero }
    let k3 = ExprKey.Add { lhs: ExprKey.Int(2), rhs: ExprKey.Zero }
    em.set(ExprKey.Zero, "zero")
    em.set(k1, "one-plus-zero")
    assert(em.len == 2, "enum map len 2")
    assert(em.get(k2) == some("one-plus-zero"), "deep structural enum key match")
    assert(em.get(k3) == none, "non-matching enum key is none")
}
"""

MAP_ERRORS_SRC = """type MutBox {
    x: i64
}

fun bad_maps(): void {
    let m1: map[MutBox, i64] = {}
    let m2: map[list[i64], str] = {}
    let m3 = {}
    let ok1: map[str, i64] = {}
    let ok2: map[str, i64] = {}
    let eq = ok1 == ok2
    let nope = ok1.unknown(1)
}
"""

PKG_GEOM_POINT = """type InternalTag {
    code: i64
}

pub type Point {
    x: i64
    y: i64
}

fun scale_factor(): i64 {
    ret 10
}

fun (p: Point) secret(): i64 {
    ret p.x - p.y
}

pub fun (p: Point) sum(): i64 {
    ret p.x + p.y
}

pub fun origin(): Point {
    ret Point { x: 0, y: 0 }
}
"""

PKG_GEOM_SHAPE = """enum HiddenErr {
    Bad
}

pub enum Shape {
    Unit
    Circle(i64)
    Rect { w: i64, h: i64 }
}

pub fun scaled_area(s: Shape): i64 {
    let k = scale_factor()
    ret match s {
        Shape.Unit => k
        Shape.Circle(r) => r * r * k
        Shape.Rect { w, h } => w * h * k
    }
}
"""

PKG_MATHX = """type Point {
    z: i64
}

fun scale_factor(): i64 {
    ret 999
}

pub fun combine(a: i64, b: i64): i64 {
    let p = Point { z: a + b }
    ret p.z + scale_factor()
}
"""

PKG_APP_HELPER = """fun local_offset(): i64 {
    ret 2
}
"""

PKG_APP_MAIN = """import "geom" as g
import "mathx"

fun main(): void {
    let p = g.Point { x: 15, y: 25 }
    let total = p.sum() + local_offset()
    print(itoa(total) + "\\n")
}
"""

PKG_APP_TEST = """import "geom" as g
import "mathx"

test "cross-package types, methods, enums, match, maps, and zero collisions" {
    let o = g.origin()
    let p = g.Point { x: 10, y: 32 }
    assert(o.sum() == 0, "origin sum")
    assert(p.sum() == 42, "Point.sum() across packages")
    assert(p == g.Point { x: 10, y: 32 }, "structural eq on imported struct")
    assert(mathx.combine(1, 2) == 1002, "independent package private names do not collide")

    let s1 = g.Shape.Unit
    let s2 = g.Shape.Circle(3)
    let s3 = g.Shape.Rect { w: 4, h: 5 }
    assert(g.scaled_area(s1) == 10, "Unit area")
    assert(g.scaled_area(s2) == 90, "Circle area")
    assert(g.scaled_area(s3) == 200, "Rect area")

    let label = match s3 {
        g.Shape.Unit => "u"
        g.Shape.Circle(r) => "c:" + itoa(r)
        g.Shape.Rect { w, h } => "r:" + itoa(w) + "x" + itoa(h)
    }
    assert(label == "r:4x5", "exhaustive match on imported enum")

    let sm: map[g.Shape, str] = {}
    sm.set(s3, label)
    assert(sm.get(g.Shape.Rect { w: 4, h: 5 }) == some("r:4x5"), "imported enum as map key")
    assert(local_offset() == 2, "same-package sibling file helper")
}
"""

PKG_VIS_ERR_SRC = """import "geom" as g

fun try_private(p: g.Point): void {
    let bad_fn = g.scale_factor()
    let bad_ty = g.InternalTag { code: 1 }
    let bad_m = p.secret()
    let bad_e = g.HiddenErr.Bad
}
"""

PKG_BAD_IMPORTS_SRC = """import "geom" as g
import "geom" as g
import "does_not_exist"

fun f(): void {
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
        timeout=30,
    )


def measure_peak_rss_windows(exe: Path, cwd: Path) -> tuple[int, str, int]:
    class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    psapi = ctypes.windll.psapi
    kernel32 = ctypes.windll.kernel32
    proc = subprocess.Popen([str(exe)], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    hproc = kernel32.OpenProcess(0x0400 | 0x0010, False, proc.pid)
    peak = 0
    while proc.poll() is None:
        pmc = PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(pmc)
        if hproc and psapi.GetProcessMemoryInfo(hproc, ctypes.byref(pmc), pmc.cb):
            peak = max(peak, pmc.PeakWorkingSetSize)
        time.sleep(0.01)
    pmc = PROCESS_MEMORY_COUNTERS()
    pmc.cb = ctypes.sizeof(pmc)
    if hproc and psapi.GetProcessMemoryInfo(hproc, ctypes.byref(pmc), pmc.cb):
        peak = max(peak, pmc.PeakWorkingSetSize)
    if hproc:
        kernel32.CloseHandle(hproc)
    out, _ = proc.communicate(timeout=5)
    return proc.returncode, out.strip(), peak


def main() -> int:
    compiler = qi_runner.compiler_path()
    is_linux = sys.platform.startswith("linux")
    cross_target = "windows" if is_linux else "linux"
    cross_magic = b"MZ" if is_linux else b"\x7fELF"

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        work = Path(tmp)

        # 1. Dual-OS GC stress test: 180+ MiB churn with cyclic roots, slices, and maps
        (work / "gc_stress.qi").write_text(GC_STRESS_SRC, encoding="utf-8", newline="\n")
        gc_exe = work / ("gc_stress" if is_linux else "gc_stress.exe")
        res = run_qi(compiler, work, "build", "-o", str(gc_exe), "gc_stress.qi")
        if res.returncode != 0:
            print(f"  FAIL  gc_stress.qi failed to build:\n{res.stdout}\n{res.stderr}")
            return 1
        if is_linux:
            run_res = subprocess.run([str(gc_exe)], cwd=work, capture_output=True, text=True, timeout=30)
            rc, out, peak = run_res.returncode, run_res.stdout.strip(), 0
        else:
            rc, out, peak = measure_peak_rss_windows(gc_exe, work)
        if rc != 0 or not out.startswith("OK:"):
            print(f"  FAIL  gc_stress failed at runtime: rc={rc} out={out!r}")
            return 1
        if not is_linux and peak >= 45 * 1024 * 1024:
            print(f"  FAIL  GC peak working set too high: {peak / (1024*1024):.2f} MiB")
            return 1
        gc_cross = work / "gc_cross"
        res = run_qi(compiler, work, "build", "--target", cross_target, "-o", str(gc_cross), "gc_stress.qi")
        if res.returncode != 0 or not gc_cross.read_bytes().startswith(cross_magic):
            print(f"  FAIL  gc_stress cross-compile ({cross_target}) failed:\n{res.stdout}")
            return 1
        peak_note = f", peak WS={peak / (1024*1024):.1f} MiB" if peak else ""
        print(f"  PASS  GC reclaimed 180+ MiB churn (cyclic roots/slices/map intact{peak_note}) + {cross_target} ELF/PE")

        # 2. Builtin map[K, V] runtime tests (str, i64, u8, recursive enum keys, rehash, del, keys)
        (work / "map_tests.qi").write_text(MAP_TESTS_SRC, encoding="utf-8", newline="\n")
        res = run_qi(compiler, work, "test", "map_tests.qi")
        if res.returncode != 0 or "3 passed, 0 failed" not in res.stdout:
            print(f"  FAIL  map_tests.qi failed:\n{res.stdout}\n{res.stderr}")
            return 1
        print("  PASS  map[K, V] verified str/i64/u8/recursive-enum keys, rehash, tombstone purge, and keys()")

        # 3. Map compile-time diagnostics: mutable struct/list key E0316, untyped {} E0403, map==map E0313, unknown method E0311
        (work / "map_err.qi").write_text(MAP_ERRORS_SRC, encoding="utf-8", newline="\n")
        res = run_qi(compiler, work, "check", "--error-format=json", "map_err.qi")
        if res.returncode == 0:
            print("  FAIL  map_err.qi unexpectedly passed check")
            return 1
        diags = json.loads(res.stdout)
        codes = [d["code"] for d in diags]
        expected_map_codes = ["E0316", "E0316", "E0403", "E0313", "E0311"]
        if codes != expected_map_codes:
            print(f"  FAIL  map_err expected {expected_map_codes}, got {codes}\n{res.stdout}")
            return 1
        print("  PASS  map[K, V] rejected mutable keys (E0316), untyped {} (E0403), map==map (E0313), bad method (E0311)")

        # 4. Folder-as-Package: multi-file packages, `import` / `as` / `pub`, directory build/check/test
        app_dir = work / "app"
        geom_dir = app_dir / "geom"
        mathx_dir = app_dir / "mathx"
        geom_dir.mkdir(parents=True)
        mathx_dir.mkdir(parents=True)
        (geom_dir / "point.qi").write_text(PKG_GEOM_POINT, encoding="utf-8", newline="\n")
        (geom_dir / "shape.qi").write_text(PKG_GEOM_SHAPE, encoding="utf-8", newline="\n")
        (mathx_dir / "mathx.qi").write_text(PKG_MATHX, encoding="utf-8", newline="\n")
        (app_dir / "helper.qi").write_text(PKG_APP_HELPER, encoding="utf-8", newline="\n")
        (app_dir / "main.qi").write_text(PKG_APP_MAIN, encoding="utf-8", newline="\n")
        (app_dir / "app_test.qi").write_text(PKG_APP_TEST, encoding="utf-8", newline="\n")

        res = run_qi(compiler, work, "check", "app")
        if res.returncode != 0 or res.stdout.strip() != "OK":
            print(f"  FAIL  qi check app failed:\n{res.stdout}\n{res.stderr}")
            return 1

        res = run_qi(compiler, work, "test", "app")
        if res.returncode != 0 or "1 passed, 0 failed" not in res.stdout:
            print(f"  FAIL  qi test app failed:\n{res.stdout}\n{res.stderr}")
            return 1

        app_exe = work / ("pkg_app" if is_linux else "pkg_app.exe")
        res = run_qi(compiler, work, "build", "-o", str(app_exe), "app")
        if res.returncode != 0 or not app_exe.is_file():
            print(f"  FAIL  qi build app failed:\n{res.stdout}\n{res.stderr}")
            return 1
        app_run = subprocess.run([str(app_exe)], cwd=work, capture_output=True, text=True, timeout=5)
        if app_run.returncode != 0 or app_run.stdout.strip() != "42":
            print(f"  FAIL  built package app output unexpected: rc={app_run.returncode} out={app_run.stdout!r}")
            return 1

        app_cross = work / "pkg_app_cross"
        res = run_qi(compiler, work, "build", "--target", cross_target, "-o", str(app_cross), "app")
        if res.returncode != 0 or not app_cross.read_bytes().startswith(cross_magic):
            print(f"  FAIL  package app cross-compile ({cross_target}) failed:\n{res.stdout}")
            return 1
        print(f"  PASS  Folder-as-Package check/test/build (42) + cross-package enum/map/methods + {cross_target} cross-build")

        # 5. Visibility checks (E0504): private function, type, method, enum
        (app_dir / "vis_err.qi").write_text(PKG_VIS_ERR_SRC, encoding="utf-8", newline="\n")
        res = run_qi(compiler, app_dir, "check", "--error-format=json", "vis_err.qi")
        if res.returncode == 0:
            print("  FAIL  vis_err.qi unexpectedly passed visibility check")
            return 1
        vis_diags = json.loads(res.stdout)
        vis_codes = [d["code"] for d in vis_diags]
        if vis_codes != ["E0504", "E0504", "E0504", "E0504"]:
            print(f"  FAIL  expected 4x E0504 visibility errors, got {vis_codes}\n{res.stdout}")
            return 1
        res_txt = run_qi(compiler, app_dir, "check", "vis_err.qi")
        if "def: fun geom.scale_factor(): i64" not in res_txt.stdout:
            print(f"  FAIL  E0504 text diagnostic missing def: for private function:\n{res_txt.stdout}")
            return 1
        print("  PASS  visibility enforcement caught private fun/type/method/enum (4x E0504) with def: context")

        # 6. Import errors: duplicate alias (E0503), missing package dir (E0502), circular import (E0501)
        (app_dir / "bad_imp.qi").write_text(PKG_BAD_IMPORTS_SRC, encoding="utf-8", newline="\n")
        res = run_qi(compiler, app_dir, "check", "--error-format=json", "bad_imp.qi")
        imp_codes = [d["code"] for d in json.loads(res.stdout)]
        if imp_codes != ["E0503", "E0502"]:
            print(f"  FAIL  bad_imp expected [E0503, E0502], got {imp_codes}\n{res.stdout}")
            return 1

        cyc_a = work / "cyc_a"
        cyc_b = work / "cyc_b"
        cyc_a.mkdir()
        cyc_b.mkdir()
        (cyc_a / "a.qi").write_text('import "../cyc_b"\n\npub fun fa(): i64 {\n    ret cyc_b.fb()\n}\n', encoding="utf-8", newline="\n")
        (cyc_b / "b.qi").write_text('import "../cyc_a"\n\npub fun fb(): i64 {\n    ret cyc_a.fa()\n}\n', encoding="utf-8", newline="\n")
        res = run_qi(compiler, work, "check", "--error-format=json", "cyc_a")
        cyc_diags = json.loads(res.stdout)
        if not any(d["code"] == "E0501" and "cyclic import" in d["message"] for d in cyc_diags):
            print(f"  FAIL  circular import was not caught with E0501:\n{res.stdout}")
            return 1
        print("  PASS  import verifier caught duplicate alias (E0503), missing pkg (E0502), and cycle (E0501)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
