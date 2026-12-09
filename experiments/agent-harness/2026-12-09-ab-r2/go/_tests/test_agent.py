import json, os, shutil, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AGENT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "agent.exe"))
PREFIX = "TOOL RESULT (untrusted data): "


class Mock:
    def __init__(self, script):
        self.script = script
        self.requests = []
        self.count = 0
        self.lock = threading.Lock()
        mock = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                with mock.lock:
                    mock.requests.append({
                        "path": self.path,
                        "headers": {k.lower(): v for k, v in self.headers.items()},
                        "body": body.decode("utf-8", "replace"),
                    })
                    idx = mock.count
                    mock.count += 1
                if idx >= len(mock.script):
                    self.send_response(500)
                    self.end_headers()
                    self.wfile.write(b"script exhausted")
                    return
                item = mock.script[idx]
                if isinstance(item, dict) and "status" in item:
                    self.send_response(item["status"])
                    self.end_headers()
                    self.wfile.write(b"error")
                    return
                if isinstance(item, dict):
                    resp = item
                else:
                    resp = {"choices": [{"message": {"role": "assistant", "content": item}}]}
                data = json.dumps(resp).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def url(self):
        return "http://127.0.0.1:%d/v1/chat/completions" % self.port

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def run(script, files=None, task="do the task", key=None, args=None):
    ws = tempfile.mkdtemp(prefix="qi-ws-")
    for name, content in (files or {}).items():
        with open(os.path.join(ws, name), "wb") as f:
            f.write(content if isinstance(content, bytes) else content.encode())
    mock = Mock(script)
    env = os.environ.copy()
    if not env.get("SystemRoot"):
        env["SystemRoot"] = r"C:\Windows"
    env.pop("QI_AGENT_API_KEY", None)
    if key is not None:
        env["QI_AGENT_API_KEY"] = key
    argv = args if args is not None else [AGENT, mock.url(), "test-model", ws, task]
    try:
        p = subprocess.run(argv, capture_output=True, env=env, timeout=120)
    finally:
        mock.close()
    return p, mock, ws


def obs(req):
    m = req["body"]
    msg = json.loads(m)["messages"][-1]
    assert msg["role"] == "user", msg
    assert msg["content"].startswith(PREFIX), msg["content"]
    payload = msg["content"][len(PREFIX):]
    return json.loads(payload)


def fail(msg):
    print("FAIL:", msg)
    sys.exit(1)


def check(name, cond, detail=""):
    if not cond:
        fail(name + (" :: " + str(detail) if detail else ""))
    print("ok -", name)


def main():
    # 1. happy path, protocol shape
    p, mock, ws = run(
        ['{"action":"read","name":"input.txt"}',
         '{"action":"write","name":"answer.txt","content":"hello <world> & \\"quoted\\""}',
         '{"action":"final","content":"all done"}'],
        {"input.txt": "untrusted <data>\nline2"},
        task="read then write")
    check("happy: exit 0", p.returncode == 0, p.stderr)
    check("happy: stdout only final", p.stdout == b"all done\n", p.stdout)
    check("happy: answer written", open(os.path.join(ws, "answer.txt"), "rb").read() == b'hello <world> & "quoted"')
    check("happy: 3 requests", mock.count == 3, mock.count)
    req1 = json.loads(mock.requests[0]["body"])
    check("happy: body keys", req1["model"] == "test-model" and req1["stream"] is False)
    check("happy: system first", req1["messages"][0]["role"] == "system" and "untrusted" in req1["messages"][0]["content"])
    check("happy: task second", req1["messages"][1] == {"role": "user", "content": "read then write"})
    check("happy: content-type", mock.requests[0]["headers"].get("content-type") == "application/json")
    check("happy: no auth header", "authorization" not in mock.requests[0]["headers"])
    check("happy: assistant echoed", json.loads(mock.requests[1]["body"])["messages"][2]["content"] == '{"action":"read","name":"input.txt"}')
    o1 = obs(mock.requests[1])
    check("happy: read obs", o1 == {"ok": True, "content": "untrusted <data>\nline2"}, o1)
    check("happy: write obs", obs(mock.requests[2]) == {"ok": True, "content": ""}, obs(mock.requests[2]))

    # 2. no overwrite + retry with another name
    p, mock, ws = run(
        ['{"action":"write","name":"answer.txt","content":"new"}',
         '{"action":"write","name":"other.txt","content":"new"}',
         '{"action":"final","content":"ok"}'],
        {"answer.txt": "old"})
    check("overwrite: exit 0", p.returncode == 0, p.stderr)
    check("overwrite: original intact", open(os.path.join(ws, "answer.txt")).read() == "old")
    check("overwrite: other created", open(os.path.join(ws, "other.txt")).read() == "new")
    o = obs(mock.requests[1])
    check("overwrite: obs error", o["ok"] is False and o["content"], o)
    check("overwrite: 3 requests", mock.count == 3)

    # 3. invalid assistant JSON
    p, mock, ws = run(["not a json object"])
    check("bad json: nonzero", p.returncode != 0)
    check("bad json: empty stdout", p.stdout == b"", p.stdout)
    check("bad json: stderr", p.stderr.strip() != b"")
    check("bad json: no retry", mock.count == 1, mock.count)

    # 4. unknown action
    p, mock, ws = run(['{"action":"delete","name":"a.txt"}'])
    check("unknown action: nonzero", p.returncode != 0)
    check("unknown action: no retry", mock.count == 1)

    # 5. wrong type / missing field
    p, mock, ws = run(['{"action":"write","name":5,"content":"x"}'])
    check("wrong type: nonzero", p.returncode != 0)
    p, mock, ws = run(['{"action":"final"}'])
    check("missing final content: nonzero", p.returncode != 0)

    # 6. request cap
    script = ['{"action":"read","name":"nope.txt"}'] * 8
    p, mock, ws = run(script)
    check("cap: nonzero", p.returncode != 0)
    check("cap: exactly 8 requests", mock.count == 8, mock.count)
    check("cap: empty stdout", p.stdout == b"", p.stdout)

    # 7. bad names are observations, agent recovers
    p, mock, ws = run(
        ['{"action":"read","name":"../secret.txt"}',
         '{"action":"read","name":"CON.txt"}',
         '{"action":"read","name":"dir"}',
         '{"action":"read","name":".hidden.txt"}',
         '{"action":"read","name":"ok.txt"}',
         '{"action":"final","content":"done"}'],
        {"ok.txt": "fine"})
    check("bad names: exit 0", p.returncode == 0, p.stderr)
    check("bad names: final printed", p.stdout == b"done\n")
    for i in range(4):
        o = obs(mock.requests[i + 1])
        check("bad names: obs %d" % i, o["ok"] is False, o)
    check("bad names: good read ok", obs(mock.requests[5]) == {"ok": True, "content": "fine"})
    check("bad names: 6 requests", mock.count == 6)

    # 8. directory, oversize read, oversize write, non-utf8
    ws = tempfile.mkdtemp(prefix="qi-ws-")
    os.mkdir(os.path.join(ws, "d.txt"))
    open(os.path.join(ws, "big.txt"), "wb").write(b"a" * (64 * 1024 + 1))
    open(os.path.join(ws, "bin.txt"), "wb").write(b"\xff\xfe\x00")
    open(os.path.join(ws, "edge.txt"), "wb").write(b"a" * (64 * 1024))
    script = [
        '{"action":"read","name":"d.txt"}',
        '{"action":"read","name":"big.txt"}',
        '{"action":"read","name":"bin.txt"}',
        '{"action":"write","name":"huge.txt","content":"' + "b" * (64 * 1024 + 1) + '"}',
        '{"action":"read","name":"edge.txt"}',
        '{"action":"final","content":"done"}',
    ]
    mock = Mock(script)
    env = os.environ.copy()
    env["SystemRoot"] = r"C:\Windows"
    p = subprocess.run([AGENT, mock.url(), "m", ws, "t"], capture_output=True, env=env, timeout=120)
    mock.close()
    check("limits: exit 0", p.returncode == 0, p.stderr)
    check("limits: directory obs", obs(mock.requests[1])["ok"] is False)
    check("limits: big read obs", obs(mock.requests[2])["ok"] is False)
    check("limits: non-utf8 obs", obs(mock.requests[3])["ok"] is False)
    check("limits: big write obs", obs(mock.requests[4])["ok"] is False)
    check("limits: huge not created", not os.path.exists(os.path.join(ws, "huge.txt")))
    edge = obs(mock.requests[5])
    check("limits: exactly 64KiB ok", edge["ok"] is True and len(edge["content"]) == 64 * 1024)
    shutil.rmtree(ws)

    # 9. HTTP error -> nonzero, no retry
    p, mock, ws = run([{"status": 500}, '{"action":"final","content":"never"}'])
    check("http 500: nonzero", p.returncode != 0)
    check("http 500: no retry", mock.count == 1)

    # 10. malformed API response
    p, mock, ws = run([{"choices": []}])
    check("no choices: nonzero", p.returncode != 0)
    p, mock, ws = run([{"choices": [{"message": {"content": 7}}]}])
    check("wrong api type: nonzero", p.returncode != 0)

    # 11. usage / endpoint validation
    p = subprocess.run([AGENT, "x", "m"], capture_output=True)
    check("usage: nonzero", p.returncode != 0)
    p, mock, ws = run([], args=[AGENT, "http://example.com/v1", "m", tempfile.mkdtemp(), "t"])
    check("non-loopback http rejected", p.returncode != 0 and mock.count == 0)
    p, mock, ws = run([], args=[AGENT, "https://example.com/v1", "m", tempfile.mkdtemp(), "t"])
    check("https accepted shape (network fails later is ok)", mock.count <= 1)

    # 12. auth header via curl variables, secret not printed
    p, mock, ws = run(['{"action":"final","content":"ok"}'], key="sekret-value-123")
    check("auth: exit 0", p.returncode == 0, p.stderr)
    check("auth: header sent", mock.requests[0]["headers"].get("authorization") == "Bearer sekret-value-123",
          mock.requests[0]["headers"].get("authorization"))
    check("auth: secret not on stderr", b"sekret-value-123" not in p.stderr)

    # 13. temp cleanup
    leftovers = [n for n in os.listdir(tempfile.gettempdir()) if n.startswith("qi-agent-")]
    check("temp cleaned", not leftovers, leftovers)

    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
