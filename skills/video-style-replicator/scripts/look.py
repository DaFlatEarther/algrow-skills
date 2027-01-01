#!/usr/bin/env python3
"""
look.py - quick looks at a pack or a film project: stills, clips and strips in seconds instead of minutes.

    python look.py stills PROJECT ID@0.2,1.0,2.4 ID2@0.5 ... --out sheet.jpg [--cols 4] [--full DIR]
    python look.py stills PROJECT --changed [ID or start of IDs ...] --out sheet.jpg    -> only what changed since its last still
    python look.py clip   PROJECT ID ID2:0.5:1.2 ... --out DIR [--fps 30]        -> DIR/<ID>.mp4 + DIR/<ID>.json
    python look.py clip   PROJECT ID=style/proof/D07/ours ...                   -> style/proof/D07/ours/clip.mp4 + clip.json
    python look.py strips --pair REF.mp4@13:54.0 OURS.mp4@0 D07 --pair ... --seconds 2 --fps 10 --out sheet.jpg
    python look.py pairs  --pair REF.mp4@13:54.0 OURS.mp4@0 "D07 Button" --pair ... --out pairs.mp4
    python look.py close                                                         -> closes the kept browsers now

PROJECT  a style pack (style/pack) or a film project: a folder with compositions/<ID>.html. The start of a name is enough
         when only one scene has it. Nothing is copied and nothing is written into the project.
stills   ID@t1,t2 in seconds of the scene; without @ the entrance, the middle and the exit. One sheet for all of them;
         --full DIR also writes each one as a full size PNG. A scene that cannot be shown is named at the end (exit 1), the
         others are on the sheet. ID@events takes the moments that matter: 0.1 s after each thing that appears, is uncovered,
         changes or lands, and 0.3 s before the end, 6 at most (read from the page itself, whatever wrote the scene).
         --changed  the FIRST LOOK after writing or correcting: the scenes whose text, pictures, clips or theme changed since
         their last still, at those moments. Several builders: each gives the start of its own ids (`--changed b c0`).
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
machine). How many work at a time is said by the switch and the free memory (lib/priority.py, browsers()): one budget for everything.
STILLS have a browser of their own with up to 6 tabs, one for each caller and two for one alone ($VSR_STILL_TABS): they never wait for
a clip or a film, and 24 stills of 8 scenes take 3 to 8 seconds, also with four callers at once. The pictures of clips are kept once
decoded (600 MB at most, in the temporary folder). While fast_render.py has something to film, it keeps its own browsers (priority.cameras: 4 of 6 with the
full switch) and stills have the rest (4 tabs beside them); what one of them does not use the other one takes.
A FILM (a project with build/shots) has one server for them (lib/film_server.py): the first asker starts it, 15 minutes without a question end it.
It holds one browser with 5 tabs (3 under 24 GB of memory), the decoded clip pictures and every still already made, so an unchanged scene costs nothing. The page
of a scene is opened once for its still, its late texts and its events. Short orders go first, and a newer order of the same --out replaces what the
older one had not begun. When it cannot start, the old way answers; VSR_SERVER=0 always takes the old way.
A place is taken for one scene, not for a whole job: a long list lets the others in between two scenes. A kept
browser closes by itself after 10 minutes without work ($VSR_BROWSER_IDLE, seconds), and one that stops answering is
closed and started again.
The browser is HyperFrames' own Chrome when it is there (the same letters as in the render), else the installed one
($VSR_CHROME names another). Needs ffmpeg, Pillow, and Python playwright for clips. fast_render.py films a whole film the same way.
"""
import sys
from pathlib import Path

if __name__ == "__main__" and sys.argv[1:2] == ["stills"]:          # a film has one server for its stills: this small part only asks it (lib/film_server.py)
    sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
    import film_server
    for _s in (sys.stdout, sys.stderr):
        _s.reconfigure(encoding="utf-8", errors="replace")
    _r = film_server.cli_stills(sys.argv[2:])
    if _r is not None:
        sys.exit(_r)

import argparse
import atexit
import base64
import hashlib
import heapq
import io
import json
import mimetypes
import os
import re
import secrets
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import urllib.request
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import cdp_direct  # noqa: E402
import film_rate  # noqa: E402
import film_server  # noqa: E402
import priority  # noqa: E402
import tabs  # noqa: E402

FF = ["ffmpeg", "-v", "error", "-nostdin", "-y"]
IDLE = float(os.environ.get("VSR_BROWSER_IDLE") or 600)
ENGINE = 3                                        # raise it when the pictures themselves change: finished pieces of a film are then made again
STUCK = 240                                       # one picture that takes longer than this: the browser hangs
CANVAS = re.compile(r"\b(drawImage|texImage2D|texSubImage2D|VideoTexture)\s*\(")
STILLS, TABS = "s0", 6                            # the browser that only takes stills, and how many tabs it has at most
HIDDEN = 0x08000000 if os.name == "nt" else 0     # no console window for a helper
# rgb pictures -> the matrix every HD player and every channel uses, and the file says so
BT709 = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
TO709 = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"


def outside():
    """the ffmpeg of this program does not stand in the queue of the other jobs (scripts/bin, the common gate), from whichever shell it is started: single pictures
    and short decodes, and somebody waits for them"""
    os.environ["VSR_GATE"] = "off"
    gate, old = os.path.normcase(str(Path(__file__).resolve().parent / "bin")), os.environ.get("PATH", "")
    os.environ["PATH"] = os.pathsep.join(x for x in old.split(os.pathsep) if os.path.normcase(os.path.normpath(x or ".")) != gate)
    if not shutil.which("ffmpeg"):
        os.environ["PATH"] = old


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


def _held(path):
    """does somebody work at this place?"""
    if not path.exists():
        return False
    f = _lock(path)
    if f:
        f.close()
    return not f


def filming():
    """how many browsers of films (fast_render.py) have something to film just now"""
    n = 0
    for f in _home().glob("film_*"):
        try:
            old = time.time() - f.stat().st_mtime
            n += old < 7
            if old > 3600:                         # of a film that was killed
                f.unlink()
        except OSError:
            pass
    return n


def at_work():
    """(browsers that make films and clips, tabs that take stills) just now"""
    return sum(_held(d / "slot.lock") for d in _home().glob("b[0-9]*")), looking()


def share():
    """(browsers for films and clips, tabs for stills) that may work at once now: the budget of the machine (priority.browsers), dealt out. The camera keeps
    its own number (priority.cameras) as long as it has pieces to film, two tabs count as one browser, and what one side leaves the other one uses"""
    films, stills = at_work()
    stills = (stills + 1) // 2
    n = priority.browsers(films + stills)
    cam = min(n, max(priority.cameras(), (n + 1) // 2))
    return max(cam, n - stills), max(1, 2 * (n - min(cam, filming())))


def places(most=8):
    """how many of the browsers for films and clips may work at once on this machine"""
    return min(most, share()[0])


def chrome_path():
    """the browser HyperFrames renders with, so that a look and the render draw the same letters; else an installed one"""
    named = os.environ.get("HYPERFRAMES_BROWSER_PATH")
    if named and not Path(named).exists():
        sys.exit(f"no browser to look with: {named} doesn't exist. Run the setup again; no other browser is used")
    if named:
        return named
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
            priority.before_end(p.pid)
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


FAT = float(os.environ.get("VSR_BROWSER_GB") or 1.8)


def _fat(pid):
    """a kept browser that has grown over FAT GB is closed as soon as nobody films with it; the next call starts a fresh one in a second"""
    try:
        import psutil
        me = psutil.Process(pid)
        return sum(x.memory_info().rss for x in [me, *me.children(recursive=True)]) > FAT * 2 ** 30
    except Exception:                                             # noqa: BLE001  no psutil, or it has just gone
        return False


def _keeper(d, idle):
    """the small process that owns one kept browser: starts it, keeps it awake, closes it when nobody has used it for a
    while or when somebody asks (the file `stop`). It holds keeper.lock for as long as the browser lives"""
    d = Path(d)
    mine = _lock(d / "keeper.lock")
    if not mine:
        return
    priority.apply(None if d.name == STILLS or d.name.startswith("sp_") else priority.first() if d.name.startswith("sv_") else priority.camera())          # sv_: the stills of a film's server, writers wait for them
    for n in ("port", "stop"):
        (d / n).unlink(missing_ok=True)
    for old in d.glob("profile_*"):
        shutil.rmtree(old, ignore_errors=True)
    prof = d / f"profile_{int(time.time())}"
    p = subprocess.Popen(
        [chrome_path(), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={prof}", "--no-first-run", "--no-default-browser-check",
         "--window-size=1920,1080", "--hide-scrollbars", "--mute-audio", "--force-color-profile=srgb", "--force-device-scale-factor=1",
         "--font-render-hinting=none", "--enable-webgl", "--ignore-gpu-blocklist", *_gpu(),
         "--disable-frame-rate-limit", "--disable-gpu-vsync",          # a picture otherwise waits for four beats of the screen, 65 ms in which nothing is done
         "--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
         "--disable-background-networking", "--disable-extensions", "--disable-sync", "--disable-component-update", "--disable-hang-monitor",
         "--disable-ipc-flooding-protection", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required",
         "--disable-features=CalculateNativeWinOcclusion,Translate,BackForwardCache,IntensiveWakeUpThrottling"]
        + os.environ.get("VSR_CHROME_ARGS", "").split()                  # to try something out
        + ([] if os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") else ["--no-proxy-server"])      # no search for a proxy before the first page
        + (["--no-sandbox"] if sys.platform.startswith("linux") else []) + ["about:blank"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=HIDDEN, start_new_session=os.name != "nt")
    priority.end_with_me(p)                                                   # a keeper that is stopped from outside takes its browser with it
    table = priority.POWERS if d.name == STILLS or d.name.startswith("sp_") else priority.FIRST if d.name.startswith("sv_") else priority.CAMERA
    priority.guard_tree(p, every=1, want=lambda: priority.of_now(table))      # a kept browser follows the power switch: one of the last film stood above everything after the switch was turned down
    said = False
    hold = []
    import host
    app = host.owner()
    next_ = time.time() + 5
    try:
        while p.poll() is None and not (d / "stop").exists() and not host.gone(app):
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
            if still > idle or (said and time.time() > next_ and _fat(p.pid)):      # large maps and 3D stay in the memory of the card's process: 2.6 GB after half an hour
                hold = _all(d)                     # nobody can start a job on it while it closes
                if hold:
                    break
            if time.time() > next_:
                next_ = time.time() + 5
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
        for f in hold:
            f.close()


def _slots(d):
    """the locks of a browser's places: one for clips and films, one for each tab of the browser for stills"""
    return [d / f"tab{k}.lock" for k in range(TABS)] if d.name[:1] == "s" else [d / "slot.lock"]


def _all(d):
    """every place of this browser, locked, or [] when somebody works on one"""
    got = []
    for x in _slots(d):
        f = _lock(x)
        if not f:
            for g in got:
                g.close()
            return []
        got.append(f)
    return got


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


KEEP = None                                       # a program that keeps its browser itself, so that it ends with it, puts its own start here (lib/proof_desk.py)


def _start(d):
    """the port of this place's browser: the kept one when it answers, else a new one"""
    port = _answers(d) or (_keeper_lives(d) and (time.sleep(2) or _answers(d, 10)))
    if port:
        return port
    if _keeper_lives(d) and not _shut(d):
        raise RuntimeError("a kept browser hangs and does not close")
    (d / "used").touch()
    if KEEP:
        KEEP(d)
    else:
        cmd = [sys.executable, str(Path(__file__).resolve()), "_keep", str(d), str(IDLE)]
        film_server.alone(cmd, d, d / "keeper.log", "w")
    t0 = time.time()
    while time.time() - t0 < 180:
        port = _answers(d)
        if port:
            return port
        time.sleep(.2)
    raise RuntimeError("Chrome did not start: " + _read(d / "keeper.log")[-400:])


class Lens:
    """a place at one of the kept browsers, with its one page. `page()` takes a place (waits for one), `give_way()` between
    two scenes frees it when somebody waits, `close()` frees it at the end. A film asks `turn()` before each piece, and says with
    `wants` that it has something to film: then stills leave it its half of the machine"""

    def __init__(self):
        self.home, self.f, self.d, self.pw, self.b, self.g, self.cdp = _home(), None, None, None, None, None, None
        self.me, self.beat, self.on = self.home / f"wait_{os.getpid()}_{secrets.token_hex(3)}", 0., True
        self.errors, self.wants, self.sign = [], False, self.home / f"film_{os.getpid()}_{secrets.token_hex(3)}"
        threading.Thread(target=self._watch, daemon=True).start()

    def _watch(self):
        """a browser that hangs would hold the job for ever: closing it makes the call in progress fail, and film() goes again"""
        while self.on:
            time.sleep(2)
            if self.wants and self.on:
                self.sign.touch()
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

    def want(self, yes):
        """is there something to film?"""
        if yes and not self.wants:
            self.sign.touch()
        self.wants = yes
        if not yes:
            self.sign.unlink(missing_ok=True)

    def turn(self, most=99):
        """may this browser film the next piece? It keeps its place while that is inside today's share() and `most`, the number the camera allows itself just now, else it gives it back, and closes
        its browser when memory is short. Without a place: takes a free one, or says no after a second. It asks nobody to give way, as a waiting clip does"""
        n = min(places(), most)
        if self.f and int(self.d.name[1:]) >= n:
            if (priority.spare() or 0) < 0:
                self.again()
            self._leave()
        return bool(self.f) or self._place(1., n)

    def _place(self, most=None, n=None):
        """a free place; `most`: seconds to wait for it; n: how many places count, else places()"""
        t0, said = time.time(), False
        while True:
            ds = [self.home / f"b{k}" for k in range(places() if n is None else n)]
            for d in sorted(ds, key=lambda d: (d != self.d, not (d / "port").exists())):    # one that is open already comes first
                d.mkdir(exist_ok=True)
                f = _lock(d / "slot.lock")
                if f:
                    self.me.unlink(missing_ok=True)
                    self.f, self.d = f, d
                    if said:
                        print(f"(waited {time.time() - t0:.0f} s for a browser)", file=sys.stderr, flush=True)
                    return True
            if most is not None:
                if time.time() - t0 > most:
                    return False
                time.sleep(.2)
                continue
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
            port = _start(self.d)
            self.b = self.pw.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=90000)
            c = self.b.contexts[0] if self.b.contexts else self.b.new_context()
            self.g = c.pages[0] if c.pages else c.new_page()          # one page, used again: a new one can cost seconds
            self.g.on("pageerror", lambda e: self.errors.append(str(e)[:300]))
            self.cdp = cdp_direct.wrap(c.new_cdp_session(self.g), port)      # the same picture, byte for byte, in half the time
        self.g.set_viewport_size({"width": int(w), "height": int(h)})
        self.beat = time.time()
        (self.d / "used").touch()
        return self.g

    def _leave(self):
        """our settings of the page go when we disconnect, so this comes before the place is free for the next one"""
        self.beat = 0
        for act in (lambda: self.g and self.g.goto("about:blank", timeout=10000), lambda: self.cdp and self.cdp.detach(), lambda: self.b and self.b.close()):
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
        self.want(False)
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
    for d in sorted(_home().glob("b[0-9]*")):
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


def still_places():
    """how many tabs may take stills at once: $VSR_STILL_TABS, else by the budget (share()), the processor and the free memory (about 0.3 GB each)"""
    env = (os.environ.get("VSR_STILL_TABS") or "").strip()
    if env.isdigit() and int(env) > 0:
        return min(TABS, int(env))
    if priority.power() == "light" or priority.short():                      # under the floor of the memory nothing is added
        return 1
    n = min(TABS, max(2, (os.cpu_count() or 4) // 3), share()[1])
    d, gb = _home() / STILLS, _free_gb()
    if gb is None:
        return min(n, 2)
    return max(1, min(n, int((gb - 1.5) / .3) + (len(list(d.glob("tab*.id"))) if (d / "port").exists() else 0)))


def looking():
    """how many stills are being taken on this machine right now"""
    return sum(_held(x) for d in _home().glob("s[0vp]*") for x in _slots(d))


_WAITED = []


@atexit.register
def _waited():
    """the last line of a call that had to queue: twelve writers may ask at once, they share the few tabs of one browser"""
    if _WAITED:
        n, end = 0., 0.
        for a, b in sorted(_WAITED):
            n, end = n + max(0., b - max(a, end)), max(b, end)
        print(f"waited {n:.0f} s for a place at the browser for stills", file=sys.stderr, flush=True)


class Desk:
    """a place for stills: one tab of a browser of their own, so a look never waits for a clip or a film. The same use as Lens"""

    def __init__(self, d=None):
        """d: the browser of a film's server, with places only for that server"""
        self.home, self.d, self.f, self.k, self.g, self.cdp, self.beat, self.errors, self.own = _home(), d or _home() / STILLS, None, 0, None, None, 0., [], bool(d)
        self.me = self.home / f"looks_{os.getpid()}_{secrets.token_hex(3)}"
        self.d.mkdir(exist_ok=True)

    def waiting(self):
        now = time.time()
        for f in self.home.glob("looks_*") if not self.own else ():
            try:
                if f != self.me and now - f.stat().st_mtime < 3:
                    return True
            except OSError:
                pass
        return False

    def place(self, wait=True):
        t0, said = time.time(), False
        while not self.f:
            slots = _slots(self.d)[:still_places()]
            for k, x in sorted(enumerate(slots), key=lambda kx: (kx[0] != self.k, not (self.d / f"tab{kx[0]}.id").exists())):
                self.f = _lock(x)
                if self.f:
                    self.k = k
                    break
            else:
                if not wait:
                    return False
                if not self.own:
                    self.me.touch()
                if not said and time.time() - t0 > 3:
                    said = True
                    print(f"waiting: {len(slots)} places for stills, all at work", file=sys.stderr, flush=True)
                time.sleep(.03)
        self.me.unlink(missing_ok=True)
        if said:
            _WAITED.append((t0, time.time()))
        return True

    def page(self, w=1920, h=1080):
        if self.g is None:
            self.place()
            mine = self.d / f"tab{self.k}.id"
            (self.d / "used").touch()
            one = None
            while not one:                         # one after the other: two would start two browsers, or take the same tab
                one = _lock(self.d / "start.lock") or time.sleep(.03)
            try:
                port = _start(self.d)
                there = [x["id"] for x in tabs.ask(port, "json/list") if x.get("type") == "page"]
                if _read(mine).strip() not in there:
                    taken = {_read(x).strip() for x in self.d.glob("tab*.id")}
                    free = [x for x in there if x not in taken]
                    mine.write_text(free[0] if free else tabs.window(port), encoding="utf-8")
            finally:
                one.close()
            self.g = self.cdp = tabs.Tab(port, _read(mine).strip(), self.errors, STUCK / 2)
        self.g.size(w, h)
        (self.d / "used").touch()
        return self.g

    def _leave(self):
        if self.g:
            try:
                self.g.goto("about:blank", timeout=10000)
            except Exception:  # noqa: BLE001
                pass
            self.g.detach()
            self.g = self.cdp = None
        if self.f:
            (self.d / "used").touch()
            self.f.close()
            self.f = None

    def give_way(self):
        if self.f and self.waiting():
            self._leave()
            time.sleep(.08)

    def again(self):
        """after a failure: this tab is closed, the next page() gets a new one, and a new browser when it does not answer"""
        if self.g:
            self.g.detach()
        self.g = self.cdp = None
        mine, port = self.d / f"tab{self.k}.id", _answers(self.d, 10)
        try:
            tabs.ask(port, f"json/close/{_read(mine).strip()}") if port else _shut(self.d)
        except OSError:
            pass
        mine.unlink(missing_ok=True)

    def close(self):
        self._leave()
        self.me.unlink(missing_ok=True)


# ------------------------------------------------------------------------------------------------- the project as a page
class Site:
    """the project over http, for this machine only: a scene finds its files the way it does in a render, and nothing has to be
    copied. It remembers the files a scene asked for in vain. keep: one site for many scenes (film_server.py): the browser keeps fonts and pictures and only asks
    whether they are still the same"""

    def __init__(self, project, extra, keep=False):
        self.root, self.html, self.missing, self.key = Path(project).resolve(), "", [], secrets.token_hex(6)
        self.show(extra)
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
                if not keep:
                    return self.send(200, f.read_bytes(), kind, "max-age=600")
                st = f.stat()
                tag = f'"{st.st_size:x}-{st.st_mtime_ns:x}"'
                same = self.headers.get("If-None-Match") == tag
                self.send(304 if same else 200, b"" if same else f.read_bytes(), kind, "no-cache", tag)

            def send(self, code, data, kind, cache, tag=None):
                self.send_response(code)
                if tag:
                    self.send_header("ETag", tag)
                if code != 304:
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

    def show(self, extra):
        """the next scene: its own files (x/...) lie in `extra`"""
        self.extra, self.missing = Path(extra).resolve(), []
        return self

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


# while a scene is filmed: the canvas calls that are given a video leave a note, and once the page is READY nothing runs by itself. gsap asks for the next frame
# for ever, which kept four processor cores busy in every browser; a page that draws in such frames gets one beat for each picture
GUARD = """<script>(()=>{const R=window.requestAnimationFrame.bind(window);let Q=[];window.__raf=R;window.requestAnimationFrame=(f)=>window.__held?Q.push(f):R(f);
window.__beat=()=>{const q=Q;Q=[];for(const f of q)f(performance.now())};
const seen=(P,n)=>{const f=P&&P.prototype[n];if(f)P.prototype[n]=function(...a){if(a.some((x)=>x instanceof HTMLVideoElement))window.__videoDrawn=1;return f.apply(this,a)}};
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
  // every font of the page now: a canvas asks for its font only when it writes, and the first picture then showed another one
  const later = Array.from(document.fonts).filter((f) => f.status === 'unloaded');
  if (later.length) await wait(Promise.all(later.map((f) => f.load().catch(() => 0))), 30000);
  window.__spare = new Set(document.querySelector('canvas') ? [] : later);
  await wait(Promise.all(Array.from(document.images).map((i) => i.decode().catch(() => 0))), 30000);
  const T = window.__timelines || {}, L = window.__look = { seen: new WeakMap(), C: [], V: [], raf: Array.from(document.scripts).some((s) => !s.src && !/__videoDrawn/.test(s.textContent) && /requestAnimationFrame|setAnimationLoop/.test(s.textContent)) }, out = { videos: [], loose: [] };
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
  L.info = out.videos;
  // the classes of the scene that no rule on this page names: without theme.css a clip of the class "full" is a small strip
  const rules = [], read = (L) => { for (const r of L) { if (r.selectorText) rules.push(r.selectorText); if (r.cssRules) read(r.cssRules); } };
  for (const s of document.styleSheets) try { read(s.cssRules); } catch {}
  const all = rules.join(' ') + ' ' + Array.from(document.scripts).map((s) => s.src ? '' : s.textContent).join(' '), bare = new Set();
  for (const e of document.querySelectorAll('[data-look] [class]')) for (const c of e.classList) if (c !== 'clip' && !new RegExp('\\\\.' + c.replace(/[^\\w-]/g, '.') + '(?![\\\\w-])').test(all)) bare.add(c);
  out.bare = Array.from(bare);
  window.__held = true;
  return out;
}"""

# WHAT A PICTURE IS MADE OF, as one short number, read from the page after SEEK: every element that shows, its attributes, text and place, and the date of its
# files. The same number = the same picture: a changed scene is filmed again only where it differs, and a picture that stands is not taken twice. What cannot be
# read from the page (a canvas, a scene that draws in frames of its own) counts as another picture at every moment
STATE = """([files, texts]) => {
  const L = window.__look, memo = new Map(), all = /assets\\/[^\\s"'()<>\\\\?#&;]+/g;
  const num = (s) => { let m = s.length > 160 ? memo.get(s) : 0; if (m) return m; let a = 0x811c9dc5, b = 5381;
    for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); a = Math.imul(a ^ c, 16777619); b = (Math.imul(b, 33) + c) | 0; }
    m = (a >>> 0).toString(36) + '.' + (b >>> 0).toString(36); if (s.length > 160) memo.set(s, m); return m; };
  const dated = (v) => { let o = ''; if (v.indexOf('assets/') >= 0) for (const m of v.matchAll(all)) o += files[m[0]] || '?'; return o; };
  let css = ''; for (const s of document.styleSheets) try { for (const r of s.cssRules) css += r.cssText; } catch {}
  const data = /\\[data-|attr\\(/.test(css), solid = new Set(['defs', 'filter', 'mask', 'clippath', 'lineargradient', 'radialgradient', 'pattern', 'symbol', 'marker']);
  const odd = /insertRule|adoptedStyleSheets|attachShadow|scrollTop|scrollLeft|scrollTo|scrollBy|Math\\.random|Date\\.now|performance\\.now/;
  L.C.forEach((c, k) => { c.free = L.raf || odd.test(Array.from((c.host || document).querySelectorAll('script')).map((s) => s.textContent).join(' ')); c.text = texts[k]; });
  L.state = (t) => {
    const out = [], q = (v) => Math.round(v * 50);
    const walk = (e, c, x) => {
      const n = e.nodeName.toLowerCase();
      if (n === 'script' || n === 'template' || e._isLook) return;
      if (n === 'style') { out.push(num(e.textContent), dated(e.textContent)); return; }
      if (solid.has(n)) { const h = e.outerHTML; out.push(num(h), dated(h)); return; }
      const s = getComputedStyle(e);
      if (s.display === 'none' || s.opacity === '0') return;
      const shown = s.visibility !== 'hidden', r = e.getBoundingClientRect();
      if (n === 'canvas' || n === 'iframe' || n === 'object' || n === 'embed') out.push(c.text, x);
      out.push(n, shown ? 1 : 0, q(r.left), q(r.top), q(r.right), q(r.bottom));
      if (n === 'video') {
        const i = L.V.indexOf(e), v = L.info[i];
        if (v && t >= v.start - .002 && t < v.end - .002) out.push(v.src, dated(v.src), ((t - v.start) * v.rate + v.from).toFixed(4), e.className, e.style.cssText.replace(/visibility:[^;]*;?/g, ''));
        return;
      }
      for (const a of e.attributes) if (data || !a.name.startsWith('data-')) out.push(a.name, num(a.value), dated(a.value));
      for (const d of e.childNodes) if (d.nodeType === 1) walk(d, c, x); else if (d.nodeType === 3 && shown && d.nodeValue.trim()) out.push(d.nodeValue);
    };
    for (const c of L.C) {
      const x = t - c.start;
      if (!(x > -.002 && x < c.dur - .002)) continue;
      if (c.free || (c.host || document.body).getAnimations({ subtree: true }).length) out.push(c.text, x.toFixed(4));
      walk(c.host || document.body, c, x.toFixed(4));
    }
    return num(out.join('|'));
  };
}"""

# One picture: every scene's timeline at t, timed layers on or off, the video pictures of that instant in the place of their
# videos (what the render does too), then everything that is still loading.
SEEK = """async ([t, urls]) => {
  const L = window.__look, wait = (p) => Promise.race([p, new Promise((r) => setTimeout(r, 15000))]), busy = [];
  for (const c of L.C) {
    const x = t - c.start, on = x > -.002 && x < c.dur - .002;
    if (c.host) c.host.style.visibility = on ? 'visible' : 'hidden', c.host.style.display = on ? '' : 'none';
    if (!on) continue;
    c.tl.totalTime(Math.max(0, x), false);
    for (const e of c.timed) {
      const s = +e.dataset.start, d = e.dataset.duration ? +e.dataset.duration : 1e9;
      e.style.visibility = x >= s - .002 && x < s + d - .002 ? 'visible' : 'hidden';
    }
    if (c.host) for (const a of c.host.getAnimations({ subtree: true })) { try { a.pause(); a.currentTime = x * 1000; } catch {} }
  }
  L.V.forEach((v, i) => {
    let m = v._look;
    if (!urls[i]) { if (m) m.style.visibility = 'hidden'; v.style.setProperty('visibility', 'hidden', 'important'); return; }
    if (!m) { m = v._look = document.createElement('img'); m._isLook = true; m.style.pointerEvents = 'none'; m.decoding = 'sync'; v.parentNode.insertBefore(m, v.nextSibling); }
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
  if (L.raf) { window.__beat(); await new Promise((r) => window.__raf(r)); }          // the screenshot asks for a frame of its own; only a page that draws in one needs another
  return L.state ? L.state(t) : '';
}"""

# A video without a width or a height of its own takes the size of its file. Its file is not served here, so the browser would take 300 x 150:
# an empty poster of the right size tells it, for every rule of the page (height: auto, max-width, a grid)
SIZES = """async (sizes) => {
  await Promise.all(window.__look.V.map((v, i) => { if (!sizes[i] || !sizes[i][0]) return 0;
    const u = 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="' + sizes[i][0] + '" height="' + sizes[i][1] + '"/>'), p = new Image();
    p.src = u; v.poster = u; return p.decode().catch(() => 0); }));
  const next = window.__raf || requestAnimationFrame;
  await new Promise((r) => next(() => next(r)));
}"""

# which videos can be seen at this moment (their own visibility is ours): not see-through, not hidden with their layer, on the picture or near it
SEEN = """() => window.__look.V.map((v) => {
  let o = 1;
  for (let e = v; e && e.nodeType === 1; e = e.parentElement) { const c = getComputedStyle(e); if (c.display === 'none' || (e !== v && e === v.parentElement && c.visibility === 'hidden')) return false; o *= +c.opacity; }
  const r = v.getBoundingClientRect(), m = 300;
  return o > 0 && r.width > 0 && r.height > 0 && r.right > -m && r.bottom > -m && r.left < innerWidth + m && r.top < innerHeight + m;
})"""

# WHEN something happens in a scene, read from the page itself, whatever wrote it: the timeline is walked in small steps, and a step counts
# when a thing appears, goes, is uncovered, changes its text or its size, or flies (a slow push, a drift or a focus pull is no event).
# -> for each step how many things did that
EVENTS = """async ([dur, step]) => {
  const c = window.__look.C[0], root = c.host || document.body, was = new Map(), out = [];
  const o = new MutationObserver(() => 0);
  o.observe(root, { subtree: true, attributes: true, characterData: true, childList: true });
  const read = (e) => { const s = e.style || {}, r = e.getBoundingClientRect(), w = Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0)), h = Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0));
    return { k: [Math.round(4 * (s.opacity === '' || s.opacity === undefined ? 1 : +s.opacity)), s.visibility, s.display, s.clipPath, s.width, s.height, s.strokeDashoffset, s.backgroundSize, e.getAttribute('stroke-dashoffset'), e.getAttribute('class'),
      e.childElementCount ? '' : e.textContent, w * h > 0 ? 1 : 0].join('|'), x: (r.left + r.right) / 2, y: (r.top + r.bottom) / 2, w: r.width, on: w * h > 400 }; };
  const at = (t) => { c.tl.totalTime(Math.min(t, dur), false);
    for (const e of c.timed) { const s = +e.dataset.start, d = e.dataset.duration ? +e.dataset.duration : 1e9; e.style.visibility = t >= s - .002 && t < s + d - .002 ? 'visible' : 'hidden'; } };
  at(.001); o.takeRecords();
  for (const e of root.querySelectorAll('*')) if (!e.closest('defs,filter,style,script,template')) was.set(e, read(e));
  for (let t = step; t < dur; t += step) {
    at(t);
    const hit = new Set(o.takeRecords().map((m) => m.target.nodeType === 1 ? m.target : m.target.parentElement));
    let n = 0;
    for (const e of hit) {
      if (!e || !e.isConnected || e.closest('defs,filter,style,script,template')) continue;
      const a = was.get(e), b = read(e);
      was.set(e, b);
      if (!a || !(a.on || b.on)) { n += !a && b.on ? 1 : 0; continue; }
      if (a.k !== b.k || Math.hypot(a.x - b.x, a.y - b.y) > 450 * step || Math.abs(a.w - b.w) > 450 * step) n++;
    }
    out.push(n);
  }
  o.disconnect();
  return out;
}"""

BAD = """() => ({ images: Array.from(document.images).filter((i) => i.src && !i.naturalWidth).map((i) => i.getAttribute('src').slice(0, 120)),
  fonts: Array.from(document.fonts).filter((f) => f.status === 'error' && !(window.__spare && window.__spare.has(f))).map((f) => f.family + ' ' + f.weight) })"""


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


def colours(p):
    """the end of ffmpeg's filter: the colours exactly as HyperFrames' render makes them. Its snapshot leaves the first line out: the browser
    then reads the tags of the PNG and shows a video 3 to 10 levels darker than it is in the film"""
    vf = "" if p["matrix"] else f",setparams=colorspace={'bt709' if p['h'] >= 720 and p['codec'] not in ('vp9', 'av1') else 'smpte170m'}"
    vf += ",setparams=color_primaries=bt709:color_trc=iec61966-2-1"
    return vf + ("" if p["alpha"] else ",scale=flags=neighbor+accurate_rnd,format=gbrp,scale=out_color_matrix=bt601:out_range=pc:flags=neighbor,format=yuvj420p")


def still_args(p):
    return ["-compression_level", "1"] if p["alpha"] else ["-q:v", "1", "-qmin", "1"]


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
                on = [t for t in row if v["start"] - .002 <= t < v["end"] - .002]
                if not on:
                    continue
                fps = (len(row) - 1) / (row[-1] - row[0]) / v["rate"] if len(row) > 1 else 25.
                src, last = max(0., (on[0] - v["start"]) * v["rate"] + v["from"]), max(0., p["dur"] - .15)
                over = src + (len(on) - 1) / fps - p["dur"]
                if over > .1:
                    notes["short"].append(f"{v['src']} ends {over:.1f} s before the scene is done with it: its last picture stays")
                seek, skip, vf = grid(min(src, last) if p["dur"] else src, fps)
                ext, pre = "png" if p["alpha"] else "jpg", f"v{n}_{r}"
                vf += colours(p)
                subprocess.run(FF + ["-threads", "4"] + (["-c:v", "libvpx-vp9"] if p["vp9a"] else []) + ["-ss", f"{seek:.6f}", "-i", str(f), "-an", "-sn", "-vf", vf,
                               "-frames:v", str(skip + len(on)), "-start_number", "0"] + still_args(p) +
                               [str(folder / f"{pre}_%05d.{ext}")], stdin=subprocess.DEVNULL)
                have = len(list(folder.glob(f"{pre}_*.{ext}")))
                if not have:
                    notes["lost"].append(f"{v['src']} (no picture at {src:.2f} s)")
                for j, t in enumerate(on):
                    if have:
                        got[t] = f"{pre}_{min(skip + j, have - 1):05d}.{ext}"

    def at(self, t):
        return [f"x/{g[t]}" if t in g else None for g in self.names]


class Hands:
    """a few threads that take small jobs; those somebody stands and waits for come before those that were asked for ahead"""

    def __init__(self, n):
        self.cv, self.heap, self.n, self.end = threading.Condition(), [], 0, False
        for _ in range(n):
            threading.Thread(target=self._work, daemon=True).start()

    def _work(self):
        while True:
            with self.cv:
                while not self.heap and not self.end:
                    self.cv.wait()
                if self.end:
                    return
                *_, f, do, x = heapq.heappop(self.heap)
                if f.begun:                        # it was asked for twice, see hurry()
                    continue
                f.begun = True
            try:
                f.set_result(do(*x))
            except BaseException as e:  # noqa: BLE001
                f.set_exception(e)

    def submit(self, first, do, *x):
        f = Future()
        f.begun, f.job, f.first = False, (do, x), first
        self._put(f, not first)
        return f

    def _put(self, f, late):
        with self.cv:
            self.n += 1
            heapq.heappush(self.heap, (late, self.n, f, *f.job))
            self.cv.notify()

    def hurry(self, f):
        f = getattr(f, "main", f)
        if not f.begun and not f.first:
            f.first = True
            self._put(f, False)

    def close(self):
        with self.cv:
            self.end = True
            left, self.heap = self.heap, []
            self.cv.notify_all()
        for *_, f, _do, _x in left:
            if not f.begun:
                f.begun = True
                f.cancel()


class Pics:
    """single pictures of clips, kept once decoded: a scene is looked at again and again, and most of the time went into its clips.
    They are asked for ahead and side by side; the file is named by the clip, its date and the moment"""
    MB = 600

    def __init__(self, hands=0):
        self.d, self.lock, self.asked = _home() / "pics", threading.Lock(), {}
        self.d.mkdir(exist_ok=True)
        self.ex, self.ahead = Hands(hands or max(1, min(3, (os.cpu_count() or 4) // 4))), threading.local()      # ahead.on: this thread only asks ahead, nobody waits yet

    def _once(self, key, do, *x):
        with self.lock:
            f, first = self.asked.get(key), not getattr(self.ahead, "on", False)
            if f is None:
                f = self.asked[key] = self.ex.submit(first, do, *x)
            elif first:
                self.ex.hurry(f)
            return f

    def info(self, f):
        """_probe of a clip, when it is there (a future). Kept like the pictures: a second look starts no program at all, and on a busy
        PC each start costs a second"""
        return self._once((str(f), self._date(f)), self._info, Path(f))

    @staticmethod
    def _date(f):
        """a clip that was cut again is another clip"""
        try:
            st = os.stat(f)
            return st.st_size, st.st_mtime_ns
        except OSError:
            return None

    def _info(self, f):
        st = f.stat()
        out = self.d / f"{hashlib.sha1(f'{f}|{st.st_size}|{st.st_mtime_ns}|info 1'.encode()).hexdigest()[:24]}.json"
        try:
            p = json.loads(out.read_text(encoding="utf-8"))
            os.utime(out)
            return {**p, "size": tuple(p["size"])}
        except (OSError, ValueError, KeyError):
            p = _probe(f)
        if p["dur"]:                               # not of a clip that is still being written
            new = self.d / f"new_{os.getpid()}_{secrets.token_hex(4)}"
            new.write_text(json.dumps(p), encoding="utf-8")
            try:
                os.replace(new, out)
            except OSError:
                new.unlink(missing_ok=True)
        return p

    def still(self, f, p, src):
        """the picture on screen at `src` seconds of the clip, the last one after its end: a future of its file, or of None"""
        src = max(0., min(src, max(0., p["dur"] - .15)) if p["dur"] else src)
        return self._once((str(f), self._date(f), round(src, 4)), self._make, Path(f), p, src)

    def stills(self, f, p, srcs):
        """several moments of one clip: those less than a second apart come out of one run of ffmpeg, the same pictures as one by one. -> their futures"""
        srcs, rows, new = [max(0., min(x, max(0., p["dur"] - .15)) if p["dur"] else x) for x in srcs], [], {}
        for x in sorted(set(srcs)):
            r = rows[-1] if rows else None
            n = (x - r[0]) * 100 if r else 0
            if r and x - r[-1] < 1. and abs(n - round(n)) < .02 and len(r) < 12:
                r.append(x)
            else:
                rows.append([x])
        for r in rows:
            if len(r) > 1:
                date, first = self._date(f), not getattr(self.ahead, "on", False)
                with self.lock:
                    r = [x for x in r if (str(f), date, round(x, 4)) not in self.asked]
                    if len(r) > 1:
                        got = [Future() for _ in r]
                        main = self.ex.submit(first, self._row, Path(f), p, r, got)
                        for x, g in zip(r, got):
                            g.main = main
                            self.asked[(str(f), date, round(x, 4))] = g
        return [self.still(f, p, x) for x in srcs]

    def _row(self, f, p, srcs, got):
        """the pictures of a row of moments (seconds of the clip that differ by whole hundredths), in one decode"""
        try:
            names, st = [self._name(f, p, x) for x in srcs], f.stat()
            want = [k for k, n in enumerate(names) if not n[0].exists()]
            if len(want) > 1:
                a = srcs[want[0]]
                k0 = min(int(a * 100 + 1e-6), 50)
                at = [k0 + round((srcs[k] - a) * 100) for k in want]
                vf = (f"setpts='PTS-max(1,0.0001/TB)',fps=100:round=up:start_time=0,tpad=stop_mode=clone:stop_duration=1,select='{'+'.join(f'eq(n,{x})' for x in at)}',{colours(p)[1:]}")
                pre, ext = f"new_{os.getpid()}_{secrets.token_hex(4)}", names[0][0].suffix
                subprocess.run(FF + ["-threads", "4"] + (["-c:v", "libvpx-vp9"] if p["vp9a"] else []) + ["-ss", f"{max(0., a - k0 / 100):.6f}", "-i", str(f), "-an", "-sn", "-vf", vf, "-fps_mode", "passthrough",
                               "-frames:v", str(len(at))] + still_args(p) + ["-start_number", "0", str(self.d / f"{pre}_%d{ext}")], stdin=subprocess.DEVNULL)
                there = [self.d / f"{pre}_{j}{ext}" for j in range(len(at))]
                if all(x.exists() for x in there) and f.stat().st_mtime_ns == st.st_mtime_ns:
                    for k, x in zip(want, there):
                        os.replace(x, names[k][0])
                else:
                    for x in there:
                        x.unlink(missing_ok=True)
        except Exception:  # noqa: BLE001              (then one by one)
            pass
        for x, g in zip(srcs, got):
            try:
                g.set_result(self._make(f, p, x))
            except BaseException as e:  # noqa: BLE001
                g.set_exception(e)

    def _name(self, f, p, src):
        """(the file of this picture, where ffmpeg begins, its filter)"""
        seek, skip, vf = grid(src, 25.)
        # the clip's last picture is held for a second, so that a moment near its end has one
        vf, st = f"{vf},tpad=stop_mode=clone:stop_duration=1,select='gte(n,{skip})',{colours(p)[1:]}", f.stat()
        ext = "png" if p["alpha"] else "jpg"
        return self.d / f"{hashlib.sha1(f'{f}|{st.st_size}|{st.st_mtime_ns}|{seek:.6f}|{vf}'.encode()).hexdigest()[:24]}.{ext}", seek, vf

    def _make(self, f, p, src):
        out, seek, vf = self._name(f, p, src)
        ext = out.suffix[1:]
        try:
            os.utime(out)
            return out
        except OSError:
            pass
        new = self.d / f"new_{os.getpid()}_{secrets.token_hex(4)}.{ext}"
        subprocess.run(FF + ["-threads", "2"] + (["-c:v", "libvpx-vp9"] if p["vp9a"] else []) + ["-ss", f"{seek:.6f}", "-i", str(f), "-an", "-sn", "-vf", vf, "-frames:v", "1"] +
                       still_args(p) + ["-update", "1", str(new)], stdin=subprocess.DEVNULL)
        if not new.exists():
            return None
        os.replace(new, out)
        return out

    def close(self):
        self.ex.close()
        self.trim()

    def trim(self):
        """keeps the newest pictures, about MB of them (a third of that when the disk is nearly full)"""
        with self.lock:
            if len(self.asked) > 2000:
                self.asked = {k: x for k, x in self.asked.items() if not x.done()}
        files, room, now = [], self.MB * 1e6 / (3 if shutil.disk_usage(self.d).free < 5e9 else 1), time.time()
        for f in self.d.iterdir():
            try:
                files.append((f.stat().st_mtime, f.stat().st_size, f))
            except OSError:
                pass
        for t, n, f in sorted(files, reverse=True):
            room -= n
            if room < 0 and now - t > 60:
                f.unlink(missing_ok=True)


class Shown:
    """what Videos is for clips, for the few moments of stills: single pictures out of Pics. In a scene with many videos only those
    that can be seen at a moment are asked for"""
    MANY = 4

    def __init__(self, project, folder, infos, times, notes, pics):
        self.folder, self.infos, self.notes, self.pics = folder, infos, notes, pics
        self.files = [Path(project) / unquote(v["src"].split("?")[0]).lstrip("/") for v in infos]
        got = [pics.info(f) if f.is_file() else None for f in self.files]
        self.p = [x and x.result() for x in got]
        self.sizes = [p and p["size"] for p in self.p]
        for v, p in zip(infos, self.p):
            if not p:
                notes["lost"].append(v["src"] or "a video without a file")
            elif p["hdr"]:
                notes["short"].append(f"{v['src']} is HDR: its colours are only right in local_render.py, or after normalize_clips.py")
        rows = {}
        for t in times:
            if not self.many(t):
                for i in self.on(t):
                    rows.setdefault(i, []).append((t - infos[i]["start"]) * infos[i]["rate"] + infos[i]["from"])
        for i, x in rows.items():
            pics.stills(self.files[i], self.p[i], x)

    def on(self, t):
        return [i for i, v in enumerate(self.infos) if self.p[i] and v["start"] - .002 <= t < v["end"] - .002]

    def many(self, t):
        return len(self.on(t)) > self.MANY

    def _ask(self, i, t):
        v = self.infos[i]
        return self.pics.still(self.files[i], self.p[i], (t - v["start"]) * v["rate"] + v["from"])

    def at(self, t, seen=None):
        urls, on = [None] * len(self.infos), [i for i in self.on(t) if seen is None or seen[i]]
        for i, x in [(i, self._ask(i, t)) for i in on]:
            v, f = self.infos[i], x.result()
            src = max(0., (t - v["start"]) * v["rate"] + v["from"])
            if src - self.p[i]["dur"] > .1:
                self.notes["short"].append(f"{v['src']} ends {src - self.p[i]['dur']:.1f} s before the scene is done with it: its last picture stays")
            if not f:
                self.notes["lost"].append(f"{v['src']} (no picture at {src:.2f} s)")
                continue
            here = self.folder / f.name
            if not here.exists():
                try:
                    os.link(f, here)
                except OSError:
                    shutil.copyfile(f, here)
            urls[i] = f"x/{f.name}"
        return urls


def ahead(st, times, pics):
    """asks for the pictures of a scene's videos before its page is open, by the attributes in its text. A guess: Shown asks again for what the page says"""
    pics.ahead.on = True
    try:
        _ahead(st, times, pics)
    finally:
        pics.ahead.on = False


def _ahead(st, times, pics):
    s, _, dur, _ = st.clips[0]
    got = []
    for m in re.finditer(r"<video\b[^>]*>(?:\s*<source\b[^>]*>)?", s.src, re.I):
        x = m.group(0)
        num = lambda *names: next((float(v) for v in (attr(x, "data-" + n) for n in names) if v and re.fullmatch(r"-?[\d.]+", v)), 0.)
        f, a, d = attr(x, "src"), num("start"), num("duration")
        f = f and st.project / unquote(f.split("?")[0]).lstrip("/")
        if f and f.is_file():
            got.append((f, a, min(dur, a + d if d else 1e9), num("playback-start", "media-start"), num("playback-rate") or 1.))

    for t in times or ():
        on = [g for g in got if g[1] - .002 <= t < g[2] - .002]
        for f, a, _, start, rate in on if len(on) <= Shown.MANY else ():
            p = pics.info(f)
            if p.done():
                pics.still(f, p.result(), (t - a) * rate + start)
            else:                                  # when its size and length are known
                p.add_done_callback(lambda p, f=f, x=(t - a) * rate + start: not p.cancelled() and not p.exception() and _quiet(pics, f, p.result(), x))


def _quiet(pics, f, p, x):
    pics.ahead.on = True                           # (a callback runs in the thread that read the clip's size)
    try:
        pics.still(f, p, x)
    except RuntimeError:                           # the look is over already
        pass
    finally:
        pics.ahead.on = False


class Job:
    """one stage to film: the times (seconds), and save(i, t, picture bytes) for each picture. After film(): `lost` names the files
    that did not load, `warn` script errors and videos that end too early, `loose` fonts without a file in the project.
    For film_stills(): times=None takes the moments that matter (moments()), and `error` says why a scene could not be shown.
    files = {"assets/x.png": its date} asks for the STATE of each picture too: `states`. known = lists of states of earlier films of the same moments: when one of
    them is what the page shows now, no picture is taken and `same` is its number"""

    def __init__(self, stage, times, save):
        self.stage, self.times, self.save, self.lost, self.warn, self.loose, self.seconds = stage, times if times is None else list(times), save, [], [], [], 0.
        self.error, self.files, self.known, self.states, self.same, self.still, self.save_as = "", None, [], [], None, 0, ""
        self.took = {}                             # seconds of its parts
        self.walk, self.walked = None, None        # (script, id, lead, fps, ms) of scene_events.js: what happens in the scene, read from the same page (film_server.py)


def film(jobs, kind="png", quality=95, lens=None, say=None):
    """takes the pictures of each Job in a kept browser. Raises RuntimeError when a scene cannot be shown. For a video: kind="jpeg", quality=100: 48 to 54 dB
    from the PNG once it is yuv420p, and a third faster; a stretch that would come under 46 dB is taken as PNG by itself"""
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


def film_stills(jobs, kind="jpeg", quality=95, most=2):
    """like film(), for single pictures: from the places for stills (Desk), two at a time while nobody waits, with the pictures of the
    videos asked for ahead (Pics). A scene that cannot be shown gets q.error, the others go on"""
    if (_free_gb() or 9) < 1.2 and not (_home() / STILLS / "port").exists():       # no room for a browser of its own
        with Lens() as lens:
            for q in jobs:
                if q.times is None:
                    d = q.stage.scene.dur or 3.
                    q.times = [round(d * k, 2) for k in (.1, .4, .7)] + [round(max(d * .8, d - .3), 2)]
                try:
                    film([q], "png", lens=lens)
                except RuntimeError as e:
                    q.error = str(e)
        return jobs
    pics = Pics()
    try:
        for q in jobs:
            ahead(q.stage, q.times, pics)
        for q, why in zip(jobs, with_tabs(jobs, lambda desk, q: _film(desk, q, kind, quality, pics), most)):
            q.error = why and (why if why.startswith(q.stage.name) else f"{q.stage.name}: {why}")
    finally:
        pics.close()
    return jobs


def with_tabs(items, do, most=2):
    """do(desk, item) for each item, in the tabs of the kept browser for stills: `most` at a time while nobody else waits. -> what went wrong with each, "" = nothing.
    A RuntimeError is an answer; after any other exception the item gets another tab"""
    desks, todo, lock, out = [Desk()], list(enumerate(items)), threading.Lock(), [""] * len(items)

    def work(desk, first):
        try:
            while True:
                with lock:
                    if not todo:
                        return
                    k, x = todo.pop(0)
                for go in (1, 2, 3):
                    try:
                        do(desk, x)
                        out[k] = ""
                        break
                    except RuntimeError as e:
                        out[k] = str(e)
                        break
                    except Exception as e:  # noqa: BLE001        (the tab closed or hung: once more in a new one)
                        out[k] = (str(e).splitlines() or [type(e).__name__])[0][:300]
                        if go == 3 or go == 2 and "Error" in out[k]:
                            break
                        desk.again()
                if first:
                    desk.give_way()
                elif desk.waiting():
                    return
        finally:
            desk.close()
    desks[0].place()
    while len(desks) < min(most, len(items) // 2) and not desks[0].waiting():
        d = Desk()
        if not d.place(wait=False):
            d.close()
            break
        desks.append(d)
    with ThreadPoolExecutor(len(desks)) as ex:
        for x in [ex.submit(work, d, not k) for k, d in enumerate(desks)]:
            x.result()
    return out


def moments(hits, step, dur, most=6):
    """the seconds to look at: .1 s after each event of EVENTS (a long one also .1 s after it began), and .3 s before the end"""
    last = round(max(dur * .6, dur - .3), 2)
    runs = []
    for i, n in enumerate(hits):
        if n:
            t = (i + 1) * step                     # it was there at the end of this step
            if runs and t - runs[-1][1] < 2.5 * step:
                runs[-1][1] = t
            else:
                runs.append([t, t])
    T = sorted([b + .1 for a, b in runs] + [a + .1 for a, b in runs if b - a > 1.2] + [(a + b) / 2 for a, b in runs if b - a > 3])
    out = [round(min(.3, dur / 4), 2)]
    for t in T:
        if t < last - .3:
            if t - out[-1] >= .35:
                out.append(round(t, 2))
            elif t > out[-1]:                      # two that lie close together: the later one shows both
                out[-1] = round(t, 2)
    if len(out) == 1 and dur > 2:
        out.append(round(dur / 2, 2))
    out.append(last)
    while len(out) > most:                         # too many: the one that lies closest between its neighbours goes
        k = min(range(1, len(out) - 1), key=lambda k: out[k + 1] - out[k - 1])
        del out[k]
    return out


def faithful(png, jpeg, least=49.):
    """is this JPEG as good as the PNG of the same picture once both are yuv420p? Fine coloured patterns are not: they lose colour twice"""
    try:
        import numpy as np
        from PIL import Image
    except ImportError:
        return True
    a, b = (np.asarray(Image.open(io.BytesIO(x)).convert("RGB")).astype(np.float32) for x in (png, jpeg))
    h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
    d = a[:h, :w] - b[:h, :w]
    grey = d @ np.array([.2126, .7152, .0722], np.float32)
    err = float((grey ** 2).sum())
    for k, by in ((2, 1.8556), (0, 1.5748)):                   # the two colour planes, a quarter of the size
        c = ((d[..., k] - grey) / by).reshape(h // 2, 2, w // 2, 2).mean((1, 3))
        err += float((c ** 2).sum())
    return err / (h * w * 1.5) <= 255 ** 2 / 10 ** (least / 10)


def _film(lens, q, kind, quality, pics=None):
    st, t0, notes = q.stage, time.time(), dict(lost=[], short=[])
    tmp = Path(tempfile.mkdtemp(prefix="vsr_look_"))
    own = getattr(lens, "site", None)
    site = own.show(tmp) if own else Site(st.project, tmp)
    try:
        site.html = st.html()
        g = lens.page(st.w, st.h)
        lens.errors.clear()
        for go in (1, 2):
            try:
                g.goto(site.url + "page", wait_until="load", timeout=200000)
                break
            except Exception as e:  # noqa: BLE001
                if go == 2 or "ERR_ABORTED" not in str(e):
                    raise
                time.sleep(.3)                     # a browser that has just started was still opening its first page
        clips = [[s.id, a, d] for s, a, d, _ in st.clips]
        got = g.evaluate(READY, clips)
        q.took["open"] = time.time() - t0
        if got.get("error"):
            raise RuntimeError(f"{st.name}: {got['error']}" + (f" ({'; '.join(lens.errors[:2])})" if lens.errors else ""))
        if q.walk:
            js, sid, *how = q.walk
            usual = g.s.gettimeout()
            try:
                g.send("Runtime.evaluate", {"expression": js})
                g.s.settimeout(how[-1] / 250)      # four times what the walk may take
                q.walked = g.evaluate(f"window.__sceneEvents({json.dumps(sid)},{','.join(map(str, how))})")
                g.s.settimeout(usual)
            except tabs.Lost as e:
                q.walked = {"error": str(e)[:200]}
                raise
            if q.times == []:                      # only its events
                return
        if q.times is None or q.walk:
            d = st.scene.dur or 3.
            step = max(.1, d / 100)
            if q.times is None:
                q.times = moments(g.evaluate(EVENTS, [d, step]), step, d)
            g.goto(site.url + "page", wait_until="load", timeout=200000)       # a fresh page: the walk has left its traces
            got = g.evaluate(READY, clips)
        q.loose = got["loose"]
        q.took["walk"] = time.time() - t0 - q.took["open"]
        if not st.themed and got["bare"]:
            notes["short"].append(f"there is no theme.css in {st.project}, and no rule for {', '.join('.' + c for c in got['bare'][:8])}: sizes and places are WRONG in this look. "
                                  "Copy the pack's theme.css into the project")
        vids = (Shown(st.project, tmp, got["videos"], q.times, notes, pics) if pics else Videos(st.project, tmp, got["videos"], q.times, notes)) if got["videos"] else None
        if vids:
            g.evaluate(SIZES, vids.sizes)
        if q.files is not None:
            tell = [q.files, [hashlib.sha1(s.src.encode()).hexdigest() for s, *_ in st.clips]]
            g.evaluate(STATE, tell)
            like = {k for k, x in enumerate(q.known) if len(x) == len(q.times)}
            if like:
                none = [None] * len(got["videos"])
                for i, t in enumerate(q.times):
                    now = g.evaluate(SEEK, [t, none])
                    lens.beat = time.time()
                    like = {k for k in like if q.known[k][i] == now}
                    if not like:
                        break
                if like:
                    q.same, q.states = min(like), q.known[min(like)]
                    q.seconds = time.time() - t0
                    return
                g.goto(site.url + "page", wait_until="load", timeout=200000)       # a fresh page: the walk has left its traces
                g.evaluate(READY, clips)
                g.evaluate(STATE, tell)
                if vids:
                    g.evaluate(SIZES, vids.sizes)
        q.states, q.still, pic = [], 0, None
        ask = {"format": kind, "captureBeyondViewport": False, "optimizeForSpeed": True}
        if kind == "jpeg":
            ask["quality"] = quality
        for i, t in enumerate(q.times):
            seen = []
            if vids and pics and vids.many(t):     # a wall of videos: only those that can be seen now
                g.evaluate(SEEK, [t, []])
                seen = [g.evaluate(SEEN)]
            t1 = time.time()
            urls = vids.at(t, *seen) if vids else []
            q.took["clips"] = q.took.get("clips", 0) + time.time() - t1
            now = g.evaluate(SEEK, [t, urls])
            if pic and now and now == q.states[-1]:
                q.still += 1                       # nothing has moved: the same picture again
            else:
                pic = base64.b64decode(lens.cdp.send("Page.captureScreenshot", ask)["data"])
                if kind == "jpeg" and quality == 100 and ask["format"] == "jpeg" and i in (0, len(q.times) // 2) and not q.save_as:
                    exact = dict(format="png", captureBeyondViewport=False, optimizeForSpeed=True)
                    if not faithful(base64.b64decode(lens.cdp.send("Page.captureScreenshot", exact)["data"]), pic):
                        q.save_as = "png"          # this stretch goes to the encoder without any loss, from its first picture on
                        return _film(lens, q, "png", 0, pics)
            q.states.append(now)
            q.save(i, t, pic)
            q.took["shots"] = q.took.get("shots", 0) + time.time() - t1
            lens.beat = time.time()
        if g.evaluate("window.__videoDrawn"):
            raise RuntimeError(f"{st.name}: it holds {NOT_HERE}: only local_render.py shows it")
        bad = g.evaluate(BAD)
        q.lost = list(dict.fromkeys(site.missing + notes["lost"] + [x for x in bad["images"] if not any(x.endswith(m) for m in site.missing)] + [f"font {x}" for x in bad["fonts"]]))
        q.warn = list(dict.fromkeys(notes["short"])) + [f"script error: {e}" for e in dict.fromkeys(lens.errors)]
    finally:
        if not own:
            site.close()
        shutil.rmtree(tmp, ignore_errors=True)
    q.seconds = time.time() - t0


class NoEncoder(RuntimeError):
    """the graphics card has no encoder free just now (it opens 8 at once, for all programs together): wait and try again, the browser is fine"""


class Clip:
    """a video file fed picture by picture"""

    def __init__(self, path, fps, codec=("-c:v", "libx264", "-preset", "veryfast", "-crf", "14")):
        self.path, self.p = Path(path), None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.args = lambda kind: FF + ["-f", "image2pipe", "-c:v", kind, "-framerate", str(fps), "-i", "pipe:0", "-vf", f"pad=ceil(iw/2)*2:ceil(ih/2)*2,{TO709}", *codec, *BT709, "-threads", "4", str(self.path)]

    def add(self, i, _t, data):
        if i == 0:                                 # also when a scene is taken a second time
            if self.p:
                self.p.kill()
                self.p.wait()
            self.err = tempfile.TemporaryFile()
            self.p = subprocess.Popen(self.args("mjpeg" if data[:2] == b"\xff\xd8" else "png"), stdin=subprocess.PIPE, stderr=self.err)
        try:
            self.p.stdin.write(data)
        except OSError as e:
            raise self._why() from e

    def _why(self):
        """what ffmpeg said when it gave up"""
        p, self.p = self.p, None
        p.kill()
        p.wait()
        try:
            p.stdin.close()
        except OSError:                            # what was still on its way to it
            pass
        self.err.seek(0)
        said = self.err.read().decode(errors="replace").strip()
        if re.search(r"OpenEncodeSession|No capable devices", said):
            return NoEncoder(f"{self.path.name}: no free encoder on the graphics card")
        return RuntimeError(f"ffmpeg could not write {self.path}: {said[-300:]}")

    def stop(self):
        p = self.p
        try:
            p.stdin.close()
        except OSError:
            pass
        if p.wait():
            raise self._why()
        self.p = None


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


def spoken(project):
    """-> f(scene, second in the scene): [(word, is it said now)] round that second, nearest first in time order; [] when the film has no voice.
    A picture is judged against what is heard over it (R5, R41): so the words stand under it on every sheet"""
    P = Path(project)
    try:
        T = {str(x["id"]): float(x["start"]) for x in json.loads((P / "timeline.json").read_text(encoding="utf-8")).get("shots", [])}
        W = json.loads((P / "words.json").read_text(encoding="utf-8"))
        W = [(str(x.get("w") or x.get("word")).strip(), float(x["start"])) for x in (W["words"] if isinstance(W, dict) else W)]
    except (OSError, ValueError, KeyError, TypeError):
        return lambda i, t: []

    def at(i, t):
        if i not in T:                             # one page for several shots of the plan (c02 = c02a, c02b): its own record says where it begins
            try:
                T[i] = json.loads((P / "build" / "shots" / f"{i}.json").read_text(encoding="utf-8"))["start_f"] / film_rate.of(P)
            except (OSError, ValueError, KeyError, TypeError):
                T[i] = None
        if T[i] is None or not W:
            return []
        s = T[i] + t
        k = max((n for n, w in enumerate(W) if w[1] <= s + .05), default=0)
        return [(w, n == k) for n, (w, _) in enumerate(W[max(0, k - 14):k + 15], max(0, k - 14))]
    return at


def under(im, words, size=13):
    """the picture with a dark strip below it: the words said at its second, the present one yellow. As many as fit"""
    if not words:
        return im
    from PIL import Image, ImageDraw
    f, now = _font(size), next(k for k, (_, n) in enumerate(words) if n)
    d, a, b = ImageDraw.Draw(im), now, now
    long = lambda p, q: d.textlength(" ".join(w for w, _ in words[p:q + 1]), font=f)
    while True:                                    # one word before, one after, until the strip is full
        c, e = max(0, a - 1), min(len(words) - 1, b + 1)
        if (c, e) == (a, b) or long(c, b) > im.width - 12:
            break
        a = c
        if long(a, e) > im.width - 12:
            break
        b = e
    out = Image.new("RGB", (im.width, im.height + size + 8), (16, 16, 16))
    out.paste(im, (0, 0))
    d, x = ImageDraw.Draw(out), 6
    for w, n in words[a:b + 1]:
        d.text((x, im.height + 2), w, fill=(255, 225, 0) if n else (225, 225, 225), font=f)
        x += d.textlength(w + " ", font=f)
    return out


def said_lines(q):
    return [f"  {q.stage.name}: {w}" for w in [f"DID NOT LOAD: {x}" for x in q.lost] + q.warn] + (
        [f"  {q.stage.name}: no font file in the project for {', '.join(q.loose)}: this look uses the computer's own, the render may take another"] if q.loose else [])


def said(q):
    for x in said_lines(q):
        print(x)


def plain_lines(sc):
    why = sc.needs_render()
    return [f"  {sc.name}: it holds {why}, which a quick look may show wrong: check it with `compare.py device ... --full-path`"] if why else []


def _plain(sc):
    for x in plain_lines(sc):
        print(x)


def moments_of(x):
    """ID@0.5,1.2 -> (ID, (0.5, 1.2)); ID@events -> (ID, None), the moments that matter; ID -> (ID, "three"), entrance, middle and exit"""
    m = re.match(r"(.*)@([\d.,]+|events)$", x)
    if not m:
        return x, "three"
    return m[1], None if m[2] == "events" else tuple(float(v) for v in m[2].split(",") if v) or "three"


def move(a, b):
    """a over b, also when somebody reads b just now (Windows)"""
    for _ in range(50):
        try:
            return os.replace(a, b)
        except PermissionError:
            time.sleep(.03)
    os.replace(a, b)


MADE_OF = re.compile(r"assets/[^\s\"'()<>\\?#&;]+")


def made_of(sc):
    """what a scene shows: its text, its pictures and clips, the theme. Another value = it has changed"""
    h = hashlib.sha1(sc.sha1.encode() + b"".join(f.read_bytes() for f in sorted(sc.project.glob("*.css"))))
    for x in sorted(set(MADE_OF.findall(re.sub(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+", "", sc.src)))):
        try:
            st = (sc.project / x).stat()
            h.update(f"{x}|{st.st_size}|{st.st_mtime_ns}".encode())
        except OSError:
            h.update(f"{x}|-".encode())
    return h.hexdigest()[:20]


class Looked:
    """which scenes of a project were looked at, and what they were then; kept beside the browsers, not in the project"""

    def __init__(self, project):
        d = _home() / "looked"
        d.mkdir(exist_ok=True)
        self.f = d / f"{hashlib.sha1(str(Path(project).resolve()).lower().encode()).hexdigest()[:16]}.json"

    def read(self):
        try:
            return json.loads(_read(self.f, "{}"))
        except ValueError:
            return {}

    def add(self, new):
        t0, f = time.time(), None
        while not f and time.time() - t0 < 5:
            f = _lock(self.f.with_suffix(".lock")) or time.sleep(.02)
        n = self.f.with_suffix(f".{os.getpid()}")
        n.write_text(json.dumps({**self.read(), **new}), encoding="utf-8")
        try:
            os.replace(n, self.f)
        except OSError:                            # somebody reads it at this moment: these scenes count as changed once more
            n.unlink(missing_ok=True)
        if f:
            f.close()


def changed(project, names):
    """[(Scene, None)] of the scenes that changed since they were last looked at. names: ids or starts of ids, empty = all"""
    was, out, d = Looked(project).read(), [], Path(project) / "compositions"
    files = [f for f in sorted(d.glob("*.html")) if not names or any(f.stem.lower().startswith(n.lower()) for n in names)]
    if not files:
        sys.exit(f"no scene {' '.join(names)} in {d}")
    for f in files:
        try:
            sc = Scene(project, str(f.resolve()))
        except SystemExit as e:                    # somebody is writing it
            print(f"  {f.stem}: passed over ({e})")
            continue
        if was.get(sc.name) != made_of(sc):
            out.append((sc, None))
    print(f"{len(out)} of {len(files)} scenes changed since their last still" + (": " + " ".join(s.name for s, _ in out) if out else ""), flush=True)
    return out


def cmd_stills(a):
    from PIL import Image
    t0, jobs, pics, full, want = time.time(), [], {}, Path(a.full) if a.full else None, []
    if full:
        full.mkdir(parents=True, exist_ok=True)
    if a.changed:
        want = changed(a.project, a.scenes)
        if not want:
            return
    elif not a.scenes:
        sys.exit("which scenes? ID@t1,t2 ..., or --changed")
    for x in a.scenes if not a.changed else ():
        name, _, ts = x.rpartition("@") if re.search(r"@([\d.,]+|events)$", x) else (x, "", "")
        sc = Scene(a.project, name)
        d = sc.dur or 3.
        want.append((sc, None if ts == "events" else [float(v) for v in ts.split(",") if v] or [round(min(.12, d / 4), 3), round(d / 2, 3), round(d - min(.12, d / 4), 3)]))
    cols = a.cols or min(5, max(2, max(len(t or "12345") for _, t in want)))
    w, ex, say = 2000 // cols, ThreadPoolExecutor(2), spoken(a.project)

    def small(data, text, words):
        im = Image.open(io.BytesIO(data))
        if im.format == "JPEG":
            im.draft("RGB", (2 * w, 2 * w * im.height // im.width))        # decoded at half size when that is enough
        im = im.convert("RGB")
        im = tag(im.resize((w, round(w * im.height / im.width)), Image.LANCZOS), text)
        return under(im, words), im.height
    for n, (sc, times) in enumerate(want):
        _plain(sc)

        def save(i, t, data, n=n, sc=sc):
            if full:
                (full / f"{sc.name}_{t:g}.{'jpg' if a.jpg else 'png'}").write_bytes(data)
            pics[(n, i)] = ex.submit(small, data, f"{sc.name} {t:g}", say(sc.name, t))
        jobs.append(Job(Stage(a.project, [sc]), times, save))
        jobs[-1].made_of = made_of(sc)
    film_stills(jobs, "png" if full and not a.jpg else "jpeg")
    for q in jobs:
        said(q)
    bad = [q.error for q in jobs if q.error]
    Looked(a.project).add({q.stage.name: q.made_of for q in jobs if not q.error})
    ims, tall = [pics[k].result()[0] for k in sorted(pics)], [pics[k].result()[1] for k in sorted(pics)]
    out = Path(a.out)
    ex.shutdown()
    most = cols * max(4, 2000 // max(1, ims[0].height)) if ims and a.changed else 10 ** 6     # a sheet that is too long is shown too small to read
    names = [out if not k else out.with_name(f"{out.stem}_{k // most + 1}{out.suffix}") for k in range(0, len(ims), most)]
    for k, f in enumerate(names):
        sheet(ims[k * most:(k + 1) * most], cols, f)
        here = ims[k * most:(k + 1) * most]                  # which still lies where: film.py go reads it
        w, h = here[0].width, max(x.height for x in here)
        f.with_suffix(".json").write_text(json.dumps([dict(id=jobs[n].stage.name, t=jobs[n].times[i], file=f.name, x=c % cols * w, y=c // cols * h, w=w, h=th)      # h: without the words
                                                      for c, ((n, i), th) in enumerate(zip(sorted(pics)[k * most:(k + 1) * most], tall[k * most:]))]), encoding="utf-8")
    if ims:
        print(f"{', '.join([a.out, *map(str, names[1:])])}: {len(ims)} stills of {len(jobs) - len(bad)} scenes in {time.time() - t0:.1f} s" + (f", full size in {full}" if full else ""))
    if bad:
        sys.exit("NOT SHOWN: " + "\n  ".join(bad))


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
    for d in sorted([*_home().glob("b[0-9]*"), *_home().glob("s[0vp]*")]):
        if _keeper_lives(d):
            hold = _all(d)
            if not hold:
                print(f"{d.name}: at work, left open")
                continue
            n += _shut(d)
            for f in hold:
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
    s.add_argument("scenes", nargs="*", metavar="ID@t1,t2", help="seconds of the scene; ID@events = the moments that matter")
    s.add_argument("--changed", action="store_true", help="only the scenes changed since their last still, at the moments that matter; IDs or starts of IDs narrow it")
    s.add_argument("--out", required=True, help="the sheet (.jpg)")
    s.add_argument("--cols", type=int, default=0)
    s.add_argument("--full", metavar="DIR", help="also every still at full size (PNG)")
    s.add_argument("--jpg", action="store_true", help="with --full: jpg, much faster than png")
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
