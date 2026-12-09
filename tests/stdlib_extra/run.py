"""Public API end-to-end tests in an isolated temporary working directory."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
QI = ROOT / "build" / ("qi.exe" if sys.platform == "win32" else "qi")
with tempfile.TemporaryDirectory(prefix="qi-stdlib-extra-") as tmp:
    work = Path(tmp)
    for name, count in [("fs", 5), ("hex", 2)]:
        src = Path(__file__).with_name(name + "_test.qi")
        p = subprocess.run([str(QI), "test", str(src)], cwd=work, capture_output=True, text=True, encoding="utf8", timeout=60)
        assert p.returncode == 0 and f"{count} passed, 0 failed" in p.stdout, (p.stdout, p.stderr)
        print(p.stdout)
        for target in ("windows", "linux"):
            p = subprocess.run([str(QI), "test", "--target", target, "--emit-only", "-o", str(work / ("test-" + target)), str(src)], cwd=work, capture_output=True, text=True, encoding="utf8", timeout=60)
            assert p.returncode == 0, (p.stdout, p.stderr)
    print("PASS std/fs and std/encoding/hex public APIs, both target builds")
