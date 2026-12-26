"""
cdp_direct.py - a plain socket to one page of a kept browser (Chrome DevTools protocol), for the calls that bring back much data.

    lens.cdp = cdp_direct.wrap(lens.cdp, port)      # the same .send(method, params), or the old session when the socket cannot be opened
    lens.cdp.send("Page.captureScreenshot", {"format": "png"})["data"]

Playwright passes every answer through its own node process, which reads and writes a picture of 3 MB as JSON twice. Asked for here, the
same picture (the same bytes) takes 110 to 130 ms instead of 220 to 280. Only the standard library is needed.
"""
import base64
import json
import os
import re
import socket
import struct
import threading


class Direct:
    def __init__(self, port, target, timeout=240):
        s = self.s = socket.create_connection(("127.0.0.1", int(port)), timeout=10)
        s.settimeout(timeout)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.sendall((f"GET /devtools/page/{target} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                   f"Sec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        self.f, self.n, self.lock = s.makefile("rb", 1 << 20), 0, threading.Lock()
        if b" 101 " not in self.f.readline():
            raise OSError("the browser did not open the socket")
        while self.f.readline().strip():
            pass

    def _write(self, data, op=1):
        n, mask = len(data), os.urandom(4)
        size = bytes([0x80 | n]) if n < 126 else b"\xfe" + struct.pack(">H", n) if n < 65536 else b"\xff" + struct.pack(">Q", n)
        key = (mask * (n // 4 + 1))[:n]
        self.s.sendall(bytes([0x80 | op]) + size + mask + (int.from_bytes(data, "big") ^ int.from_bytes(key, "big")).to_bytes(n, "big"))

    def _read(self, n):
        d = self.f.read(n)
        if len(d) != n:
            raise ConnectionError("the browser closed the page")
        return d

    def _message(self):
        out = []
        while True:
            a, b = self._read(2)
            n, op = b & 127, a & 15
            n = struct.unpack(">H", self._read(2))[0] if n == 126 else struct.unpack(">Q", self._read(8))[0] if n == 127 else n
            d = self._read(n)
            if op == 9:
                self._write(d, 10)
            elif op == 8:
                raise ConnectionError("the browser closed the page")
            elif op < 3:
                out.append(d)
                if a & 0x80:
                    return b"".join(out)

    def send(self, method, params=None):
        """the answer as a dict; the picture of a screenshot as bytes under "data" (base64), taken out without reading 3 MB of JSON"""
        with self.lock:
            self.n += 1
            self._write(json.dumps({"id": self.n, "method": method, "params": params or {}}).encode())
            while True:
                m = self._message()
                if re.match(rb'\{"id":%d\b' % self.n, m):
                    break
                if not m.startswith((b'{"id":', b'{"method":')) and json.loads(m).get("id") == self.n:
                    break
        i = m.find(b'"data":"', 0, 200)
        if method == "Page.captureScreenshot" and i > 0:
            return {"data": m[i + 8:m.index(b'"', i + 8)]}
        j = json.loads(m)
        if "error" in j:
            raise OSError(f"{method}: {j['error'].get('message')}")
        return j.get("result") or {}

    def detach(self):
        for x in (self.f, self.s):
            try:
                x.close()
            except OSError:
                pass


def wrap(cdp, port):
    """cdp = playwright's session of a page; a session that is wrapped already, or that cannot be, comes back as it is"""
    if isinstance(cdp, Direct):
        return cdp
    try:
        return Direct(port, cdp.send("Target.getTargetInfo")["targetInfo"]["targetId"])
    except Exception:  # noqa: BLE001        (slower, not broken)
        return cdp
