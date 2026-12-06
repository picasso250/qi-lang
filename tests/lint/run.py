"""Native advisory clone lint; strict check behavior unchanged."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qi_runner import compiler_path
ROOT = Path(__file__).resolve().parents[2]
COMPILER = compiler_path()


def run(*args):
    return subprocess.run([str(COMPILER), *map(str,args)], cwd=ROOT, capture_output=True, text=True, encoding="utf8", timeout=30)


with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    source = root / "main.qi"
    source.write_text('''fun original(x: i64): i64 {
    let n = x * 2
    ret n + x
}
fun renamed(a: i64): i64 {
    # Identical structure despite renamed bindings and comment.
    let z = a * 2
    ret z + a
}
fun distinct(a: i64): i64 {
    let z = a * 3
    ret z + a
}
fun different_binding(a: i64): i64 {
    let z = a * 2
    ret z + z
}
fun different_type(a: f64): f64 {
    let z = a * 2.0
    ret z + a
}
fun constant_a(): i64 { ret 1 }
fun constant_b(): i64 { ret 1 }
fun callee_a(x: i64): i64 { ret x + 1 }
fun callee_b(x: i64): i64 { ret x + 2 }
fun call_a(x: i64): i64 {
    let y = callee_a(x)
    ret y * 2
}
fun call_b(x: i64): i64 {
    let y = callee_b(x)
    ret y * 2
}
fun contract_a(x: i64): i64 pre x > 0 {
    let y = x + 3
    ret y * 2
}
fun contract_b(x: i64): i64 pre x >= 0 {
    let y = x + 3
    ret y * 2
}
fun main(): void {}
''', encoding="utf8")
    for target in ("windows", "linux"):
        r = run("lint", "--target", target, "--error-format=json", source)
        assert r.returncode == 0, (r.stdout,r.stderr)
        warnings = json.loads(r.stdout)
        assert len(warnings) == 1, warnings
        assert warnings[0]["code"] == "W1001" and warnings[0]["severity"] == "warning", warnings
        assert "renamed" in warnings[0]["message"] and "original" in warnings[0]["message"], warnings
        assert run("lint", "--target", target, "--error-format=json", source).stdout == r.stdout
        check = run("check", "--target", target, "--error-format=json", source)
        assert check.returncode == 0 and json.loads(check.stdout) == [], check.stdout
    result = run("lint", source)
    assert result.returncode == 0 and "warning[W1001]" in result.stdout, result.stdout
    source.write_text("fun broken(): i64 { ret missing }\n", encoding="utf8")
    result = run("lint", "--error-format=json", source)
    assert result.returncode != 0 and any(x["severity"] == "error" for x in json.loads(result.stdout)), result.stdout
    source.write_text("fun unique(): i64 { ret 42 }\n", encoding="utf8")
    result = run("lint", source)
    assert result.returncode == 0 and result.stdout.strip() == "OK", result.stdout
print("PASS lint: alpha-equivalent bodies, distinct literals/types/bindings/callees/contracts, small wrappers skipped, advisory JSON/text, strict errors, both targets")
