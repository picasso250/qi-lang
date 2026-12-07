#!/usr/bin/env python3
"""Experimental ordinary Qi fs/os packages, cross-target build and native smoke."""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qi_runner import compiler_path

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(__file__).with_name("smoke.qi")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stress', action='store_true', help='run full Base64/JSON randomized differential counts')
    args = parser.parse_args()
    compiler = compiler_path()
    host = "linux" if sys.platform.startswith("linux") else "windows"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        for target in ("windows", "linux"):
            binary = Path(directory) / (f"stdlib-{target}.exe" if target == "windows" else f"stdlib-{target}")
            proc = subprocess.run([str(compiler), "build", "--target", target, "-o", str(binary), str(SRC)],
                                  cwd=ROOT, capture_output=True, text=True, timeout=60)
            assert proc.returncode == 0 and binary.is_file(), proc.stdout + proc.stderr
            data = binary.read_bytes()
            assert data[:2] == (b"MZ" if target == "windows" else b"\x7fE"), target
            if target == host:
                run = subprocess.run([str(binary)], cwd=ROOT, capture_output=True, timeout=30)
                assert run.returncode == 0, (run.returncode, run.stdout, run.stderr)
                assert run.stdout == b"QI_STDLIB_PROTOTYPE_OK\n", run.stdout
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        for target in ('windows', 'linux'):
            binary = Path(directory) / ('io-stream.exe' if target == 'windows' else 'io-stream')
            proc = subprocess.run([str(compiler), 'build', '--target', target, '-o', str(binary), str(SRC.with_name('io_stream.qi'))], cwd=ROOT, capture_output=True, timeout=60)
            assert proc.returncode == 0, (target, proc.stdout, proc.stderr)
            if target == host:
                run = subprocess.run([str(binary)], cwd=ROOT, capture_output=True, timeout=30)
                assert run.returncode == 0 and run.stdout.strip() == b'QI_IO_STREAM_OK', (run.returncode, run.stdout, run.stderr)
        print('PASS io: closure adapters, short reads/writes, bounds, errors, memory/file/TCP streams')
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        for target in ('windows', 'linux'):
            binary = Path(directory) / ('fs-incremental.exe' if target == 'windows' else 'fs-incremental')
            proc = subprocess.run([str(compiler), 'build', '--target', target, '-o', str(binary), str(SRC.with_name('fs_incremental.qi'))],
                                  cwd=ROOT, capture_output=True, text=True, timeout=60)
            assert proc.returncode == 0, (target, proc.stdout, proc.stderr)
            if target == host:
                run = subprocess.run([str(binary)], cwd=ROOT, capture_output=True, timeout=30)
                assert run.returncode == 0 and run.stdout == b'QI_FS_INCREMENTAL_OK\n', (run.returncode, run.stdout, run.stderr)
        print('PASS fs incremental: stat/append/read_all/rename, UTF-8 path, EOF, errors, replacement')
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        for target in ('windows', 'linux'):
            binary = Path(directory) / ('file-handle.exe' if target == 'windows' else 'file-handle')
            proc = subprocess.run([str(compiler), 'build', '--target', target, '-o', str(binary), str(SRC.with_name('file_handle.qi'))],
                                  cwd=ROOT, capture_output=True, text=True, timeout=60)
            assert proc.returncode == 0, (target, proc.stdout, proc.stderr)
            if target == host:
                run = subprocess.run([str(binary)], cwd=ROOT, capture_output=True, timeout=30)
                assert run.returncode == 0 and run.stdout == b'QI_FS_FILE_OK\n', (run.returncode, run.stdout, run.stderr)
        print('PASS fs.File: modes, cursor, EOF, sync, truncate, aliases, explicit close, GC and borrowed io adapters')
    strings_time = subprocess.run([sys.executable, str(SRC.with_name('strings_time_run.py'))], cwd=ROOT, capture_output=True, text=True, timeout=180)
    assert strings_time.returncode == 0, (strings_time.stdout, strings_time.stderr)
    print(strings_time.stdout.strip())
    binary_suite = subprocess.run([sys.executable, str(SRC.with_name('binary_run.py'))],
                                  cwd=ROOT, capture_output=True, text=True, timeout=180)
    assert binary_suite.returncode == 0, (binary_suite.stdout, binary_suite.stderr)
    print(binary_suite.stdout.strip())
    ffi_utf16 = subprocess.run([sys.executable, str(SRC.with_name('ffi_utf16_run.py'))],
                               cwd=ROOT, capture_output=True, text=True, timeout=180)
    assert ffi_utf16.returncode == 0, (ffi_utf16.stdout, ffi_utf16.stderr)
    print(ffi_utf16.stdout.strip())
    crc_suite = subprocess.run([sys.executable, str(SRC.with_name('crc32_run.py'))],
                               cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert crc_suite.returncode == 0, (crc_suite.stdout, crc_suite.stderr)
    print(crc_suite.stdout.strip())
    flate_suite = subprocess.run([sys.executable, str(SRC.with_name('flate_run.py'))],
                                 cwd=ROOT, capture_output=True, text=True, timeout=240)
    assert flate_suite.returncode == 0, (flate_suite.stdout, flate_suite.stderr)
    print(flate_suite.stdout.strip())
    gzip_suite = subprocess.run([sys.executable, str(SRC.with_name('gzip_run.py'))],
                                cwd=ROOT, capture_output=True, text=True, timeout=240)
    assert gzip_suite.returncode == 0, (gzip_suite.stdout, gzip_suite.stderr)
    print(gzip_suite.stdout.strip())
    zip_suite = subprocess.run([sys.executable, str(SRC.with_name('zip_run.py'))],
                               cwd=ROOT, capture_output=True, text=True, timeout=240)
    assert zip_suite.returncode == 0, (zip_suite.stdout, zip_suite.stderr)
    print(zip_suite.stdout.strip())
    tar_suite = subprocess.run([sys.executable, str(SRC.with_name('tar_run.py'))],
                               cwd=ROOT, capture_output=True, text=True, timeout=240)
    assert tar_suite.returncode == 0, (tar_suite.stdout, tar_suite.stderr)
    print(tar_suite.stdout.strip())
    path_suite = subprocess.run([sys.executable, str(SRC.with_name('path_run.py'))],
                                cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert path_suite.returncode == 0, (path_suite.stdout, path_suite.stderr)
    print(path_suite.stdout.strip())
    kv_suite = subprocess.run([sys.executable, str(ROOT / "tests/kv/run.py")],
                              cwd=ROOT, capture_output=True, text=True, timeout=240)
    assert kv_suite.returncode == 0, (kv_suite.stdout, kv_suite.stderr)
    print(kv_suite.stdout.strip())
    checked = subprocess.run([sys.executable, str(Path(__file__).with_name('checked_run.py'))],
                             cwd=ROOT, capture_output=True, text=True, timeout=90)
    assert checked.returncode == 0, (checked.stdout, checked.stderr)
    print(checked.stdout.strip())
    os_suite = subprocess.run([sys.executable, str(Path(__file__).with_name('os_run.py'))],
                              cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert os_suite.returncode == 0, (os_suite.stdout, os_suite.stderr)
    print(os_suite.stdout.strip())
    gc_suite = subprocess.run([sys.executable, str(Path(__file__).with_name('gc_run.py'))],
                              cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert gc_suite.returncode == 0, (gc_suite.stdout, gc_suite.stderr)
    print(gc_suite.stdout.strip())
    flag = subprocess.run([sys.executable, str(Path(__file__).with_name('flag_run.py'))],
                          cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert flag.returncode == 0, (flag.stdout, flag.stderr)
    print(flag.stdout.strip())
    csv = subprocess.run([sys.executable, str(Path(__file__).with_name('csv_run.py'))],
                         cwd=ROOT, capture_output=True, text=True, timeout=180)
    assert csv.returncode == 0, (csv.stdout, csv.stderr)
    print(csv.stdout.strip())
    base64 = subprocess.run([sys.executable, str(Path(__file__).with_name('base64_run.py')),
                              *(['--stress'] if args.stress else [])],
                            cwd=ROOT, capture_output=True, text=True, timeout=240)
    assert base64.returncode == 0, (base64.stdout, base64.stderr)
    print(base64.stdout.strip())
    json_suite = subprocess.run([sys.executable, str(Path(__file__).with_name('json_run.py')),
                              *(['--stress'] if args.stress else [])],
                                cwd=ROOT, capture_output=True, text=True, timeout=600)
    assert json_suite.returncode == 0, (json_suite.stdout, json_suite.stderr)
    print(json_suite.stdout.strip())
    print("PASS stdlib prototype: ordinary packages; Windows/Linux images; "
          "native fs/os/flag/csv/base64/json semantics")


if __name__ == "__main__":
    main()
