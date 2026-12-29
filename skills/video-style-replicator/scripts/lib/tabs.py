"""tabs.py - one tab of an open Chrome over a plain socket, for the stills of look.py (standard library only).

Playwright starts a helper program for every call of look.py (more than a second) and sends each picture through it. A Tab talks to
the page itself (the socket is cdp_direct.py) and has the few functions of a playwright page that look.py uses: size, goto,
evaluate, and send for everything else. What a script of the page throws is added to `errors`."""
import json
import re
import urllib.request

import cdp_direct


def ask(port, path, method="GET", wait=10):
    """the small http side of the browser: json/list, json/new, json/close/ID"""
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    r = op.open(urllib.request.Request(f"http://127.0.0.1:{port}/{path}", method=method), timeout=wait).read()
    try:
        return json.loads(r)
    except ValueError:
        return None


def window(port):
    """a new page in a (never visible) window of its own -> its id. A tab behind another one of the same window is hidden: Chrome draws no frame there, and
    whoever waits for a frame or a picture of it stands still until his time is over"""
    page = next((x["id"] for x in ask(port, "json/list") if x.get("type") == "page"), None)
    try:
        t = cdp_direct.Direct(port, page, 20)
        try:
            return t.send("Target.createTarget", {"url": "about:blank", "newWindow": True})["targetId"]
        finally:
            t.detach()
    except (OSError, KeyError, TypeError):
        return ask(port, "json/new?about:blank", "PUT")["id"]


class Lost(Exception):
    """the tab closed, crashed, did not answer in time, or a call to it failed"""


class Tab(cdp_direct.Direct):
    def __init__(self, port, target, errors, wait=120):
        self.errors, self.loaded = errors, set()
        super().__init__(port, target, wait)
        for name, x in (("Page.enable", {}), ("Page.setLifecycleEventsEnabled", {"enabled": True}), ("Runtime.enable", {})):
            self.send(name, x)

    def _heard(self, m):
        """what the page says without being asked"""
        x, name = m.get("params") or {}, m.get("method")
        if name == "Page.lifecycleEvent" and x.get("name") == "load":
            self.loaded.add(x.get("loaderId"))
        elif name == "Runtime.exceptionThrown":
            d = x.get("exceptionDetails") or {}
            self.errors.append(((d.get("exception") or {}).get("description") or d.get("text") or "")[:300])
        elif name == "Page.javascriptDialogOpening":
            self._tell("Page.handleJavaScriptDialog", {"accept": True})      # nobody reads its answer
        elif name == "Inspector.targetCrashed":
            raise Lost("the tab crashed")

    def _tell(self, method, params):
        self.n += 1
        self._write(json.dumps({"id": self.n, "method": method, "params": params or {}}).encode())
        return self.n

    def send(self, method, params=None):
        try:
            k = self._tell(method, params)
            while True:
                m = self._message()
                if method == "Page.captureScreenshot" and re.match(rb'\{"id":%d,"result":\{"data":"' % k, m):      # 1 to 3 MB: no JSON
                    a = m.index(b'"data":"') + 8
                    return {"data": m[a:m.index(b'"', a)]}
                m = json.loads(m)
                if m.get("id") == k:
                    if "error" in m:
                        raise Lost(f"{method}: {m['error'].get('message', '')[:300]}")
                    return m.get("result") or {}
                if "id" not in m:
                    self._heard(m)
        except OSError as e:                       # also a timeout: this socket cannot be used again
            raise Lost(f"{method}: no answer ({e})") from e

    def size(self, w, h):
        self.send("Emulation.setDeviceMetricsOverride", {"width": int(w), "height": int(h), "deviceScaleFactor": 1, "mobile": False,
                                                         "screenWidth": int(w), "screenHeight": int(h)})

    def goto(self, url, wait_until="load", timeout=200000):
        self.loaded.clear()
        r, usual = {}, self.s.gettimeout()
        try:
            self.s.settimeout(timeout / 1000)
            r = self.send("Page.navigate", {"url": url})
            if r.get("errorText"):
                raise Lost(f"{url}: {r['errorText']}")
            while r.get("loaderId") and r["loaderId"] not in self.loaded:
                m = json.loads(self._message())
                if "id" not in m:
                    self._heard(m)
        except OSError as e:
            raise Lost(f"{url}: not loaded in {timeout / 1000:.0f} s") from e
        self.s.settimeout(usual)

    def evaluate(self, js, arg=None):
        """like page.evaluate: a function, called with arg, or an expression"""
        js = js.strip()
        if js.startswith(("async", "(", "function")):
            js = f"({js})({'' if arg is None else json.dumps(arg)})"
        r = self.send("Runtime.evaluate", {"expression": js, "awaitPromise": True, "returnByValue": True})
        if r.get("exceptionDetails"):
            d = r["exceptionDetails"]
            raise Lost(((d.get("exception") or {}).get("description") or d.get("text") or "script error")[:300])
        return (r.get("result") or {}).get("value")
