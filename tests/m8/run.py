#!/usr/bin/env python3
"""M8 real TCP loopback integration: two independently launched Qi processes."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
COMPILER = ROOT / "build" / ("qi" if os.name != "nt" else "qi.exe")


def build(source: str, output: Path, target: str) -> None:
    result = subprocess.run([str(COMPILER), "build", "--target", target, "-o", str(output), str(HERE / source)],
                            cwd=ROOT, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0 and output.exists(), (result.stdout, result.stderr)


def main() -> None:
    assert COMPILER.is_file(), f"missing compiler: {COMPILER}"
    host = "windows" if os.name == "nt" else "linux"
    with tempfile.TemporaryDirectory(prefix="qi-m8-net-", ignore_cleanup_errors=True) as folder:
        work = Path(folder)
        # Cross-compile both targets, even when only the host can run them.
        for target in ("windows", "linux"):
            suffix = ".exe" if target == "windows" else ""
            for source in ("net_server.qi", "net_client.qi", "net_api_smoke.qi"):
                build(source, work / f"{source}-{target}{suffix}", target)
        server_bin = work / ("server.exe" if host == "windows" else "server")
        client_bin = work / ("client.exe" if host == "windows" else "client")
        build("net_server.qi", server_bin, host)
        build("net_client.qi", client_bin, host)
        # A plain application must never acquire a WinSock import because the
        # compiler also embeds the optional network runtime source text.
        plain = work / ("plain.exe" if host == "windows" else "plain")
        compile_plain = subprocess.run([str(COMPILER), "build", "--target", host,
                                         "-o", str(plain), str(ROOT / "tests/e2e/pass/m33_array_length.qi")],
                                       cwd=ROOT, capture_output=True, text=True, timeout=90)
        assert compile_plain.returncode == 0, compile_plain.stdout + compile_plain.stderr
        assert b"ws2_32.dll" not in plain.read_bytes().lower(), "network import leaked into plain executable"
        if host == "windows":
            assert b"ws2_32.dll" in server_bin.read_bytes().lower(), "network image lacks WinSock import"
        api_smoke = work / ("net_api_smoke.qi-windows.exe" if host == "windows" else "net_api_smoke.qi-linux")
        probe = subprocess.run([str(api_smoke)], cwd=ROOT, capture_output=True, timeout=30)
        assert probe.returncode == 0 and probe.stdout.strip() == b"QI_M8_NET_API_SMOKE_OK", (probe.returncode, probe.stdout, probe.stderr)
        portfile = work / "port.txt"
        server = subprocess.Popen([str(server_bin), str(portfile)], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            deadline = time.monotonic() + 10
            while not portfile.is_file() and server.poll() is None and time.monotonic() < deadline:
                time.sleep(0.04)
            if not portfile.is_file():
                raise AssertionError(f"server did not publish port; exit status {server.poll()}")
            port = int(portfile.read_text("ascii"))
            assert 0 < port <= 65535, port
            try:
                client = subprocess.run([str(client_bin), str(port)], cwd=ROOT,
                                        capture_output=True, timeout=8)
            except subprocess.TimeoutExpired as error:
                stdout, stderr = server.communicate(timeout=2) if server.poll() is not None else (b"", b"")
                raise AssertionError(f"client timeout! stdout={error.stdout!r} stderr={error.stderr!r}; server stdout={stdout!r} stderr={stderr!r}") from error
            stdout, stderr = server.communicate(timeout=20)
            assert client.returncode == 0, (client.returncode, client.stdout, client.stderr)
            assert server.returncode == 0, (server.returncode, stdout, stderr)
            assert client.stdout.strip() == b"QI_M8_CLIENT_OK", client.stdout
            assert stdout.strip() == b"QI_M8_SERVER_OK", stdout
            print(f"PASS M8 real two-process {host} TCP loopback: ephemeral port {port}, 64 KiB echo, EOF, both exit 0")
        finally:
            if server.poll() is None:
                server.kill()
            server.communicate(timeout=5)


if __name__ == "__main__":
    main()
