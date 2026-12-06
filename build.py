#!/usr/bin/env python3
"""Build Qi from its frozen bootstrap bridge (no verification).

The frozen Seed and Stage 1 are hash-checked and reused by default.
Stage 1 builds Gen 1; Gen 1 builds the published Stage 2 Gen 2 image.
Run verify.py separately to prove the Gen 2 == Gen 3 fixed point.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
IS_LINUX = sys.platform.startswith("linux")
EXE_EXT = "" if IS_LINUX else ".exe"
HOST_TARGET = "linux" if IS_LINUX else "windows"
SOURCE_FILES = (
    "qi.qi",
    "diag.qi",
    "fmt.qi",
    "lexer.qi",
    "decimal.qi",
    "parser.qi",
    "sema.qi",
    "codegen.qi",
    "asm.qi",
    "pe.qi",
    "elf.qi",
)


# Frozen Stage 1 source list is intentionally independent of evolving Stage 2.
STAGE1_SOURCES = tuple("stage1/" + p for p in SOURCE_FILES)
STAGE2_SOURCE_FILES = (
    "qi.qi",
    "diag.qi",
    "fmt.qi",
    "lexer.qi",
    "decimal.qi",
    "parser.qi",
    "sema_types.qi",
    "sema_builtins.qi",
    "sema_expr.qi",
    "sema.qi",
    "mono.qi",
    "codegen_core.qi",
    "codegen_expr.qi",
    "codegen.qi",
    "dce.qi",
    "lint.qi",
    "common.qi",
    "asm.qi",
    "pe.qi",
    "elf.qi",
)
STAGE2_SOURCES = tuple("src/" + p for p in STAGE2_SOURCE_FILES)


def validate_stage1_snapshot() -> None:
    lock_path = ROOT / 'stage1' / 'SNAPSHOT.json'
    manifest = json.loads(lock_path.read_text('utf8'))
    expected = manifest['files_sha256']
    actual_files = {p.relative_to(ROOT / 'stage1').as_posix()
                    for p in (ROOT / 'stage1').rglob('*')
                    if p.is_file() and p.name != 'SNAPSHOT.json'}
    if actual_files != set(expected):
        raise RuntimeError('Stage 1 snapshot file set changed; review it explicitly')
    for name, digest in expected.items():
        raw = (ROOT / 'stage1' / name).read_bytes()
        current = hashlib.sha256(raw.replace(bytes([13, 10]), bytes([10]))).hexdigest()
        if current != digest:
            raise RuntimeError(f'Frozen Stage 1 changed: {name}. Changes require a conscious new snapshot.')


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage1_cache_key() -> str:
    """Hash the *full* Stage 0 implementation and the locked Stage 1 tree."""
    digest = hashlib.sha256()
    for path in sorted((ROOT / 'stage0').rglob('*.py')):
        digest.update(path.relative_to(ROOT).as_posix().encode('utf8') + bytes([0]))
        digest.update(path.read_bytes())
    lock = ROOT / 'stage1' / 'SNAPSHOT.json'
    digest.update(lock.read_bytes())
    digest.update(sys.platform.encode('ascii'))
    digest.update(sys.version.encode('utf8'))
    digest.update(str(ROOT.resolve()).encode('utf8'))
    return digest.hexdigest()


def frozen_stage1_cached(seed: Path, stage1: Path, key: str) -> bool:
    marker = BUILD / 'cache' / 'frozen-stage1.json'
    try:
        meta = json.loads(marker.read_text('utf8'))
        return (meta.get('schema') == 1 and meta.get('key') == key
                and seed.is_file() and stage1.is_file()
                and meta['seed_sha256'] == sha256_file(seed)
                and meta['stage1_sha256'] == sha256_file(stage1))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def save_stage1_cache(seed: Path, stage1: Path, key: str) -> None:
    path = BUILD / 'cache' / 'frozen-stage1.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {'schema': 1, 'key': key, 'seed_sha256': sha256_file(seed),
           'stage1_sha256': sha256_file(stage1)}
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(doc, indent=2) + chr(10), encoding='utf8')
    tmp.replace(path)


def run(command: list[str]) -> None:
    subprocess.run(command, cwd=ROOT, check=True)


def build_seed(seed_exe: Path) -> float:
    seed_dir = seed_exe.parent
    seed_dir.mkdir(parents=True, exist_ok=True)
    if seed_exe.exists():
        seed_exe.unlink()
    start = time.perf_counter()
    run([
        sys.executable,
        str(ROOT / "stage0" / "qi.py"),
        "--main", STAGE1_SOURCES[0],
        "--out-dir", str(seed_dir),
        "-o", str(seed_exe),
        *STAGE1_SOURCES,
    ])
    elapsed = time.perf_counter() - start
    if not seed_exe.is_file():
        raise RuntimeError(f"stage0 did not produce {seed_exe}")
    return elapsed


def compile_self(compiler: Path, output: Path, sources: tuple[str, ...]) -> float:
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        output.unlink()
    start = time.perf_counter()
    run([str(compiler), "-o", str(output), *sources])
    elapsed = time.perf_counter() - start
    if not output.is_file():
        raise RuntimeError(f"compiler did not produce {output}")
    return elapsed


def bootstrap(clean: bool = False, reuse_stage1: bool = True) -> Path:
    start_total = time.perf_counter()
    # A failed new build must never leave an old success metrics artifact.
    old_report = BUILD / 'metrics' / 'bootstrap.json'
    if old_report.is_file():
        old_report.unlink()
    validate_stage1_snapshot()
    if clean and BUILD.exists():
        shutil.rmtree(BUILD)

    seed = BUILD / "seed" / f"qi-seed{EXE_EXT}"
    stage1 = BUILD / "stage1" / f"qi{EXE_EXT}"
    gen1 = BUILD / "gen1" / f"qi{EXE_EXT}"
    gen2 = BUILD / "gen2" / f"qi{EXE_EXT}"
    gen3 = BUILD / "gen3" / f"qi{EXE_EXT}"
    final = BUILD / f"qi{EXE_EXT}"

    total_phases = 4
    key = stage1_cache_key()
    cached = reuse_stage1 and not clean and frozen_stage1_cached(seed, stage1, key)
    if cached:
        t_seed = None
        t_stage1 = None
        print(f'=== [1-2/{total_phases}] Reusing verified frozen Stage 1 binaries (hash-checked) ===', flush=True)
        print(f"seed sha256={sha256_file(seed)}; stage1 sha256={sha256_file(stage1)}", flush=True)
    else:
        print(f"=== [1/{total_phases}] Stage-0 (Python) -> frozen stage1 seed ===", flush=True)
        t_seed = build_seed(seed)
        print(f"seed: {seed.stat().st_size} bytes sha256={sha256_file(seed)} ({t_seed:.3f}s)", flush=True)

        print(f"=== [2/{total_phases}] Seed -> frozen Stage 1 compiler ===", flush=True)
        t_stage1 = compile_self(seed, stage1, STAGE1_SOURCES)
        print(f"stage1: {stage1.stat().st_size} bytes sha256={sha256_file(stage1)} ({t_stage1:.3f} s)", flush=True)

    print(f"=== [3/{total_phases}] Stage 1 -> evolving Stage 2 (generation 1) ===", flush=True)
    t_gen1 = compile_self(stage1, gen1, STAGE2_SOURCES)
    h1 = sha256_file(gen1)
    print(f"gen1: {gen1.stat().st_size} bytes  sha256={h1}  ({t_gen1:.3f} s)\n", flush=True)

    # Gen 1 was built by the frozen bridge, not the evolving backend.
    # Publish Gen 2, built by the current compiler; verify Gen 3 separately.
    if gen3.exists():
        gen3.unlink()
    print(f"=== [4/{total_phases}] Gen 1 -> Stage 2 Gen 2 ===", flush=True)
    t_gen2 = compile_self(gen1, gen2, STAGE2_SOURCES)
    print(f"gen2: {gen2.stat().st_size} bytes sha256={sha256_file(gen2)} ({t_gen2:.3f}s)", flush=True)
    shutil.copy2(gen2, final)
    save_stage1_cache(seed, stage1, key)
    stages = [
        ('seed', seed, t_seed),
        ('stage1', stage1, t_stage1),
        ('stage2_gen1', gen1, t_gen1),
        ('stage2_gen2', gen2, t_gen2),
        ('stage2_final', final, 0.0),
    ]
    report = {
        'schema': 3,
        'measured_at_utc': datetime.now(timezone.utc).isoformat(),
        'platform': sys.platform,
        'unit_time': 'seconds_wall',
        'unit_size': 'bytes',
        'fixed_point': None,
        'phase_count': 4,
        'mode': 'reused_frozen_stage1' if cached else 'cold',
        'reused_stage1': cached,
        'total_seconds': round(time.perf_counter() - start_total, 6),
        'stages': {
            name: {
                'binary': str(path.relative_to(ROOT)).replace(chr(92), '/'),
                'seconds': round(seconds, 6) if seconds is not None else None,
                'cached': name in ('seed', 'stage1') and cached,
                'bytes': path.stat().st_size,
                'sha256': sha256_file(path),
            } for name, path, seconds in stages
        },
    }
    output = BUILD / 'metrics' / 'bootstrap.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    # A failed compile never publishes a successful build report.
    staging = output.with_suffix('.tmp')
    staging.write_text(json.dumps(report, ensure_ascii=False, indent=2) + chr(10), encoding='utf8')
    staging.replace(output)
    print(f"OK: Qi built (run verify.py for fixed-point check) -> {final.relative_to(ROOT)}", flush=True)
    print(f"BOOTSTRAP METRICS: {report['total_seconds']:.3f}s; Stage2={final.stat().st_size} bytes; {output.relative_to(ROOT)}", flush=True)
    return final


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clean", action="store_true", help="Remove build/ before bootstrapping")
    parser.add_argument("--cold", "--no-reuse-stage1", dest="reuse_stage1", action="store_false",
                        help="Rebuild the frozen Seed and Stage 1 instead of reusing the verified cache")
    parser.add_argument("--reuse-stage1", dest="reuse_stage1", action="store_true", help=argparse.SUPPRESS)
    parser.set_defaults(reuse_stage1=True)
    args = parser.parse_args()
    bootstrap(clean=args.clean, reuse_stage1=args.reuse_stage1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
