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
        result = subprocess.run([sys.executable,"verify.py","--cold"],cwd=dest,env=env,capture_output=True,text=True,timeout=300)
        assert result.returncode == 0, (result.stdout,result.stderr)
        report = json.loads((dest/"build/metrics/bootstrap.json").read_text("utf8"))
        assert report["fixed_point"] and report["mode"] == "cold"
        assert len({s["sha256"] for s in report["stages"].values()}) == 1
        print(result.stdout)
    print("PASS source-only bootstrap: no old stages, Git, PATH tools or prebuilt compiler")

if __name__ == "__main__": main()
