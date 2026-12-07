"""Check live-seed bootstrap report and cache integrity."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]

def main():
    data = json.loads((ROOT / "build/metrics/bootstrap.json").read_text("utf8"))
    assert data["schema"] == 4 and data["fixed_point"] in (None, True)
    assert data["phase_count"] == (3 if data["fixed_point"] else 2)
    assert data["mode"] in ("cold", "reused_live_seed")
    assert data["frozen_stages"] == data["bridge_commits"] == []
    stages = data["stages"]
    expected = {"stage2_gen1", "stage2_gen2", "stage2_final"}
    if data["fixed_point"]: expected.add("stage2_gen3")
    assert set(stages) == expected
    for name, stage in stages.items():
        raw = (ROOT / stage["binary"]).read_bytes()
        assert len(raw) == stage["bytes"] > 0
        assert hashlib.sha256(raw).hexdigest() == stage["sha256"]
    assert len({stage["sha256"] for stage in stages.values()}) == 1
    assert stages["stage2_gen1"]["cached"] == (data["mode"] == "reused_live_seed")
    sys.path.insert(0, str(ROOT))
    from build import cached_seed, seed_key
    key = seed_key()
    seed = ROOT / stages["stage2_gen1"]["binary"]
    assert cached_seed(seed, key)
    assert not cached_seed(seed, key+"changed")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as td:
        modified=Path(td)/"seed"
        shutil.copyfile(seed,modified)
        with modified.open("ab") as out: out.write(b"X")
        assert not cached_seed(modified,key)
    print("PASS live seed: byte-identical stages, validated metrics and cache")

if __name__ == "__main__": main()
