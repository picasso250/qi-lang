#!/usr/bin/env python3
"""Real-socket concurrency and request-framing tests for pure-Qi HTTP/MCP."""
from __future__ import annotations

import json
import os
from pathlib import Path
from queue import Queue, Empty
import socket
import struct
import subprocess
import sys
import tempfile
import time
from threading import Thread

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "mcp_probe"))
import run as mcp

TIME_LIMIT = 1.5


def start(exe: Path, responses: int):
    proc = subprocess.Popen([str(exe), "0", str(responses)],
                            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    lines = Queue()
    Thread(target=lambda: lines.put(proc.stdout.readline()), daemon=True).start()
    try:
        line = lines.get(timeout=5).decode("utf8").strip()
    except Empty as exc:
        raise AssertionError("Qi did not publish listening port") from exc
    assert line.startswith("QI_MCP_LISTEN "), (line, proc.poll())
    return proc, int(line.split()[-1])


def stop(proc: subprocess.Popen, responses: int, peak: int):
    out, err = proc.communicate(timeout=7)
    assert proc.returncode == 0, (proc.returncode, out, err)
    assert not err, err
    text = out.decode().strip()
    assert text.startswith("QI_MCP_DONE "), text
    values = dict(s.split("=") for s in text.split()[1:])
    assert int(values["served"]) == responses, values
    assert int(values["peak"]) >= peak, values


def request(port: int, wire: bytes, wanted: int = 200, ident: int | None = None):
    start = time.perf_counter()
    status, headers, body = mcp.exchange(port, wire)
    elapsed = time.perf_counter() - start
    assert status == wanted, (status, wanted, body)
    assert elapsed < TIME_LIMIT, (wanted, elapsed)
    if ident is not None:
        payload = json.loads(body)
        assert payload["id"] == ident, payload
        assert payload["result"]["tools"] == [], payload
    return elapsed


def tcp(port: int):
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    s.settimeout(5)
    return s


def read_socket(sock: socket.socket):
    data = bytearray()
    while chunk := sock.recv(4096):
        data.extend(chunk)
        assert len(data) <= 262144
    line = bytes(data).split(b"\r\n", 1)[0]
    assert line == b"HTTP/1.1 200 OK", line
    body = bytes(data).split(b"\r\n\r\n", 1)[1]
    return json.loads(body)


def slow_post_then_fast(exe: Path):
    proc, port = start(exe, 2)
    a = tcp(port)
    try:
        wire = mcp.http_request(mcp.modern("tools/list", 301), version=mcp.MODERN)
        header_end = wire.index(b"\r\n\r\n") + 4
        cutoff = header_end + 7
        a.sendall(wire[:cutoff])
        time.sleep(0.1)
        elapsed = request(port, mcp.http_request(mcp.modern("tools/list", 302),
                                                  version=mcp.MODERN), ident=302)
        a.sendall(wire[cutoff:])
        a.shutdown(socket.SHUT_WR)
        assert read_socket(a)["id"] == 301
        stop(proc, 2, 2)
        print(f"PASS partial POST A does not block MCP B ({elapsed*1000:.1f} ms)", flush=True)
    finally:
        a.close()
        if proc.poll() is None:
            proc.kill()
        proc.communicate(timeout=5)


def hundred_stalled_posts(exe: Path):
    proc, port = start(exe, 2)
    clients = []
    try:
        wire = mcp.http_request(mcp.modern("tools/list", 501), version=mcp.MODERN)
        cutoff = wire.index(b"\r\n\r\n") + 4 + 5
        for _ in range(100):
            s = tcp(port)
            s.sendall(wire[:cutoff])
            clients.append(s)
        time.sleep(0.2)
        elapsed = request(port, mcp.http_request(mcp.modern("tools/list", 502),
                                                  version=mcp.MODERN), ident=502)
        second = request(port, mcp.http_request(mcp.modern("tools/list", 503),
                                                 version=mcp.MODERN), ident=503)
        stop(proc, 2, 100)
        print(f"PASS 100 stalled POST bodies; B={elapsed*1000:.1f}ms C={second*1000:.1f}ms", flush=True)
    finally:
        for c in clients:
            c.close()
        if proc.poll() is None:
            proc.kill()
        proc.communicate(timeout=5)


def malformed_and_reset(exe: Path):
    bad = [
        (b"POST /mcp HTTP/1.1\r\nHost: localhost\r\nContent-Length: 1048577\r\n\r\n", 413),
        (b"POST /mcp HTTP/1.1\r\nHost: localhost\r\nContent-Length: 2\r\nContent-Length: 2\r\n\r\n", 400),
        (b"POST /mcp HTTP/1.1\r\nHost: localhost\r\nTransfer-Encoding: chunked\r\n\r\n", 400),
        (b"POST /mcp HTTP/1.0\r\nHost: localhost\r\n\r\n", 505),
        (b"POST /mcp HTTP/1.1\r\nHost: localhost\r\nContent-Length: 40\r\n\r\n1234", 400),
    ]
    proc, port = start(exe, len(bad)*2 + 1)
    try:
        for i in range(50):
            sock = tcp(port)
            sock.sendall(b"POST /mcp HTTP/1.1\r\nHost: localhost\r\nContent-Length: 80\r\n\r\n")
            try:
                linger_fmt = "hh" if os.name == "nt" else "ii"
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack(linger_fmt, 1, 0))
            except OSError:
                pass
            sock.close()
        for index, (wire, expected) in enumerate(bad):
            request(port, wire, expected)
            request(port, mcp.http_request(mcp.modern("tools/list", 700+index),
                                             version=mcp.MODERN), ident=700+index)
        huge = mcp.modern("tools/list", 808, {"blob": "x" * 8192})
        request(port, mcp.http_request(huge, version=mcp.MODERN), ident=808)
        stop(proc, 11, 1)
        print("PASS 50 disconnected peers + malformed bodies + 8 KiB POST + recovery", flush=True)
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.communicate(timeout=5)


def main():
    assert mcp.COMPILER.is_file(), "run python build.py first"
    with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="qi-http-coop-",
                                     ignore_cleanup_errors=True) as tmp:
        out = Path(tmp) / ("mcp" + (".exe" if os.name == "nt" else ""))
        mcp.compile_for(mcp.TARGET, out)
        slow_post_then_fast(out)
        hundred_stalled_posts(out)
        malformed_and_reset(out)
        print("PASS native Qi concurrent MCP POST suite", flush=True)


if __name__ == "__main__":
    main()
