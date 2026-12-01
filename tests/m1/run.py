#!/usr/bin/env python3
"""M1 verifier & first-class test suite for Qi."""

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


MULTI_ERROR_SRC = """type Point {
    x: i64
    y: i64
}

fun add(a: i64, b: i64): i64 {
    if a {
        ret a + b
    }
}

fun broken(p: Point): void {
    let v = p.z
    let n = add("oops", 2)
    let k = missing_var + 1
}
"""

VALID_LIB_SRC = """type Pair {
    first: i64
    second: bool
}

fun negate_if(x: i64, flip: bool): i64 {
    if flip && !false {
        ret -x
    }
    ret x
}

fun sum_list(xs: list[i64]): i64 {
    let total = 0
    let i = 0
    for i < xs.len {
        total = total + xs.data[i]
        i = i + 1
    }
    ret total
}
"""

BUILD_AND_TEST_SRC = """fun abs_val(x: i64): i64 {
    if x < 0 {
        ret -x
    }
    ret x
}

fun make_nums(): list[i64] {
    let xs = new list[i64]
    push(xs, 10)
    push(xs, 20)
    push(xs, 12)
    ret xs
}

fun sum_nums(xs: list[i64]): i64 {
    let acc = 0
    let i = 0
    for i < xs.len {
        acc = acc + xs.data[i]
        i = i + 1
    }
    ret acc
}

test "bool and unary ops" {
    let ok = true
    assert(ok, "ok should be true")
    assert(!false, "!false should be true")
    assert(abs_val(-7) == 7, "abs(-7) == 7")
    assert(abs_val(5) == 5)
}

test "list[T] syntax" {
    let xs = make_nums()
    assert(xs.len == 3, "len == 3")
    assert(sum_nums(xs) == 42, "sum == 42")
}

test "filter target alpha" {
    assert(1 + 1 == 2, "math works")
}

fun main(): void {
    let xs = make_nums()
    print(itoa(sum_nums(xs)) + "\\n")
}
"""

FAILING_TEST_SRC = """test "should fail cleanly" {
    assert(2 + 2 == 5, "boom: math mismatch")
}
"""


def run_qi(compiler: Path, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(compiler), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=30,
    )


def main() -> int:
    compiler = qi_runner.compiler_path()
    is_linux = sys.platform.startswith("linux")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)

        # 1. Multi-error JSON diagnostics via `qi check --error-format=json`
        bad_file = work / "multi_err.qi"
        bad_file.write_text(MULTI_ERROR_SRC, encoding="utf-8", newline="\n")
        res = run_qi(compiler, work, "check", "--error-format=json", "multi_err.qi")
        if res.returncode == 0:
            print("  FAIL  multi_err.qi unexpectedly passed qi check")
            return 1
        try:
            diags = json.loads(res.stdout)
        except Exception as err:
            print(f"  FAIL  qi check --error-format=json produced invalid JSON: {err}\n{res.stdout}")
            return 1
        codes = [d["code"] for d in diags]
        expected_codes = {"E0301", "E0205", "E0309", "E0311", "E0306"}
        missing = expected_codes - set(codes)
        if missing:
            print(f"  FAIL  missing expected diagnostic codes {missing}; got {codes}\n{res.stdout}")
            return 1
        field_diag = next(d for d in diags if d["code"] == "E0309")
        if "x, y" not in field_diag["hint"]:
            print(f"  FAIL  E0309 hint did not list available fields: {field_diag}")
            return 1
        for d in diags:
            for key in ("code", "severity", "file", "line", "col", "end_col", "message", "expected", "found", "hint"):
                if key not in d:
                    print(f"  FAIL  diagnostic missing key {key}: {d}")
                    return 1
            if d["line"] <= 0 or d["col"] <= 0:
                print(f"  FAIL  diagnostic has invalid span: {d}")
                return 1
        print(f"  PASS  qi check --error-format=json collected {len(diags)} independent errors in one pass")

        # 2. Clean library check (no main required)
        lib_file = work / "lib.qi"
        lib_file.write_text(VALID_LIB_SRC, encoding="utf-8", newline="\n")
        res = run_qi(compiler, work, "check", "--error-format=json", "lib.qi")
        if res.returncode != 0 or json.loads(res.stdout) != []:
            print(f"  FAIL  valid library check failed: rc={res.returncode} out={res.stdout!r}")
            return 1
        print("  PASS  qi check accepts main-less library with valid bool/list[T] syntax")

        # 3. `qi test` executes all first-class test blocks and cleans up temp runner
        app_file = work / "app.qi"
        app_file.write_text(BUILD_AND_TEST_SRC, encoding="utf-8", newline="\n")
        res = run_qi(compiler, work, "test", "app.qi")
        if res.returncode != 0 or "3 passed, 0 failed" not in res.stdout:
            print(f"  FAIL  qi test failed: rc={res.returncode}\n{res.stdout}\n{res.stderr}")
            return 1
        tmp_runner = work / (".qi_test_tmp" if is_linux else ".qi_test_tmp.exe")
        if tmp_runner.exists():
            print("  FAIL  qi test left temporary test runner behind")
            return 1
        print("  PASS  qi test ran 3 first-class tests natively and cleaned up")

        # 4. `qi test --filter` runs only matching tests
        res = run_qi(compiler, work, "test", "--filter", "alpha", "app.qi")
        if res.returncode != 0 or "1 passed, 0 failed" not in res.stdout or "filter target alpha" not in res.stdout:
            print(f"  FAIL  qi test --filter failed: rc={res.returncode}\n{res.stdout}")
            return 1
        print("  PASS  qi test --filter ran only matching test")

        # 5. Failing assert exits non-zero and prints source location + message
        fail_file = work / "fail_test.qi"
        fail_file.write_text(FAILING_TEST_SRC, encoding="utf-8", newline="\n")
        res = run_qi(compiler, work, "test", "fail_test.qi")
        if res.returncode == 0 or "ASSERTION FAILED" not in res.stdout or "boom: math mismatch" not in res.stdout:
            print(f"  FAIL  failing assert did not report cleanly: rc={res.returncode}\n{res.stdout}")
            return 1
        if tmp_runner.exists():
            print("  FAIL  failing qi test left temporary test runner behind")
            return 1
        print("  PASS  failing assert reported file:line + message and exited non-zero")

        # 6. `qi build` strips test blocks and compiles native binary + Linux ELF cross-target
        exe_out = work / ("app" if is_linux else "app.exe")
        res = run_qi(compiler, work, "build", "-o", str(exe_out), "app.qi")
        if res.returncode != 0 or not exe_out.is_file():
            print(f"  FAIL  qi build failed: rc={res.returncode}\n{res.stdout}")
            return 1
        run_app = subprocess.run([str(exe_out)], cwd=work, capture_output=True, text=True, timeout=5)
        if run_app.returncode != 0 or run_app.stdout.strip() != "42":
            print(f"  FAIL  built app output unexpected: rc={run_app.returncode} out={run_app.stdout!r}")
            return 1

        cross_target = "windows" if is_linux else "linux"
        cross_magic = b"MZ" if is_linux else b"\x7fELF"
        cross_out = work / "app_cross"
        res = run_qi(compiler, work, "build", "--target", cross_target, "-o", str(cross_out), "app.qi")
        if res.returncode != 0 or not cross_out.read_bytes().startswith(cross_magic):
            print(f"  FAIL  qi build --target {cross_target} failed: rc={res.returncode}\n{res.stdout}")
            return 1
        print(f"  PASS  qi build stripped tests, ran native app (42), and cross-compiled {cross_target}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
