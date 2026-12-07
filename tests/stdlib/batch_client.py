"""Persistent native CLI transport for differential tests; keep one-shot mode."""
import base64
import collections
import os
import queue
import subprocess
import threading

_END = b"@QI_BATCH_END@"

class BatchClient:
    def __init__(self, exe, cwd, *, one_shot_call=None, encoded_reply=False, timeout=30):
        self.exe, self.cwd = str(exe), cwd
        self.one_shot_call = one_shot_call
        self.encoded_reply = encoded_reply
        self.timeout = timeout
        self.proc = None
        self.calls = 0
        self.one_shot_checks = 0
        self.modes = set()
        self.one_shot = os.environ.get("QI_TEST_ONE_SHOT") == "1"
        self.compare = os.environ.get("QI_TEST_BATCH_COMPARE") == "1"
        self.stderr = collections.deque(maxlen=32)

    def __enter__(self):
        if not self.one_shot:
            self.proc = subprocess.Popen([self.exe, "--batch"], cwd=self.cwd,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.jobs = queue.Queue()
            self.results = queue.Queue()
            self.thread = threading.Thread(target=self._io, daemon=True)
            self.err_thread = threading.Thread(target=self._stderr, daemon=True)
            self.thread.start()
            self.err_thread.start()
        return self

    def _stderr(self):
        while chunk := self.proc.stderr.read1(4096):
            self.stderr.append(chunk)

    def _io(self):
        try:
            while (request := self.jobs.get()) is not None:
                self.proc.stdin.write(request)
                self.proc.stdin.flush()
                out = []
                while True:
                    line = self.proc.stdout.readline()
                    if not line:
                        raise RuntimeError("batch worker closed stdout before response terminator")
                    if line.rstrip(b"\r\n") == _END:
                        break
                    out.append(line)
                self.results.put(b"".join(out))
            self.proc.stdin.close()
            tail = self.proc.stdout.read()
            self.results.put(tail)
        except Exception as exc:
            self.results.put(exc)

    def _receive(self, timeout=30):
        try:
            result = self.results.get(timeout=timeout)
        except queue.Empty:
            raise TimeoutError(f"{self.exe}: batch request timed out") from None
        if isinstance(result, Exception):
            raise RuntimeError(f"{self.exe}: {result}; stderr={b''.join(self.stderr)!r}") from result
        return result

    def _once(self, args, data):
        if self.one_shot_call is not None:
            return self.one_shot_call(args, data)
        r = subprocess.run([self.exe, *args], input=data, cwd=self.cwd,
                           capture_output=True, timeout=30)
        assert r.returncode == 0, (args, r.returncode, r.stdout, r.stderr)
        return r.stdout

    def call(self, args, data):
        self.calls += 1
        if self.one_shot:
            return self._once(args, data)
        assert all("\t" not in a and "\n" not in a for a in args)
        frame = "\t".join(["-", *args]).encode("ascii") + b"\t" + base64.b64encode(data) + b"\n"
        assert len(frame) <= 16777216
        self.jobs.put(frame)
        result = self._receive(self.timeout)
        if self.encoded_reply:
            lines = result.splitlines()
            assert len(lines) == 1, "invalid encoded batch reply"
            result = base64.b64decode(lines[0], validate=True)
        # Preserve real argv/EOF CLI coverage for each mode and optionally
        # compare every response byte-for-byte against a fresh process.
        if self.compare or args[0] not in self.modes:
            self.one_shot_checks += 1
            assert result == self._once(args, data), (args, "batch differs from one-shot")
        self.modes.add(args[0])
        return result

    def __exit__(self, typ, value, tb):
        if self.proc is None:
            return
        try:
            if typ is None:
                self.jobs.put(None)
                assert self._receive() == b"", "unexpected trailing batch output"
                assert self.proc.wait(timeout=5) == 0, b"".join(self.stderr)
        finally:
            if self.proc.poll() is None:
                self.proc.kill()
            self.proc.wait(timeout=5)
            self.jobs.put(None)
            self.thread.join(timeout=5)
            self.err_thread.join(timeout=5)
            for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
                stream.close()
        if typ is None:
            print(f"  batch: {self.calls} requests, {self.one_shot_checks} one-shot checks")

