"""Rebuild with only source and Python: no Git, previous Qi, snapshots or PATH tools."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]

def main():
    with tempfile.TemporaryDirectory(prefix="qi-live-seed-", ignore_cleanup_errors=True) as td:
        dest = Path(td)
        for name in ("bootstrap","src","runtime","std","lib"):
            shutil.copytree(ROOT/name,dest/name,ignore=shutil.ignore_patterns("__pycache__","*.pyc","*.exe"))
        for name in ("build.py","verify.py"):
            shutil.copyfile(ROOT/name,dest/name)
        assert not any((dest/name).exists() for name in (".git","stage0","stage1","bridges","build"))
        env = dict(os.environ, PATH="")
        def run(*args):
            result = subprocess.run([sys.executable,*args],cwd=dest,env=env,capture_output=True,text=True,timeout=300)
            assert result.returncode == 0, (result.stdout,result.stderr)
            print(result.stdout)
            return json.loads((dest/"build/metrics/bootstrap.json").read_text("utf8"))
        report = run("verify.py","--cold")
        assert report["fixed_point"] and report["mode"] == "cold"
        assert len({s["sha256"] for s in report["stages"].values()}) == 1
        original = report["stages"]["stage2_final"]["sha256"]
        # Edit a string that is embedded in the native executable.
        source = dest/"src/qi.qi"
        old = source.read_text("utf8")
        marker = 'doc expects exactly one .qi file'
        assert old.count(marker) == 1
        source.write_text(old.replace(marker, 'doc requires exactly one .qi file'),encoding="utf8")
        warm = run("verify.py")
        assert warm["mode"] == "native" and warm["fixed_point"]
        changed = warm["stages"]["stage2_final"]["sha256"]
        assert changed != original
        cold = run("verify.py","--cold")
        assert cold["mode"] == "cold" and cold["stages"]["stage2_final"]["sha256"] == changed
        print("PASS edited source: native warm build equals independent cold build")
    print("PASS source-only bootstrap: no old stages, Git, PATH tools or prebuilt compiler")

if __name__ == "__main__": main()
