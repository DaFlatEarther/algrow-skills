#!/usr/bin/env python3
"""
look.py - quick looks at a pack or a film project: stills, clips and strips in seconds instead of minutes.

    python look.py stills PROJECT ID@0.2,1.0,2.4 ID2@0.5 ... --out sheet.jpg [--cols 4] [--full DIR]
    python look.py clip   PROJECT ID ID2:0.5:1.2 ... --out DIR [--fps 30]        -> DIR/<ID>.mp4 + DIR/<ID>.json
    python look.py clip   PROJECT ID=style/proof/D07/ours ...                   -> style/proof/D07/ours/clip.mp4 + clip.json
    python look.py strips --pair REF.mp4@13:54.0 OURS.mp4@0 D07 --pair ... --seconds 2 --fps 10 --out sheet.jpg
    python look.py pairs  --pair REF.mp4@13:54.0 OURS.mp4@0 "D07 Button" --pair ... --out pairs.mp4
    python look.py close                                                         -> closes the kept browsers now

PROJECT  a style pack (style/pack) or a film project: a folder with compositions/<ID>.html. The start of a name is enough
         when only one scene has it. Nothing is copied and nothing is written into the project.
stills   ID@t1,t2 in seconds of the scene; without @ the entrance, the middle and the exit. One sheet for all of them;
         --full DIR also writes each one as a full size PNG.
clip     every picture of one or many scenes, taken one by one at its exact time (ID:from:seconds for a part of it).
         Videos inside a scene are cut to the same instants with ffmpeg, as the render does. Fonts and pictures are
         waited for; one that did not load is named. The .json next to the clip holds the sha1 of the scene it shows.
strips   theirs over ours, picture by picture, several devices on one sheet: read it for an entrance or an exit (what
         comes first, how long, how big, what is visible through what). START WELL BEFORE THE EFFECT STARTS (half a
         second or more), on both sides: a strip that starts inside a slow entrance makes it look like a cut.
         A pair is REF@time OURS@time, then a label and / or its own number of seconds.
pairs    one video, theirs left, ours right, one device after the other, with its label. Without a number of seconds our clip is shown to
         its end; with one that is too short it says so: a marker cut before its last word looks like a fault of the clip.

One browser stays open and is used again by every call of every agent (starting one costs up to a minute on a busy
machine). At most 2 work at a time on this machine (1 when memory is short, 3 or 4 when a lot is free, or $VSR_BROWSERS).
The place is taken for one scene, not for a whole job: a long list lets the others in between two scenes. A kept
browser closes by itself after 10 minutes without work ($VSR_BROWSER_IDLE, seconds), and one that stops answering is
closed and started again.
The browser is HyperFrames' own Chrome when it is there (the same letters as in the render), else the installed one
($VSR_CHROME names another). Needs Python playwright, ffmpeg, Pillow. fast_render.py films a whole film the same way.
"""
import argparse
import base64
import hashlib
import io
import json
import mimetypes
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import priority  # noqa: E402

FF = ["ffmpeg", "-v", "error", "-nostdin", "-y"]
IDLE = float(os.environ.get("VSR_BROWSER_IDLE") or 600)
ENGINE = 2                                        # raise it when the pictures themselves change: finished pieces of a film are then made again
STUCK = 240                                       # one picture that takes longer than this: the browser hangs
CANVAS = re.compile(r"\b(drawImage|texImage2D|texSubImage2D|VideoTexture)\s*\(")
HIDDEN = 0x08000000 if os.name == "nt" else 0     # no console window for a helper
# rgb pictures -> the matrix every HD player and every channel uses, and the file says so
BT709 = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
TO709 = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"


# ------------------------------------------------------------------------------------------------- the kept browsers
def _home():
    who = "" if os.name == "nt" else f"_{os.getuid()}"
    d = Path(tempfile.gettempdir()) / f"vsr_look{who}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _lock(path):
    """the file, locked by this process, or None when another one has it. The system frees it when we end, however we end"""
    f = open(path, "a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


def _read(path, default=""):
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError:
        return default


def _free_gb():
    try:
        import psutil
        return psutil.virtual_memory().available / 2 ** 30
    except ImportError:
        try:
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_AVPHYS_PAGES") / 2 ** 30
        except (AttributeError, ValueError, OSError):
            return None


def places(most=4):
    """how many of these browsers may work at once on this machine: $VSR_BROWSERS (no new one under 3 GB of free memory), else by the free
    memory (about 1 GB each, 4 GB stay free), 2 at least, `most` at most; one alone when memory is really short"""
    env = (os.environ.get("VSR_BROWSERS") or "").strip()
    gb = _free_gb()
    open_ = len(list(_home().glob("b*/port")))                     # these have their memory already
    if env.isdigit() and int(env) > 0:                             # the limit holds, but nobody opens one more when the memory is nearly full
        return int(env) if gb is None or gb >= 3 else max(1, min(int(env), open_))
    if gb is None:
        return 2
    return 1 if gb < 1.5 and not open_ else max(2, min(most, max(2, (os.cpu_count() or 4) // 2), int(gb - 4) + open_))


def chrome_path():
    """the browser HyperFrames renders with, so that a look and the render draw the same letters; else an installed one"""
    for v in ("VSR_CHROME", "HYPERFRAMES_CHROME", "PUPPETEER_EXECUTABLE_PATH", "CHROME_PATH"):
        if os.environ.get(v) and Path(os.environ[v]).exists():
            return os.environ[v]
    num = lambda p: [int(x) for x in re.findall(r"\d+", p.parent.parent.name)]
    for root in (Path.home() / ".cache/hyperframes/chrome", Path.home() / ".cache/puppeteer"):
        got = [p for n in ("chrome-headless-shell", "chrome-headless-shell.exe") for p in root.glob(f"chrome-headless-shell/*/*/{n}")]
        if got:
            return str(max(got, key=num))
    for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
        if Path(p).exists():
            return p
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            if Path(p.chromium.executable_path).exists():
                return p.chromium.executable_path
    except Exception:  # noqa: BLE001
        pass
    sys.exit("no Chrome found: run `npx hyperframes@0.8.162 snapshot` once (it brings one), install Chrome, or set VSR_CHROME")


def _gpu():
    """the graphics card draws (blurs and big layers are much faster), as in HyperFrames; VSR_BROWSER_GPU=0 leaves it alone"""
    if os.environ.get("VSR_BROWSER_GPU", "1") == "0":
        return ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
    kind = {"win32": "d3d11", "darwin": "metal"}.get(sys.platform)
    return ["--use-gl=angle", f"--use-angle={kind}", "--enable-gpu-rasterization", "--enable-unsafe-swiftshader"] if kind else ["--enable-gpu-rasterization", "--enable-unsafe-swiftshader"]


def _end_tree(p):
    """ends a process of ours and everything below it"""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, creationflags=HIDDEN)
        else:
            os.killpg(p.pid, signal.SIGKILL)
    except (OSError, ProcessLookupError):
        pass
    try:
        p.kill()
        p.wait(10)
    except Exception:  # noqa: BLE001
        pass


def _keeper(d, idle):
    """the small process that owns one kept browser: starts it, keeps it awake, closes it when nobody has used it for a
    while or when somebody asks (the file `stop`). It holds keeper.lock for as long as the browser lives"""
    d = Path(d)
    mine = _lock(d / "keeper.lock")
    if not mine:
        return
    priority.apply()
    for n in ("port", "stop"):
        (d / n).unlink(missing_ok=True)
    for old in d.glob("profile_*"):
        shutil.rmtree(old, ignore_errors=True)
    prof = d / f"profile_{int(time.time())}"
    p = subprocess.Popen(
        [chrome_path(), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={prof}", "--no-first-run", "--no-default-browser-check",
         "--window-size=1920,1080", "--hide-scrollbars", "--mute-audio", "--force-color-profile=srgb", "--force-device-scale-factor=1",
         "--font-render-hinting=none", "--enable-webgl", "--ignore-gpu-blocklist", *_gpu(),
         "--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
         "--disable-background-networking", "--disable-extensions", "--disable-sync", "--disable-component-update", "--disable-hang-monitor",
         "--disable-ipc-flooding-protection", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required",
         "--disable-features=CalculateNativeWinOcclusion,Translate,BackForwardCache,IntensiveWakeUpThrottling"]
        + ([] if os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") else ["--no-proxy-server"])      # no search for a proxy before the first page
        + (["--no-sandbox"] if sys.platform.startswith("linux") else []) + ["about:blank"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=HIDDEN, start_new_session=os.name != "nt")
    priority.guard_tree(p, every=1)
    said = False
    hold = None
    try:
        while p.poll() is None and not (d / "stop").exists():
            if not said:
                port = _read(prof / "DevToolsActivePort").split("\n")[0].strip()
                if port:
                    (d / "port.new").write_text(port, encoding="utf-8")
                    os.replace(d / "port.new", d / "port")
                    said = True
            try:
                still = time.time() - (d / "used").stat().st_mtime
            except OSError:
                still = 0
            if still > idle:
                hold = _lock(d / "slot.lock")      # nobody can start a job on it while it closes
                if hold:
                    break
            time.sleep(.5 if said else .1)
    finally:
        (d / "port").unlink(missing_ok=True)
        _end_tree(p)
        for _ in range(10):
            shutil.rmtree(prof, ignore_errors=True)
            if not prof.exists():
                break
            time.sleep(.5)
        (d / "stop").unlink(missing_ok=True)
        if hold:
            hold.close()


def _answers(d, wait=4):
    port = _read(d / "port").strip()
    if not port:
        return None
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        op.open(f"http://127.0.0.1:{port}/json/version", timeout=wait).read()
        return port
    except Exception:  # noqa: BLE001
        return None


def _keeper_lives(d):
    f = _lock(d / "keeper.lock")
    if f:
        f.close()
        return False
    return True


def _shut(d, wait=25):
    """asks the keeper to close its browser and waits for it"""
    t0 = time.time()
    while _keeper_lives(d) and time.time() - t0 < wait:
        (d / "stop").touch()
        time.sleep(.3)
    (d / "stop").unlink(missing_ok=True)
    return not _keeper_lives(d)


def _start(d):
    """the port of this place's browser: the kept one when it answers, else a new one"""
    port = _answers(d) or (_keeper_lives(d) and (time.sleep(2) or _answers(d, 10)))
    if port:
        return port
    if _keeper_lives(d) and not _shut(d):
        raise RuntimeError("a kept browser hangs and does not close")
    (d / "used").touch()
    cmd = [sys.executable, str(Path(__file__).resolve()), "_keep", str(d), str(IDLE)]
    with open(d / "keeper.log", "w") as log:
        kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=log, cwd=str(d), close_fds=True)
        if os.name == "nt":
            try:                                   # out of the caller's job: a shell that ends must not take it along
                subprocess.Popen(cmd, creationflags=HIDDEN | 0x200 | 0x01000000, **kw)
            except OSError:
                subprocess.Popen(cmd, creationflags=HIDDEN | 0x200, **kw)
        else:
            subprocess.Popen(cmd, start_new_session=True, **kw)
    t0 = time.time()
    while time.time() - t0 < 180:
        port = _answers(d)
        if port:
            return port
        time.sleep(.2)
    raise RuntimeError("Chrome did not start: " + _read(d / "keeper.log")[-400:])


class Lens:
    """a place at one of the kept browsers, with its one page. `page()` takes a place (waits for one), `give_way()` between
    two scenes frees it when somebody waits, `close()` frees it at the end"""

    def __init__(self):
        self.home, self.f, self.d, self.pw, self.b, self.g, self.cdp = _home(), None, None, None, None, None, None
        self.me, self.beat, self.on = self.home / f"wait_{os.getpid()}_{secrets.token_hex(3)}", 0., True
        self.errors = []
        threading.Thread(target=self._watch, daemon=True).start()

    def _watch(self):
        """a browser that hangs would hold the job for ever: closing it makes the call in progress fail, and film() goes again"""
        while self.on:
            time.sleep(2)
            if self.beat and self.d and time.time() - self.beat > STUCK:
                self.beat = 0
                print("the browser hangs: closing it", file=sys.stderr, flush=True)
                _shut(self.d)

    def _waiting(self):
        now = time.time()
        for f in self.home.glob("wait_*"):
            try:
                if f != self.me and now - f.stat().st_mtime < 5:
                    return True
            except OSError:
                pass
        return False

    def _place(self):
        t0, said = time.time(), False
        while True:
            ds = [self.home / f"b{k}" for k in range(places())]
            for d in sorted(ds, key=lambda d: (d != self.d, not (d / "port").exists())):    # one that is open already comes first
                d.mkdir(exist_ok=True)
                f = _lock(d / "slot.lock")
                if f:
                    self.me.unlink(missing_ok=True)
                    self.f, self.d = f, d
                    if said:
                        print(f"(waited {time.time() - t0:.0f} s for a browser)", file=sys.stderr, flush=True)
                    return
            self.me.touch()
            if not said and time.time() - t0 > 3:
                said = True
                print(f"waiting: {len(ds)} browser(s) at work on this machine already", file=sys.stderr, flush=True)
            time.sleep(.1)

    def page(self, w=1920, h=1080):
        if self.g is None:
            if not self.f:
                self._place()
            if self.pw is None:
                from playwright.sync_api import sync_playwright
                os.environ["NO_PROXY"] = ",".join(x for x in (os.environ.get("NO_PROXY"), "127.0.0.1", "localhost") if x)
                self.pw = sync_playwright().start()
            self.beat = time.time() + 60
            self.b = self.pw.chromium.connect_over_cdp(f"http://127.0.0.1:{_start(self.d)}", timeout=90000)
            c = self.b.contexts[0] if self.b.contexts else self.b.new_context()
            self.g = c.pages[0] if c.pages else c.new_page()          # one page, used again: a new one can cost seconds
            self.g.on("pageerror", lambda e: self.errors.append(str(e)[:300]))
            self.cdp = c.new_cdp_session(self.g)
        self.g.set_viewport_size({"width": int(w), "height": int(h)})
        self.beat = time.time()
        (self.d / "used").touch()
        return self.g

    def _leave(self):
        """our settings of the page go when we disconnect, so this comes before the place is free for the next one"""
        self.beat = 0
        for act in (lambda: self.g and self.g.goto("about:blank", timeout=10000), lambda: self.b and self.b.close()):
            try:
                act()
            except Exception:  # noqa: BLE001
                pass
        self.b = self.g = self.cdp = None
        if self.f:
            (self.d / "used").touch()
            self.f.close()
            self.f = None

    def give_way(self):
        if self.f and self._waiting():
            self._leave()
            time.sleep(.5)

    def again(self):
        """after a failure: this browser is closed, the next page() gets a new one"""
        self.b = self.g = self.cdp = None
        self.beat = 0
        if self.d and self.f:
            _shut(self.d)

    def close(self):
        self.on = False
        self._leave()
        self.me.unlink(missing_ok=True)
        try:
            if self.pw:
                self.pw.stop()
        except Exception:  # noqa: BLE001
            pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


@contextmanager
def kept():
    """the address of a kept browser that is open and free right now, held while the block runs, or None (for a tool with a
    browser code of its own: it saves the start, and never waits for it)"""
    f = url = None
    for d in sorted(_home().glob("b*")):
        if (d / "port").exists():
            f = _lock(d / "slot.lock")
            port = f and _answers(d)
            if port:
                url = f"http://127.0.0.1:{port}"
                break
            if f:
                f.close()
                f = None
    try:
        yield url
    finally:
        if f:
            (d / "used").touch()
            f.close()


# ------------------------------------------------------------------------------------------------- the project as a page
class Site:
    """the project over http, for this machine only: a scene finds its files the way it does in a render, and nothing has to be
    copied. It remembers the files a scene asked for in vain"""

    def __init__(self, project, extra):
        self.root, self.extra, self.html, self.missing, self.key = Path(project).resolve(), Path(extra).resolve(), "", [], secrets.token_hex(6)
        site = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            disable_nagle_algorithm = True         # head and body go out apart: with it each file would wait 40 ms

            def log_message(self, *_):
                pass

            def do_GET(self):
                try:
                    self.answer()
                except (ConnectionError, TimeoutError):
                    pass

            def answer(self):
                u = unquote(self.path.split("?")[0].split("#")[0]).lstrip("/")
                if u == f"{site.key}/page":
                    return self.send(200, site.html.encode("utf-8"), "text/html; charset=utf-8", "no-store")
                base, rel = (site.extra, u[len(site.key) + 3:]) if u.startswith(site.key + "/x/") else (site.root, re.sub(f"^{site.key}/", "", u))
                f = (base / rel).resolve()
                if not f.is_file() or not (f.is_relative_to(base) or (base / rel).is_file() and ".." not in rel):
                    if not rel.endswith("favicon.ico"):
                        site.missing.append(rel)
                    return self.send(404, b"", "text/plain", "no-store")
                kind = {".woff2": "font/woff2", ".ttf": "font/ttf", ".otf": "font/otf", ".webp": "image/webp", ".js": "text/javascript", ".mjs": "text/javascript"}.get(
                    f.suffix.lower()) or mimetypes.guess_type(f.name)[0] or "application/octet-stream"
                if kind.startswith(("video/", "audio/")):              # the pictures of a video come from ffmpeg, see Videos
                    return self.send(200, b"", kind, "no-store")
                self.send(200, f.read_bytes(), kind, "max-age=600")

            def send(self, code, data, kind, cache):
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", cache)
                self.end_headers()
                self.wfile.write(data)

        class S(ThreadingHTTPServer):
            daemon_threads, request_queue_size = True, 64

            def handle_error(self, *_):
                pass
        self.s = S(("127.0.0.1", 0), H)
        threading.Thread(target=self.s.serve_forever, kwargs=dict(poll_interval=.05), daemon=True).start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.s.server_address[1]}/{self.key}/"

    def close(self):
        self.s.shutdown()
        self.s.server_close()


def scene_file(project, name):
    """compositions/<name>.html; the start of a name is enough when only one scene has it"""
    p, name = Path(project), str(name)
    if name.lower().endswith(".html"):
        f = Path(name) if Path(name).is_absolute() else p / name
        return f if f.exists() else sys.exit(f"{f} not found")
    d = p / "compositions"
    if (d / f"{name}.html").exists():
        return d / f"{name}.html"
    if not d.is_dir():
        sys.exit(f"{d} not found: give the pack or the film project")
    got = [x for x in sorted(d.glob("*.html")) if x.stem.lower().startswith(name.lower())]
    if len(got) == 1:
        return got[0]
    sys.exit(f"no scene {name} in {d}" if not got else f"{name} is the start of {len(got)} scenes: {', '.join(x.stem for x in got)}")


def attr(tag, name):
    m = re.search(rf"\b{name}=[\"']([^\"']*)[\"']", tag)
    return m.group(1) if m else None


def draws_video(s):
    """does this page draw a video on a canvas? (The file of a video is not there while we film.) It looks at what the call is given: a picture or
    another canvas is fine. What the text does not show is caught while filming (GUARD)"""
    js = "\n".join(re.findall(r"<script[^>]*>(.*?)</script>", s, re.S | re.I))
    if not CANVAS.search(js) or "<video" not in s and not re.search(r"createElement\(\s*['\"]video", js):
        return False
    if re.search(r"\bVideoTexture\s*\(", js):
        return True
    ids = {i for t in re.findall(r"<video[^>]*>", s, re.I) for i in re.findall(r"\bid=[\"']([^\"']+)", t)}
    # an expression that gives a video: asked for by its tag or its id, or made as one
    gives = r"(?:querySelector(?:All)?|getElementsByTagName|createElement|getElementById|\$\$?)\(\s*[`'\"](?:[^`'\")]*\bvideo\b" + "".join(rf"|#?{re.escape(i)}\b" for i in ids) + ")"
    held = set(re.findall(rf"([\w$]+)\s*=\s*(?:\[\s*(?:\.\.\.)?)?(?:[\w$]+\.)*{gives}", js, re.I))
    held |= set(re.findall(rf"{gives}[^;]{{0,60}}?\)\s*\.\s*(?:forEach|map)\(\s*\(?\s*([\w$]+)", js, re.I))
    for _ in range(3):                             # a list of videos, a name given to another one
        for h in list(held):
            e = re.escape(h)
            held |= set(re.findall(rf"(?<![\w$.]){e}\s*\.\s*(?:forEach|map)\(\s*\(?\s*([\w$]+)|", js)) | set(re.findall(rf"(?:const|let|var)\s+([\w$]+)\s+of\s+{e}\b", js)) | set(
                re.findall(rf"([\w$]+)\s*=\s*{e}(?:\[[^\]]*\])?\s*[;,\n)]", js))
            held.discard("")
    names = "|".join(re.escape(h) for h in held)
    return bool(re.search(rf"\bdrawImage\(\s*(?:[\w$]+\.)*(?:{gives}" + (rf"|(?:{names})\b" if names else "") + ")", js, re.I if not names else 0)
                or names and re.search(rf"\btex(?:Sub)?Image2D\([^;]*,\s*(?:{names})\b", js))


# while a scene is filmed: the canvas calls that are given a video leave a note
GUARD = """<script>(()=>{const seen=(P,n)=>{const f=P&&P.prototype[n];if(f)P.prototype[n]=function(...a){if(a.some((x)=>x instanceof HTMLVideoElement))window.__videoDrawn=1;return f.apply(this,a)}};
seen(window.CanvasRenderingContext2D,'drawImage');for(const G of [window.WebGLRenderingContext,window.WebGL2RenderingContext])for(const n of ['texImage2D','texSubImage2D'])seen(G,n)})()</script>"""
NOT_HERE = "a video drawn on a canvas"


class Scene:
    """one composition file"""

    def __init__(self, project, name):
        self.project, self.file = Path(project).resolve(), scene_file(project, name).resolve()
        raw = self.file.read_bytes()
        self.sha1, self.src = hashlib.sha1(raw).hexdigest(), raw.decode("utf-8", "replace")
        m = re.search(r"<[^>]*data-composition-id=[\"']([^\"']+)[\"'][^>]*>", self.src)
        if not m:
            sys.exit(f"{self.file}: no data-composition-id: is it a scene?")
        self.id, tag, self.name = m.group(1), m.group(0), self.file.stem
        dur = attr(tag, "data-duration")
        if dur is None:
            for el in re.findall(r"<[^>]*data-composition-src=[^>]*>", _read(self.project / "index.html")):
                if f"compositions/{self.file.name}" in el:
                    dur = attr(el, "data-duration")
        if dur is None:
            ends = re.findall(r"\.set\(\s*\{\s*\}\s*,\s*\{\s*\}\s*,\s*([0-9.]+)\s*\)", self.src)
            dur = max(map(float, ends)) if ends else None
        self.dur, self.w, self.h = dur and float(dur), int(float(attr(tag, "data-width") or 1920)), int(float(attr(tag, "data-height") or 1080))

    def needs_render(self):
        """why this scene cannot be shown in a plain page (it needs HyperFrames' own runtime), or '' when it can"""
        s = re.sub(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+", "", self.src)
        for pat, why in ((r"data-composition-src=", "another scene inside it"), (r"lottie", "Lottie"), (r"__hf\b|__hfWait|hf-seek|__player", "HyperFrames' runtime"),
                         (r"data-automation=|data-color-grad", "an effect of the HyperFrames runtime"), (r"<video[^>]*\sloop\b", "a looped video"),
                         (r"\banime\(|animejs", "anime.js"), (r"hyper-?shader", "a shader transition")):
            if re.search(pat, s, re.I):
                return why
        if draws_video(s):
            return NOT_HERE
        if "__timelines" not in s:
            return "no timeline registered"
        return ""


class Stage:
    """what one page shows: one scene alone, or the scenes of a stretch of film that lie over one another, each at its own time"""

    def __init__(self, project, clips, name=None):
        self.project = Path(project).resolve()
        self.clips = [c if isinstance(c, tuple) else (c, 0., 1e9, "") for c in clips]      # (Scene, start, seconds, its tag in index.html)
        s = self.clips[0][0]
        self.scene, self.name, self.w, self.h = s, name or s.name, s.w, s.h
        self.themed = (self.project / "theme.css").exists()

    def html(self):
        root = _read(self.project / "index.html")
        head = re.search(r"<head[^>]*>(.*?)</head>", root, re.S | re.I)
        head = head.group(1) if head else "<meta charset=\"utf-8\">" + ("<link rel=\"stylesheet\" href=\"theme.css\">" if (self.project / "theme.css").exists() else "")
        if "gsap" not in head:
            head += ("<script src=\"assets/gsap.min.js\"></script>" if (self.project / "assets/gsap.min.js").exists() else
                     "<script src=\"https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js\"></script>")
        body, size = [], f"width:{self.w}px;height:{self.h}px"
        for k, (s, _, _, tag) in enumerate(self.clips):
            m = re.search(r"<template[^>]*>(.*)</template>", s.src, re.S | re.I)
            if not m and len(self.clips) == 1:     # a page of its own
                return re.sub(r"<head[^>]*>", lambda h: h.group(0) + "<base href='./'>" + GUARD, s.src, count=1, flags=re.I)
            css = attr(tag, "style") or ""
            body.append(f"<div id=\"{attr(tag, 'id') or f'look{k}'}\" class=\"clip\" data-look=\"{k}\" style=\"position:absolute;inset:0;{size};{css}\">{m.group(1) if m else s.src}</div>")
        return (f"<!doctype html><html lang=\"en\"><head>{GUARD}{head}<style>html,body{{margin:0;padding:0;{size};overflow:hidden}}</style></head><body>"
                f"<div style=\"position:relative;{size};overflow:hidden\">{''.join(body)}</div></body></html>")


READY = """async (clips) => {
  const wait = (p, ms) => Promise.race([p, new Promise((r) => setTimeout(r, ms))]);
  await wait(document.fonts.ready, 30000);
  await wait(Promise.all(Array.from(document.images).map((i) => i.decode().catch(() => 0))), 30000);
  const T = window.__timelines || {}, L = window.__look = { seen: new WeakMap(), C: [], V: [] }, out = { videos: [], loose: [] };
  const known = new Set(Array.from(document.fonts).map((f) => f.family.replace(/["']/g, '').toLowerCase())), loose = new Set();
  for (let k = 0; k < clips.length; k++) {
    const [id, start, dur] = clips[k], tl = T[id] || (clips.length === 1 && Object.values(T)[0]);
    if (!tl) return { error: 'no timeline registered for ' + id };
    const host = document.querySelector('[data-look="' + k + '"]'), root = document.querySelector('[data-composition-id="' + id + '"]') || host || document.body;
    tl.pause(); tl.totalTime(.001, false);
    L.C.push({ tl, start, dur, host, timed: Array.from(root.querySelectorAll('[data-start]')).filter((e) => e.tagName !== 'VIDEO' && e.tagName !== 'AUDIO') });
    for (const v of root.querySelectorAll('video')) {
      v.preload = 'none';
      const d = v.dataset, s = v.querySelector('source'), a = +(d.start || 0);
      L.V.push(v);
      out.videos.push({ src: v.getAttribute('src') || (s && s.getAttribute('src')) || '', start: start + a, end: start + Math.min(dur, d.duration ? a + +d.duration : 1e9),
        from: +(d.playbackStart || d.mediaStart || 0), rate: +(d.playbackRate || v.defaultPlaybackRate || 1) });
    }
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) if (n.nodeValue.trim() && !n.parentElement.closest('style,script,title,defs')) {
      const f = getComputedStyle(n.parentElement).fontFamily.split(',')[0].replace(/["']/g, '').trim();
      if (!known.has(f.toLowerCase())) loose.add(f);
    }
  }
  out.loose = Array.from(loose);
  // the classes of the scene that no rule on this page names: without theme.css a clip of the class "full" is a small strip
  const rules = [], read = (L) => { for (const r of L) { if (r.selectorText) rules.push(r.selectorText); if (r.cssRules) read(r.cssRules); } };
  for (const s of document.styleSheets) try { read(s.cssRules); } catch {}
  const all = rules.join(' ') + ' ' + Array.from(document.scripts).map((s) => s.src ? '' : s.textContent).join(' '), bare = new Set();
  for (const e of document.querySelectorAll('[data-look] [class]')) for (const c of e.classList) if (c !== 'clip' && !new RegExp('\\\\.' + c.replace(/[^\\w-]/g, '.') + '(?![\\\\w-])').test(all)) bare.add(c);
  out.bare = Array.from(bare);
  return out;
}"""

# One picture: every scene's timeline at t, timed layers on or off, the video pictures of that instant in the place of their
# videos (what the render does too), then everything that is still loading.
SEEK = """async ([t, urls]) => {
  const L = window.__look, wait = (p) => Promise.race([p, new Promise((r) => setTimeout(r, 15000))]), busy = [];
  for (const c of L.C) {
    const x = t - c.start, on = x > -1e-6 && x < c.dur - 1e-6;
    if (c.host) c.host.style.visibility = on ? 'visible' : 'hidden', c.host.style.display = on ? '' : 'none';
    if (!on) continue;
    c.tl.totalTime(Math.max(0, x), false);
    for (const e of c.timed) {
      const s = +e.dataset.start, d = e.dataset.duration ? +e.dataset.duration : 1e9;
      e.style.visibility = x >= s - 1e-6 && x < s + d - 1e-6 ? 'visible' : 'hidden';
    }
    if (c.host) for (const a of c.host.getAnimations({ subtree: true })) { try { a.pause(); a.currentTime = x * 1000; } catch {} }
  }
  L.V.forEach((v, i) => {
    let m = v._look;
    if (!urls[i]) { if (m) m.style.visibility = 'hidden'; v.style.setProperty('visibility', 'hidden', 'important'); return; }
    if (!m) { m = v._look = document.createElement('img'); m.style.pointerEvents = 'none'; m.decoding = 'sync'; v.parentNode.insertBefore(m, v.nextSibling); }
    const c = getComputedStyle(v);
    for (const p of ['object-fit', 'object-position', 'z-index', 'opacity', 'filter', 'mix-blend-mode', 'backdrop-filter', 'border-width', 'border-style', 'border-color', 'border-radius',
      'clip-path', 'mask-image', 'mask-size', 'mask-position', 'mask-repeat', 'transform', 'transform-origin', 'translate', 'rotate', 'scale']) m.style.setProperty(p, c.getPropertyValue(p));
    Object.assign(m.style, { position: 'absolute', inset: 'auto', left: v.offsetLeft + 'px', top: v.offsetTop + 'px', width: v.offsetWidth + 'px', height: v.offsetHeight + 'px', boxSizing: 'border-box', visibility: 'inherit' });
    v.style.setProperty('visibility', 'hidden', 'important');
    if (m.getAttribute('src') !== urls[i]) m.src = urls[i];
  });
  for (const i of document.images) if (L.seen.get(i) !== i.src) { L.seen.set(i, i.src); busy.push(i.decode().catch(() => 0)); }
  if (busy.length) await wait(Promise.all(busy));
  document.body.offsetHeight;
  if (document.fonts.status === 'loading') await wait(document.fonts.ready);
  await new Promise((r) => requestAnimationFrame(r));
}"""

# A video without a width or a height of its own takes the size of its file. Its file is not served here, so the browser would take 300 x 150:
# an empty poster of the right size tells it, for every rule of the page (height: auto, max-width, a grid)
SIZES = """async (sizes) => {
  await Promise.all(window.__look.V.map((v, i) => { if (!sizes[i] || !sizes[i][0]) return 0;
    const u = 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="' + sizes[i][0] + '" height="' + sizes[i][1] + '"/>'), p = new Image();
    p.src = u; v.poster = u; return p.decode().catch(() => 0); }));
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
}"""

BAD = """() => ({ images: Array.from(document.images).filter((i) => i.src && !i.naturalWidth).map((i) => i.getAttribute('src').slice(0, 120)),
  fonts: Array.from(document.fonts).filter((f) => f.status === 'error').map((f) => f.family + ' ' + f.weight) })"""


def _probe(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name,pix_fmt,width,height,sample_aspect_ratio,color_space,color_transfer:stream_tags=alpha_mode:stream_side_data=rotation:format=duration", "-of", "json", str(f)],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True)
    j = json.loads(r.stdout or "{}")
    s = (j.get("streams") or [{}])[0]
    alpha = (s.get("tags") or {}).get("alpha_mode") == "1"
    w, h, sar = int(s.get("width") or 0), int(s.get("height") or 0), re.match(r"(\d+):(\d+)$", s.get("sample_aspect_ratio") or "")
    if sar and int(sar.group(1)) and int(sar.group(2)):
        w = round(w * int(sar.group(1)) / int(sar.group(2)))
    turned = any(round(abs(float(d.get("rotation") or 0))) % 180 == 90 for d in s.get("side_data_list") or [])
    return dict(size=(h, w) if turned else (w, h), h=h, codec=s.get("codec_name") or "", matrix=s.get("color_space") not in (None, "", "unknown"),
                hdr=s.get("color_transfer") in ("smpte2084", "arib-std-b67"), dur=float((j.get("format") or {}).get("duration") or 0), vp9a=alpha and s.get("codec_name") == "vp9", alpha=alpha or bool(re.match(r"yuva|rgba|bgra|argb|abgr|gbrap", s.get("pix_fmt") or "")))


def grid(start, fps):
    """ffmpeg seek + filter so that picture n is the one on screen at start + n / fps, exactly (the last one that began by then).
    Returns (seek, pictures to drop at the start, filter)"""
    k = min(int(start * fps + 1e-6), max(1, int(fps / 2)))            # begins a little early: the picture on screen at `start` began before it
    return max(0., start - k / fps), k, f"setpts='PTS-max(1,0.0001/TB)',fps={fps:.8f}:round=up:start_time=0"


class Videos:
    """the pictures of a scene's videos at the asked times, one ffmpeg run for each video and row of times"""

    def __init__(self, project, folder, infos, times, notes):
        self.names, self.sizes, rows = [], [], []
        for t in times:                            # rows of evenly spaced times: a clip is one row, stills are rows of one
            r = rows[-1] if rows else None
            if r and (abs((t - r[-1]) - (r[1] - r[0])) < 1e-3 if len(r) > 1 else 0 < t - r[0] <= .1001):
                r.append(t)
            else:
                rows.append([t])
        for n, v in enumerate(infos):
            got = {}
            self.names.append(got)
            self.sizes.append(None)
            f = Path(project) / unquote(v["src"].split("?")[0]).lstrip("/")
            if not f.is_file():
                notes["lost"].append(v["src"] or "a video without a file")
                continue
            p = _probe(f)
            self.sizes[-1] = p["size"]
            if p["hdr"]:
                notes["short"].append(f"{v['src']} is HDR: its colours are only right in local_render.py, or after normalize_clips.py")
            for r, row in enumerate(rows):
                on = [t for t in row if v["start"] - 1e-6 <= t < v["end"] - 1e-6]
                if not on:
                    continue
                fps = (len(row) - 1) / (row[-1] - row[0]) / v["rate"] if len(row) > 1 else 25.
                src, last = max(0., (on[0] - v["start"]) * v["rate"] + v["from"]), max(0., p["dur"] - .15)
                over = src + (len(on) - 1) / fps - p["dur"]
                if over > .1:
                    notes["short"].append(f"{v['src']} ends {over:.1f} s before the scene is done with it: its last picture stays")
                seek, skip, vf = grid(min(src, last) if p["dur"] else src, fps)
                ext, pre = "png" if p["alpha"] else "jpg", f"v{n}_{r}"
                # the colours exactly as HyperFrames' render makes them. Its snapshot leaves the first line out: the browser then
                # reads the tags of the PNG and shows a video 3 to 10 levels darker than it is in the film
                vf += ("" if p["matrix"] else f",setparams=colorspace={'bt709' if p['h'] >= 720 and p['codec'] not in ('vp9', 'av1') else 'smpte170m'}")
                vf += ",setparams=color_primaries=bt709:color_trc=iec61966-2-1"
                vf += "" if p["alpha"] else ",scale=flags=neighbor+accurate_rnd,format=gbrp,scale=out_color_matrix=bt601:out_range=pc:flags=neighbor,format=yuvj420p"
                subprocess.run(FF + ["-threads", "4"] + (["-c:v", "libvpx-vp9"] if p["vp9a"] else []) + ["-ss", f"{seek:.6f}", "-i", str(f), "-an", "-sn", "-vf", vf,
                               "-frames:v", str(skip + len(on)), "-start_number", "0"] + (["-compression_level", "1"] if p["alpha"] else ["-q:v", "1", "-qmin", "1"]) +
                               [str(folder / f"{pre}_%05d.{ext}")], stdin=subprocess.DEVNULL)
                have = len(list(folder.glob(f"{pre}_*.{ext}")))
                if not have:
                    notes["lost"].append(f"{v['src']} (no picture at {src:.2f} s)")
                for j, t in enumerate(on):
                    if have:
                        got[t] = f"{pre}_{min(skip + j, have - 1):05d}.{ext}"

    def at(self, t):
        return [f"x/{g[t]}" if t in g else None for g in self.names]


class Job:
    """one stage to film: the times (seconds), and save(i, t, picture bytes) for each picture. After film(): `lost` names the files
    that did not load, `warn` script errors and videos that end too early, `loose` fonts without a file in the project"""

    def __init__(self, stage, times, save):
        self.stage, self.times, self.save, self.lost, self.warn, self.loose, self.seconds = stage, list(times), save, [], [], [], 0.


def film(jobs, kind="png", quality=95, lens=None, say=None):
    """takes the pictures of each Job in a kept browser. Raises RuntimeError when a scene cannot be shown"""
    own, lens = lens is None, lens or Lens()
    try:
        for q in jobs:
            for go in (1, 2):
                try:
                    _film(lens, q, kind, quality)
                    break
                except RuntimeError:
                    raise
                except Exception as e:  # noqa: BLE001        (the browser closed, hung or lost the page: once more in a new one)
                    if go == 2:
                        raise RuntimeError(f"{q.stage.name}: {str(e).splitlines()[0][:300]}") from e
                    print(f"{q.stage.name}: {str(e).splitlines()[0][:160]}: once more in a new browser", file=sys.stderr, flush=True)
                    lens.again()
            if say:
                say(q)
            lens.give_way()
    finally:
        if own:
            lens.close()
    return jobs


def _film(lens, q, kind, quality):
    st, t0, notes = q.stage, time.time(), dict(lost=[], short=[])
    tmp = Path(tempfile.mkdtemp(prefix="vsr_look_"))
    site = Site(st.project, tmp)
    try:
        site.html = st.html()
        g = lens.page(st.w, st.h)
        lens.errors.clear()
        g.goto(site.url + "page", wait_until="load", timeout=200000)
        got = g.evaluate(READY, [[s.id, a, d] for s, a, d, _ in st.clips])
        if got.get("error"):
            raise RuntimeError(f"{st.name}: {got['error']}" + (f" ({'; '.join(lens.errors[:2])})" if lens.errors else ""))
        q.loose = got["loose"]
        if not st.themed and got["bare"]:
            notes["short"].append(f"there is no theme.css in {st.project}, and no rule for {', '.join('.' + c for c in got['bare'][:8])}: sizes and places are WRONG in this look. "
                                  "Copy the pack's theme.css into the project")
        vids = Videos(st.project, tmp, got["videos"], q.times, notes) if got["videos"] else None
        if vids:
            g.evaluate(SIZES, vids.sizes)
        ask = {"format": kind, "captureBeyondViewport": False, "optimizeForSpeed": True}
        if kind == "jpeg":
            ask["quality"] = quality
        for i, t in enumerate(q.times):
            g.evaluate(SEEK, [t, vids.at(t) if vids else []])
            q.save(i, t, base64.b64decode(lens.cdp.send("Page.captureScreenshot", ask)["data"]))
            lens.beat = time.time()
        if g.evaluate("window.__videoDrawn"):
            raise RuntimeError(f"{st.name}: it holds {NOT_HERE}: only local_render.py shows it")
        bad = g.evaluate(BAD)
        q.lost = list(dict.fromkeys(site.missing + notes["lost"] + [x for x in bad["images"] if not any(x.endswith(m) for m in site.missing)] + [f"font {x}" for x in bad["fonts"]]))
        q.warn = list(dict.fromkeys(notes["short"])) + [f"script error: {e}" for e in dict.fromkeys(lens.errors)]
    finally:
        site.close()
        shutil.rmtree(tmp, ignore_errors=True)
    q.seconds = time.time() - t0


class Clip:
    """a video file fed picture by picture"""

    def __init__(self, path, fps, codec=("-c:v", "libx264", "-preset", "veryfast", "-crf", "14")):
        self.path, self.p = Path(path), None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.args = FF + ["-f", "image2pipe", "-c:v", "png", "-framerate", str(fps), "-i", "pipe:0", "-vf", f"pad=ceil(iw/2)*2:ceil(ih/2)*2,{TO709}", *codec, *BT709, "-threads", "4", str(self.path)]

    def add(self, i, _t, data):
        if i == 0:                                 # also when a scene is taken a second time
            if self.p:
                self.p.kill()
                self.p.wait()
            self.p = subprocess.Popen(self.args, stdin=subprocess.PIPE)
        self.p.stdin.write(data)

    def stop(self):
        p, self.p = self.p, None
        p.stdin.close()
        if p.wait():
            raise RuntimeError(f"ffmpeg could not write {self.path}")


# ------------------------------------------------------------------------------------------------- commands
def _font(size):
    from PIL import ImageFont
    try:
        return ImageFont.load_default(size)
    except TypeError:                              # an older Pillow has one small size only
        return ImageFont.load_default()


def tag(im, text, size=15):
    from PIL import ImageDraw
    d, f = ImageDraw.Draw(im), _font(size)
    d.rectangle((0, 0, d.textlength(text, font=f) + 10, size + 7), fill=(0, 0, 0))
    d.text((5, 2), text, fill=(255, 225, 0), font=f)
    return im


def said(q):
    for w in [f"DID NOT LOAD: {x}" for x in q.lost] + q.warn:
        print(f"  {q.stage.name}: {w}")
    if q.loose:
        print(f"  {q.stage.name}: no font file in the project for {', '.join(q.loose)}: this look uses the computer's own, the render may take another")


def _plain(sc):
    why = sc.needs_render()
    if why:
        print(f"  {sc.name}: it holds {why}, which a quick look may show wrong: check it with `compare.py device ... --full-path`")


def cmd_stills(a):
    from PIL import Image
    t0, jobs, pics, full, want = time.time(), [], {}, Path(a.full) if a.full else None, []
    if full:
        full.mkdir(parents=True, exist_ok=True)
    for x in a.scenes:
        name, _, ts = x.rpartition("@") if re.search(r"@[\d.,]+$", x) else (x, "", "")
        sc = Scene(a.project, name)
        d = sc.dur or 3.
        want.append((sc, [float(v) for v in ts.split(",") if v] or [round(min(.12, d / 4), 3), round(d / 2, 3), round(d - min(.12, d / 4), 3)]))
    cols = a.cols or min(5, max(2, max(len(t) for _, t in want)))
    for n, (sc, times) in enumerate(want):
        _plain(sc)

        def save(i, t, data, n=n, sc=sc):
            if full:
                (full / f"{sc.name}_{t:g}.png").write_bytes(data)
            im, w = Image.open(io.BytesIO(data)).convert("RGB"), 2000 // cols
            pics[(n, i)] = tag(im.resize((w, round(w * im.height / im.width)), Image.LANCZOS), f"{sc.name} {t:g}")
        jobs.append(Job(Stage(a.project, [sc]), times, save))
    film(jobs, say=said)
    sheet([pics[k] for k in sorted(pics)], cols, a.out)
    print(f"{a.out}: {len(pics)} stills of {len(jobs)} scenes in {time.time() - t0:.0f} s" + (f", full size in {full}" if full else ""))


def sheet(ims, cols, out):
    from PIL import Image
    w, h = ims[0].width, max(i.height for i in ims)
    s = Image.new("RGB", (w * min(cols, len(ims)), h * ((len(ims) + cols - 1) // cols)), (0, 0, 0))
    for k, im in enumerate(ims):
        s.paste(im, (k % cols * w, k // cols * h))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    s.save(out, quality=90)


def clip_record(sc, start, n, fps, path, q):
    """what a clip shows, next to it: compare.py diff reads the scene's sha1 from here"""
    return {"project": str(sc.project), "scene": {"id": sc.id, "rel": sc.file.relative_to(sc.project).as_posix() if sc.file.is_relative_to(sc.project) else str(sc.file),
                                                  "width": sc.w, "height": sc.h, "duration": sc.dur},
            "scene_sha1": sc.sha1, "start_s": start, "dur_s": round(n / fps, 4), "fps": fps, "frames": n, "size": [sc.w, sc.h], "clip": str(path),
            "seconds": round(q.seconds, 1), "seconds_per_frame": round(q.seconds / n, 3), "did_not_load": q.lost, "warnings": q.warn}


def cmd_clip(a):
    t0, jobs, total = time.time(), [], 0
    for x in a.scenes:
        spec, _, folder = x.partition("=")
        name, *rest = spec.split(":")
        sc = Scene(a.project, name)
        start = float(rest[0]) if rest and rest[0] else 0.
        dur = float(rest[1]) if len(rest) > 1 and rest[1] else None
        if dur is None:
            if sc.dur is None:
                sys.exit(f"{sc.name}: no length found: say {name}:0:SECONDS")
            dur = sc.dur - start
        n = max(1, int(round(dur * a.fps)))
        if not folder and not a.out:
            sys.exit("--out DIR is missing (or say ID=FOLDER)")
        c = Clip(Path(folder) / "clip.mp4" if folder else Path(a.out) / f"{sc.name}.mp4", a.fps)
        _plain(sc)
        q = Job(Stage(a.project, [sc]), [round(start + i / a.fps, 5) for i in range(n)], c.add)
        q.clip, q.start = c, start
        jobs.append(q)
        total += n

    def done(q):
        q.clip.stop()
        n, p = len(q.times), q.clip.path
        p.with_suffix(".json").write_text(json.dumps(clip_record(q.stage.scene, q.start, n, a.fps, p, q), indent=1), encoding="utf-8")
        print(f"{p}: {n} pictures in {q.seconds:.1f} s", flush=True)
        said(q)
    film(jobs, say=done)
    s = time.time() - t0
    print(f"{len(jobs)} clips, {total} pictures in {s:.0f} s ({s / total:.2f} s a picture)")


def seconds(t):
    """83.4, 1:23.4 or 1:01:23.4 -> seconds"""
    return sum(float(x) * 60 ** i for i, x in enumerate(reversed(str(t).split(":"))))


def moment(x):
    """FILE@time -> (file, seconds); without @ the start"""
    m = re.match(r"^(.*)@([\d:.]+)$", x)
    f, t = (m.group(1), seconds(m.group(2))) if m else (x, 0.)
    if not Path(f).is_file():
        sys.exit(f"{f} not found (say FILE.mp4@m:ss)")
    return f, t


def read_pairs(a):
    out = []
    for p in a.pair:
        if len(p) < 2:
            sys.exit("--pair needs REF.mp4@m:ss and OURS.mp4@s, then a label and / or a number of seconds")
        (r, rt), (o, ot) = moment(p[0]), moment(p[1])
        d, lab = a.seconds, ""
        for x in p[2:]:
            if re.fullmatch(r"\d+(\.\d+)?", x):
                d = float(x)
            else:
                lab = x
        out.append((r, rt, o, ot, lab or (Path(o).parent.parent.name if Path(o).name == "clip.mp4" else Path(o).stem), d))
    return out


def pull(video, start, n, fps, w, h):
    """n small pictures from `start`, each the one on screen at its instant, in one decode"""
    import numpy as np
    seek, skip, vf = grid(start, fps)
    r = subprocess.run(FF + ["-threads", "2", "-ss", f"{seek:.6f}", "-i", str(video), "-an", "-vf",
                             f"{vf},scale={w}:{h}:force_original_aspect_ratio=decrease:flags=area,pad={w}:{h}:-1:-1:0x303030,setsar=1", "-frames:v", str(skip + n),
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdin=subprocess.DEVNULL, capture_output=True)
    k = w * h * 3
    got = [np.frombuffer(r.stdout, np.uint8, k, j * k).reshape(h, w, 3) for j in range(skip, len(r.stdout) // k)][:n]
    return got + [None] * (n - len(got))           # past the end of the file: an empty place, not a repeated picture


def cmd_strips(a):
    from PIL import Image, ImageDraw
    P = read_pairs(a)
    c = a.cols or min(12, max(6, int(round(max(p[5] for p in P) * a.fps))))
    w = 1980 // c // 2 * 2
    h = round(w * 9 / 16 / 2) * 2
    with ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 4) // 2))) as ex:
        got = [[ex.submit(pull, f, t, max(1, round(d * a.fps)), a.fps, w, h) for f, t in ((r, rt), (o, ot))] for r, rt, o, ot, _, d in P]
        got = [(x.result(), y.result()) for x, y in got]
    head, blocks = 24, []
    for (r, rt, o, ot, lab, d), S2 in zip(P, got):
        n = len(S2[0])
        im = Image.new("RGB", (w * c, head + (n + c - 1) // c * (2 * h + 8)), (45, 45, 48))
        ImageDraw.Draw(im).text((6, 3), f"{lab}     theirs above, from {int(rt // 60)}:{rt % 60:05.2f}     ours below, from {ot:.2f} s     {a.fps:g} pictures a second", fill=(235, 235, 235), font=_font(15))
        for i in range(n):
            for k, S in enumerate(S2):
                p = Image.fromarray(S[i]) if S[i] is not None else Image.new("RGB", (w, h), (70, 25, 25))
                im.paste(tag(p, f"{i / a.fps:.2f}" if S[i] is not None else "end of file", 11), (i % c * w, head + i // c * (2 * h + 8) + k * h))
        blocks.append(im)
    s, y = Image.new("RGB", (blocks[0].width, sum(b.height for b in blocks))), 0
    for b in blocks:
        s.paste(b, (0, y))
        y += b.height
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    s.save(a.out, quality=92)
    print(f"{a.out}: {len(P)} pairs, {s.width} x {s.height}")


def cmd_pairs(a):
    from PIL import Image, ImageDraw
    P, out = read_pairs(a), Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="vsr_pairs_"))

    def one(k):
        r, rt, o, ot, lab, d = P[k]
        left = max(.2, _probe(o)["dur"] - ot)
        if d and d < left - .05:
            print(f"look  {lab or Path(o).name}: shown for {d:g} s, our clip goes on for {left - d:.1f} s more: leave the number away to show it to its end")
        d = min(d or left, left)
        bar = Image.new("RGB", (1920, 80), (16, 16, 16))
        dr = ImageDraw.Draw(bar)
        dr.text((24, 22), a.names[0], fill=(255, 255, 255), font=_font(32))
        dr.text((984, 22), a.names[1] + (f"  -  {lab}" if lab else ""), fill=(255, 255, 255), font=_font(32))
        bar.save(tmp / f"{k}.png")
        fit = f"fps={a.fps:g},scale=960:540:force_original_aspect_ratio=decrease,pad=960:540:-1:-1,setsar=1"
        g = f"[1:v]{fit}[a];[2:v]{fit}[b];[a][b]hstack,format=rgb24[p];[0:v]setsar=1,format=rgb24[t];[t][p]vstack,tpad=stop_mode=clone:stop_duration={a.hold},{TO709}[o]"
        e = subprocess.run(FF + ["-loop", "1", "-framerate", f"{a.fps:g}", "-t", f"{d:.3f}", "-i", str(tmp / f"{k}.png"), "-ss", f"{rt:.3f}", "-t", f"{d:.3f}", "-i", r, "-ss", f"{ot:.3f}",
                                 "-t", f"{d:.3f}", "-i", o, "-filter_complex", g, "-map", "[o]", "-an", "-c:v", "libx264", "-crf", "19", "-preset", "veryfast", *BT709, "-threads", "2",
                                 str(tmp / f"{k}.mp4")], stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
        if e.returncode:
            raise RuntimeError(f"{lab}: {e.stderr[-400:]}")
    try:
        with ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 4) // 2))) as ex:
            list(ex.map(one, range(len(P))))
        (tmp / "list.txt").write_text("".join(f"file '{k}.mp4'\n" for k in range(len(P))), encoding="utf-8")
        subprocess.run(FF + ["-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"), "-c", "copy", "-movflags", "+faststart", str(out)], stdin=subprocess.DEVNULL, check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{out}: {len(P)} pairs, {_probe(out)['dur']:.1f} s, {out.stat().st_size / 1e6:.1f} MB")


def cmd_close(_a):
    n = 0
    for d in sorted(_home().glob("b*")):
        if _keeper_lives(d):
            f = _lock(d / "slot.lock")
            if not f:
                print(f"{d.name}: at work, left open")
                continue
            n += _shut(d)
            f.close()
    print(f"{n} kept browser(s) closed")


def main():
    if len(sys.argv) > 3 and sys.argv[1] == "_keep":
        return _keeper(sys.argv[2], float(sys.argv[3]))
    priority.apply()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("stills", help="stills of many scenes on one sheet")
    s.add_argument("project")
    s.add_argument("scenes", nargs="+", metavar="ID@t1,t2")
    s.add_argument("--out", required=True, help="the sheet (.jpg)")
    s.add_argument("--cols", type=int, default=0)
    s.add_argument("--full", metavar="DIR", help="also every still at full size (PNG)")
    c = sp.add_parser("clip", help="every picture of one or many scenes, as video")
    c.add_argument("project")
    c.add_argument("scenes", nargs="+", metavar="ID[:from[:seconds]][=FOLDER]")
    c.add_argument("--out", metavar="DIR", help="DIR/<ID>.mp4 for the scenes without a folder of their own")
    c.add_argument("--fps", type=float, default=30.)
    warn = "Start well BEFORE the effect starts (0.5 s or more, on both sides): a strip that starts inside a slow entrance makes it look like a cut."
    for name, text in (("strips", "theirs over ours, picture by picture"), ("pairs", "a side by side video, theirs left")):
        x = sp.add_parser(name, help=text, description=f"{text}. {warn}")
        x.add_argument("--pair", action="append", nargs="+", required=True, metavar="X", help="REF.mp4@m:ss.s OURS.mp4@s [LABEL] [SECONDS]; give it once for each device")
        x.add_argument("--seconds", type=float, default=2. if name == "strips" else 0., help="length of a pair without a number of its own" + ("" if name == "strips" else " (default: our clip to its end)"))
        x.add_argument("--fps", type=float, default=10. if name == "strips" else 25.)
        x.add_argument("--out", required=True)
        if name == "strips":
            x.add_argument("--cols", type=int, default=0, help="pictures a row")
        else:
            x.add_argument("--names", nargs=2, default=["The channel", "Ours"])
            x.add_argument("--hold", type=float, default=.5, help="seconds the last picture stays")
    sp.add_parser("close", help="close the kept browsers now")
    a = ap.parse_args()
    try:
        dict(stills=cmd_stills, clip=cmd_clip, strips=cmd_strips, pairs=cmd_pairs, close=cmd_close)[a.cmd](a)
    except RuntimeError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
