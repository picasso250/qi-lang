"""Immutable source-only bootstrap snapshots, ordered oldest to newest."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import zipfile


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_name(name: str) -> None:
    # Portable, relative source names only; reject aliases and traversal.
    p = PurePosixPath(name)
    if (not re.fullmatch(r"[A-Za-z0-9_./-]+", name)
            or p.is_absolute() or p.as_posix() != name
            or any(part in (".", "..") or part.endswith(".")
                   for part in name.split("/"))
            or not name.endswith((".qi", ".asm"))):
        raise RuntimeError(f"Invalid bridge source name: {name}")


def read_snapshot(directory: Path, entry: dict) -> dict[str, bytes]:
    name = entry["archive"]
    if not re.fullmatch(r"[0-9a-f]{7,40}\.zip", name):
        raise RuntimeError("Invalid bridge archive name")
    if not re.fullmatch(r"[0-9a-f]{40}", entry["commit"]):
        raise RuntimeError("Invalid bridge source commit")
    if not entry["commit"].startswith(name[:-4]):
        raise RuntimeError("Bridge name/commit mismatch")
    raw = (directory / name).read_bytes()
    if sha(raw) != entry["archive_sha256"]:
        raise RuntimeError(f"Frozen bridge archive changed: {name}")
    expected = entry["files"]
    for path in expected:
        validate_name(path)
    if len({p.lower() for p in expected}) != len(expected):
        raise RuntimeError("Case-colliding bridge paths")
    sources = entry["sources"]
    if (not sources or len(set(sources)) != len(sources)
            or any(p not in expected or not p.startswith("src/")
                   or not p.endswith(".qi") for p in sources)):
        raise RuntimeError("Invalid bridge compiler source list")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        if len(infos) != len(expected) or {i.filename for i in infos} != set(expected):
            raise RuntimeError("Bridge archive file set differs from lock")
        files = {}
        for i in infos:
            if i.is_dir() or (i.external_attr >> 16) & 0o170000 == 0o120000:
                raise RuntimeError("Bridge contains a non-regular source")
            data = z.read(i)
            if sha(data) != expected[i.filename]:
                raise RuntimeError(f"Frozen bridge source changed: {i.filename}")
            files[i.filename] = data
    return files


def load_chain(directory: Path) -> list[dict]:
    lock = json.loads((directory / "LOCK.json").read_text("utf8"))
    if lock["schema"] != 1:
        raise RuntimeError("Unsupported bridge lock schema")
    chain = lock["snapshots"]
    names = [entry["archive"] for entry in chain]
    if len(names) != len(set(names)):
        raise RuntimeError("Duplicate bridge snapshot")
    if {p.name for p in directory.glob("*.zip")} != set(names):
        raise RuntimeError("Bridge archive set differs from lock")
    for entry in chain:
        read_snapshot(directory, entry)
    return chain


def extract_snapshot(directory: Path, entry: dict, destination: Path) -> tuple[str, ...]:
    files = read_snapshot(directory, entry)
    # Never reuse writable extracted sources on a cold build.
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    for name, data in files.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return tuple((destination / p).as_posix() for p in entry["sources"])
