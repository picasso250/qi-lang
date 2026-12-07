"""Independent source-only cold build, then reject a corrupted warm-cache input."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from bridge import load_chain, read_snapshot, extract_snapshot


def rejected(action, message):
    try:
        action()
    except RuntimeError as exc:
        assert message in str(exc), str(exc)
    else:
        raise AssertionError("accepted invalid bridge: " + message)


def main():
    # Deliberately no .git, no live build outputs and no PATH tools.
    with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="bridge-test-",
                                     ignore_cleanup_errors=True) as folder:
        dest = Path(folder)
        for name in ("stage0", "stage1", "src", "runtime", "std", "lib", "bridges"):
            shutil.copytree(ROOT / name, dest / name,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.exe"))
        for name in ("build.py", "bridge.py", "verify.py"):
            shutil.copyfile(ROOT / name, dest / name)
        assert not (dest / ".git").exists()
        env = os.environ.copy()
        env["PATH"] = ""
        def run(*args):
            return subprocess.run([sys.executable, *args], cwd=dest, env=env,
                                  capture_output=True, text=True, timeout=120)
        r = run("verify.py", "--cold")
        assert r.returncode == 0, (r.stdout, r.stderr)
        record = dest / "build/metrics/bootstrap.json"
        report = json.loads(record.read_text("utf8"))
        assert report["fixed_point"] and report["mode"] == "cold"
        directory = dest / "bridges"
        entry = load_chain(directory)[-1]
        archive = directory / entry["archive"]
        raw = archive.read_bytes()
        archive.write_bytes(raw + b"X")
        r = run("build.py")
        assert r.returncode != 0 and "Frozen bridge archive changed" in r.stderr, r.stderr
        assert not record.exists()
        archive.write_bytes(raw)
        bad = copy.deepcopy(entry)
        bad["files"][bad["sources"][0]] = "0" * 64
        rejected(lambda: read_snapshot(directory, bad), "Frozen bridge source changed")
        bad = copy.deepcopy(entry)
        bad["sources"].append("../outside.qi")
        rejected(lambda: read_snapshot(directory, bad), "Invalid bridge compiler source list")
        dest_source = dest / "extraction"
        extract_snapshot(directory, entry, dest_source)
        stale = dest_source / "src/stale.qi"
        stale.write_bytes(b"")
        extract_snapshot(directory, entry, dest_source)
        assert not stale.exists()
    print("PASS rolling bridge: source-only cold fixed point without Git/PATH, corrupt warm cache input, member hashes, paths and clean extraction")


if __name__ == "__main__":
    main()
