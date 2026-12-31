"""proof_desk.py - one camera per kit for `compare.py prove`, whoever asks.

A call of a builder is a few lines of Python: it hands its order over, prints what comes back and gives back the exit code. It holds 20 to 23 MB while it waits, where every call used to
hold 300 to 450 (eight of them took the memory the browser needed, and one effect waited minutes). Nobody starts or stops the server: the first order does, and it ends after 10
minutes without work, when `run.py finish` has closed the kit, or when the folder is gone. Its browser is its own and ends with it, however it ends (priority.end_with_me).

    ORDER     first come, first served: the effects of the earliest order go first, piece by piece, several side by side, each in a tab of the ONE browser (tabs_of). Two orders
              for the same effect: the later one waits for the earlier one and then finds it unchanged. What a stopped caller has ordered is done all the same, after the others.
    MEMORY    nothing new is started under the floor (priority.floor: 6 GB free on a computer with 32, 8 with the light switch): no tab, no browser, no comparison, no demo. The first tab,
              once open, goes on down to half of it, the others close. A second browser, for a page that needs HyperFrames itself or for a second kit, only above 12 GB; else the first one closes meanwhile. Who waits is told why, in one line.
    POWER     `priority.py power light` counts at once: level and CPU threads of the server and its browser within a second, the number of tabs from the next piece on.

    python lib/proof_desk.py status|stop STYLE        OFF unless VSR_PROOF_DESK=on (being measured): without it every call films for itself, as before        VSR_PROVE_TABS: another number of tabs
The log and the port lie in the temp folder, vsr_look/proof_*/. A changed script gets a server of its own, which begins when the old one has done its orders."""
import json
import os
import socket
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
PARTS = [os.path.join(HERE, x) for x in ("proof_desk.py", "prove.py", "finish_rules.py", "film_look.py", "film_fidelity.py", "priority.py", "tabs.py", "cdp_direct.py", "shot_probe_page.js")] + [
    os.path.join(UP, x) for x in ("look.py", "stills_check.py")]
IDLE_S = float(os.environ.get("VSR_PROOF_IDLE") or 600)
BROWSER_S = 150                                                       # the browser goes earlier than the server: a new one is there in two seconds
AGAIN = 3                                                             # so often a server that went away in the middle of an order is started again
MINUTES = "VSR_PROVE_TIMES"


# ------------------------------------------------------------------------------------------------- the small side: who asks
def parser(doc=None):
    """the words of `compare.py prove`, for the caller and for prove.py"""
    import argparse
    ap = argparse.ArgumentParser(prog="compare.py prove", description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("style", help="the style folder of the kit (the one with pack/)")
    ap.add_argument("effects", nargs="*", metavar="ID[=REF.mp4@m:ss.s]", help="none: every effect that has a page")
    ap.add_argument("--only", help="ids, comma separated (the same as naming them)")
    ap.add_argument("--reap", help="default: the reap folder beside the style folder")
    ap.add_argument("--jobs", type=int, default=0, help="effects measured at once (default 3); the filming finds its own number")
    ap.add_argument("--frames-only", action="store_true", help="only the reference frames, into reap/style/zoom")
    ap.add_argument("--again", action="store_true", help="film and measure also what did not change")
    ap.add_argument("--no-look", action="store_true", help="without the look of the channel (style/look.json)")
    return ap


def kit(style, cwd="."):
    """the style folder that is meant, or None"""
    s = os.path.realpath(os.path.join(cwd, style))
    good = lambda d: os.path.isdir(os.path.join(d, "pack"))
    if good(s) or os.path.isfile(os.path.join(s, "style.json")):
        return s
    return next((d for d in (os.path.join(s, "style"), os.path.dirname(s)) if good(d)), None)


def home(style):
    import tempfile
    import zlib
    who = "" if os.name == "nt" else f"_{os.getuid()}"
    d = os.path.join(tempfile.gettempdir(), f"vsr_look{who}", f"proof_{zlib.crc32(os.path.normcase(style).encode()):08x}")
    os.makedirs(d, exist_ok=True)
    return d


def version():
    import zlib
    return f"{zlib.crc32('|'.join([UP.lower()] + [f'{os.stat(p).st_size}.{os.stat(p).st_mtime_ns}' for p in PARTS]).encode()):08x}"


def where(d):
    try:
        with open(os.path.join(d, "port.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def send(j, q):
    """a connection on which this was asked"""
    s = socket.create_connection(("127.0.0.1", j["port"]), 5)
    s.settimeout(None)
    s.sendall((json.dumps(dict(q, word=j["word"])) + "\n").encode())
    return s


def small(j, do):
    """a short question -> its answer, or None"""
    try:
        with send(j, {"do": do}) as s:
            s.settimeout(10)
            with s.makefile("r", encoding="utf-8") as f:
                return json.loads(f.readline() or "null")
    except (OSError, ValueError, KeyError):
        return None


def lock(path):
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


def server(d, style, wait=90):
    """where the server of this kit listens; it is started when there is none, once, whoever asks at the same time. None: there is none"""
    v, t0, said = version(), time.time(), False
    good = lambda j: bool(j and j.get("version") == v and (x := small(j, "hello")) and not x.get("end"))
    if good(j := where(d)):
        return j
    one = None
    while not one:
        one = lock(os.path.join(d, "start.lock"))
        if not one:
            if time.time() - t0 > wait:
                return None
            time.sleep(.1)
    try:
        if good(j := where(d)):
            return j
        if j and small(j, "retire"):                                  # the scripts were changed: the old server does what it has in hand and ends
            t = time.time()
            while (x := where(d)) and x.get("pid") == j.get("pid") and time.time() - t < 1200 and small(j, "hello"):
                if not said and time.time() - t > 3:
                    said = True
                    print("waiting: the camera of an older version of these scripts does its last orders", file=sys.stderr, flush=True)
                time.sleep(.5)
        try:
            os.unlink(os.path.join(d, "port.json"))
        except OSError:
            pass
        import film_server
        env = {k: x for k, x in os.environ.items() if k != "ALGROW_API_KEY"}
        env.update(VSR_CLOCK="server", PYTHONIOENCODING="utf-8")
        film_server.alone([sys.executable, os.path.join(HERE, "proof_desk.py"), "_serve", style], d, os.path.join(d, "log.txt"), "a", env)
        t = time.time()
        while time.time() - t < wait:
            if j := where(d):
                return j
            time.sleep(.05)
        return None
    finally:
        one.close()


def ask(argv):
    """hand the order over and print what comes back: the exit code, or None when this program has to do the work itself"""
    if os.environ.get("VSR_PROOF_DESK", "").lower() not in ("on", "1", "yes") or any(a in ("-h", "--help") for a in argv):
        return None
    a = parser().parse_args(argv)
    style = kit(a.style)
    if not style:
        return None                                                   # the long way says what is wrong
    try:
        import clock
        clock.auto("looking" if a.frames_only else "filming")
    except Exception:  # noqa: BLE001
        clock = None
    no_gsap, d = "", home(style)
    if not a.frames_only:
        try:
            there = os.path.getsize(os.path.join(style, "pack", "assets", "gsap.min.js")) > 0
        except OSError:
            there = False
        if not there:
            import gsap_file
            no_gsap = gsap_file.ensure(os.path.join(style, "pack", "assets"))
    q = dict(do="prove", argv=argv, cwd=os.getcwd(), no_gsap=no_gsap, times=bool(os.environ.get(MINUTES)))
    for go in range(AGAIN + 1):
        try:
            j = server(d, style)
        except OSError:
            j = None
        if not j:
            print(f"the shared camera does not start (see {os.path.join(d, 'log.txt')}): this call films for itself", file=sys.stderr, flush=True)
            return None
        t0, any_ = time.time(), False
        try:
            with send(j, q) as s, s.makefile("r", encoding="utf-8", newline="\n") as f:
                for line in f:
                    x, any_ = json.loads(line), True
                    if "code" in x:
                        return x["code"]
                    if "began" in x:
                        if clock and x["began"] - t0 > 1:
                            clock.note("waiting", "for the camera of the kit", t0, x["began"])
                        continue
                    out = sys.stderr if x.get("err") else sys.stdout
                    try:
                        out.write(x["say"])
                    except UnicodeEncodeError:
                        out.write(x["say"].encode("ascii", "replace").decode())
                    out.flush()
        except (OSError, ValueError):
            pass
        if go < AGAIN and (any_ or time.time() - t0 > 1):             # else it was just ending when we knocked
            print("the camera went away in the middle of this order: it is started again, what is proven already stays", file=sys.stderr, flush=True)
        time.sleep(.3 * (go + 1))
    print(f"the camera went away {AGAIN + 1} times: see {os.path.join(d, 'log.txt')}", file=sys.stderr, flush=True)
    return 1


# ------------------------------------------------------------------------------------------------- the server
def tabs_of():
    """how many tabs film side by side: one with the light switch (as for stills), else two. NOT measured yet with this server. What is known, from the kit of 2026-12-26 on 16 threads: seven
    tabs of one browser were no faster than one or two (its one graphics process was at its limit), and one camera at idle level filmed four effects in 70 to 85 s with 14 GB free"""
    env = (os.environ.get("VSR_PROVE_TABS") or "").strip()
    if env.isdigit() and int(env) > 0:
        return min(6, int(env))
    import priority
    return 1 if priority.power() == "light" or (priority.memory()[0] or 32) < 12 else 2


class Gate:
    """nothing new under the floor of the memory. What was started a moment ago has not taken its memory yet, so it is kept in mind for some seconds"""
    NEED = dict(tab=.35, browser=.6, comparison=.4, demo=1., checks=.4)

    def __init__(self):
        import threading
        self.lock, self.soon = threading.Lock(), []

    def why(self, what, second=False):
        """"" and it counts as started, or why not, in words"""
        import priority
        with self.lock:
            now = time.time()
            self.soon = [x for x in self.soon if x[0] > now]
            no = priority.short(sum(x[1] for x in self.soon), second)
            if not no:
                self.soon.append((now + 6, self.NEED[what]))
            return no

    def wait(self, what, order, second=False):
        while no := self.why(what, second):
            order.hungry(no)
            time.sleep(.5)


class Order:
    def __init__(self, no, say):
        self.no, self.say, self.ids, self.alive, self.wanted, self.began, self.t0, self.over = no, say, set(), True, False, 0, time.time(), False
        self.said = 0.
        self.ready = False                                            # its pieces are in the line, or it is busy with something long (a demo, an earlier call)

    def rank(self):
        """earlier orders first; what nobody waits for any more comes last"""
        return (not (self.alive or self.wanted), self.no)

    def tell(self, text):
        self.say(text + "\n", True)

    def hungry(self, no, text="Nothing is lost, it goes on by itself; go on with the next effect"):
        """why it waits for memory: one line, again after two minutes, whatever part of the work asks"""
        if time.time() - self.said > 120 and time.time() - self.t0 > 2:
            self.said = time.time()
            self.tell(f"waiting: {no}. {text}")


class Camera:
    """the browser of the kit with its tabs, and the line of the orders. prove.py calls hold, demo, comparing, checking and film"""

    def __init__(self, d, me, log):
        import threading
        import look
        self.log = log
        self.look, self.me, self.gate, self.cv = look, me, Gate(), threading.Condition()
        self.own = look._home() / f"sp_{os.path.basename(d)[6:]}"
        self.orders, self.todo, self.now, self.measuring, self.line, self.told, self.done = [], [], [], [], [], {}, 0
        self.demos, self.pages, self.last = threading.Semaphore(1), threading.Lock(), time.time()
        look.KEEP = self.keep
        for k in range(6):
            threading.Thread(target=self.tab, args=(k,), daemon=True).start()

    # ---------------------------------------------------- the browser
    def keep(self, d):
        """the browser belongs to this process, not to a keeper of its own"""
        import threading
        threading.Thread(target=self.look._keeper, args=(d, BROWSER_S), daemon=True).start()

    def others(self):
        """is the browser of another kit's camera open? Then this one is a second browser"""
        L = self.look
        return any((x / "port").exists() and L._keeper_lives(x) for x in L._home().glob("sp_*") if x != self.own)

    def places(self):
        n = tabs_of()
        return min(n, self.look.share()[1]) if self.look.filming() else n          # a film is being made on this computer: it keeps its half

    # ---------------------------------------------------- the line
    def pick(self, k):
        """the next piece for tab k, or None. A page that needs HyperFrames itself opens a browser of its own: it goes alone, unless there is memory for a second one"""
        if k >= self.places() or any(t[2][0] == "slow" for t in self.now) and not self.room:
            return None
        for t in sorted(self.todo, key=lambda t: (t[0].rank(), t[3])):
            if t[2][0] == "slow" and (k or self.now):                 # its turn has come: the others finish their piece first
                return None
            return t
        return None

    room = False

    def tab(self, k):
        while True:                                                   # a tab that ends with an error nobody expected begins again: without it every order would wait for ever
            try:
                self.tab_(k)
            except Exception:  # noqa: BLE001
                import traceback
                self.log(f"tab {k} begins again:\n{traceback.format_exc()}")
                time.sleep(1)

    def tab_(self, k):
        desk, free = self.look.Desk(self.own), time.time()
        while True:
            with self.cv:
                if not self.pick(k):
                    self.cv.wait(1)
                t = self.pick(k)
            if not t:
                if desk.f and time.time() - free > (8 if self.todo or k else 20):       # an empty page: the memory of the last effect goes
                    desk._leave()
                continue
            new = not desk.f
            no = ""
            if t[2][0] != "slow":
                there = (self.own / "port").exists()
                no = self.gate.why("tab" if there else "browser", not there and self.others()) if new else self.gate_open(k)
            if no:
                if desk.f:
                    desk._leave()                                     # its memory goes back
                for o in list(self.orders) if not k else ():
                    if not o.over:
                        o.hungry(no)
                time.sleep(.5)
                continue
            with self.cv:
                if t not in self.todo or self.pick(k) is not t:       # another tab was quicker
                    continue
                self.todo.remove(t)
                self.now.append(t)
                o, shoot, task, _ = t
                first = not o.began
                o.began = o.began or time.time()
            if first:
                self.log(f"order {o.no} begins, {len(self.todo)} pieces in line")
                o.say(None, o.began)
            self.me.say, self.me.order = o.say, o
            try:
                if task[0] == "slow":
                    self.slow(desk, o, shoot, task)
                else:
                    shoot.do(desk, task)
            except BaseException as x:  # noqa: BLE001
                shoot.failed(task, x)
            finally:
                self.me.say = self.me.order = None
                free = self.last = time.time()
                with self.cv:
                    self.now.remove(t)
                    self.cv.notify_all()

    def gate_open(self, k):
        """may a tab that is open take the next piece? The first one down to half of the floor, the others only above it"""
        import priority
        free = priority.memory()[1]
        return "" if free is None or free >= priority.floor() * (1 if k else .5) else priority.short()

    def slow(self, desk, o, shoot, task):
        desk._leave()
        self.room = not self.gate.why("browser", True)
        try:
            if not self.room:                                         # one browser at a time: ours goes, HyperFrames opens its own
                self.look._shut(self.own, 15)
                self.gate.wait("browser", o)
            shoot.do(desk, task)
        finally:
            self.room = False

    # ---------------------------------------------------- what prove.py asks for
    def order(self):
        return getattr(self.me, "order", None)

    def carry(self, do):
        """a function for another thread, which speaks to the same caller there"""
        say, o = getattr(self.me, "say", None), getattr(self.me, "order", None)

        def run(*x, **kw):
            self.me.say, self.me.order = say, o
            try:
                return do(*x, **kw)
            finally:
                self.me.say = self.me.order = None
        return run

    def hold(self, ids):
        """this order has these effects in hand: an earlier one that has one of them too is waited for, so nobody films over the clip that is being measured"""
        o, told = self.order(), False
        with self.cv:
            o.ids = set(ids)
            while busy := [x for x in self.orders if not x.over and x.no < o.no and x.ids & o.ids]:
                o.ready = True
                for x in busy:
                    x.wanted = True
                if not told and time.time() - o.t0 > 2:
                    told = True
                    o.tell(f"waiting: {' '.join(sorted(set.union(*[x.ids & o.ids for x in busy])))} is in the hands of an earlier call")
                self.cv.wait(1)

    def demo(self):
        """a demo that is written again: one at a time, the first view of a map takes 1.2 GB"""
        self.order().ready = True
        return _Turn(self.demos, lambda: self.gate.wait("demo", self.order()))

    def checking(self):
        return _Turn(self.pages, lambda: self.gate.wait("checks", self.order()))

    def comparing(self):
        """a place to measure: two at a time, one with the light switch, in the order of the orders"""
        import priority
        o, key = self.order(), object()

        class Place:
            def __enter__(_):
                with self.cv:
                    self.line.append((o, key))
                    while True:
                        first = min(self.line, key=lambda x: x[0].rank())[0]
                        most = 1 if priority.power() == "light" else 2
                        if first is o and len(self.measuring) < most and not (no := self.gate.why("comparison")):
                            break
                        if first is o and len(self.measuring) < most:
                            o.hungry(no, "It is filmed, only the sheet is missing; it goes on by itself")
                        self.cv.wait(.5)
                    self.line.remove((o, key))
                    self.measuring.append(key)

            def __exit__(_, *x):
                with self.cv:
                    self.measuring.remove(key)
                    self.cv.notify_all()
        return Place()

    def film(self, shoot):
        """all pieces of one call, in the line; back when the last one is done"""
        o, t0, told = self.order(), time.time(), False
        with self.cv:
            o.ready = True                                            # two calls of the same second: the later one lets the earlier one read its pages
            self.cv.wait_for(lambda: all(x.ready or x.over for x in self.orders if x.no < o.no), timeout=20)      # 3 s were too short on a busy computer: the third call overtook the first
            self.todo += [(o, shoot, task, n) for n, task in enumerate(shoot.work)]
            self.cv.notify_all()
            while shoot.open:
                self.cv.wait(1)
                if not told and not o.began and time.time() - t0 > 3:
                    told = True
                    before = {(t[0].no, t[2][1].id) for t in self.todo + self.now if t[0].rank() < o.rank()}
                    if before:
                        o.tell(f"in line: {len(before)} effect{'s' if len(before) > 1 else ''} of earlier calls first. Do not wait here: go on with the next effect")

    def late(self, i, text=None):
        """the result of an effect whose caller had gone: the next call that finds it unchanged says it"""
        if text is None:
            return self.told.pop(i, "")
        self.told.pop(i, None)
        if not self.order().alive:
            self.told[i] = text


class _Turn:
    def __init__(self, lock, then):
        self.lock, self.then = lock, then

    def __enter__(self):
        self.lock.acquire()
        try:
            self.then()
        except BaseException:
            self.lock.release()
            raise

    def __exit__(self, *_):
        self.lock.release()


def closed(job, since):
    """has `run.py finish` closed this kit since then?"""
    try:
        f = os.path.join(job, "RUN_REPORT.md")
        with open(f, encoding="utf-8") as x:
            return os.stat(f).st_mtime > since and "## Not finished" not in x.read()
    except OSError:
        return False


def serve(style):
    import io
    import secrets
    import threading
    d = home(style)
    mine = lock(os.path.join(d, "serve.lock"))
    t0 = time.time()
    while not mine and time.time() - t0 < 60:                         # the one before is just ending
        time.sleep(.2)
        mine = lock(os.path.join(d, "serve.lock"))
    if not mine:
        return
    try:
        if os.path.getsize(os.path.join(d, "log.txt")) > 2e6:
            open(os.path.join(d, "log.txt"), "w").close()
    except OSError:
        pass
    sys.path[:0] = [UP, HERE]
    # the tabs are dealt out here (Camera.places); its ffmpeg does not stand at the common gate behind those of others, the gate only gives it threads and ends what hangs
    os.environ.update(VSR_STILL_TABS="6", VSR_GATE_NAME="proof", VSR_GATE_PLACES="5")
    me, word, state = threading.local(), secrets.token_hex(8), dict(last=time.time(), now=0, n=0, end=False)

    class Out(io.TextIOBase):
        """print() of a working thread goes to its own caller"""

        def __init__(self, err, base):
            self.err, self.base = err, base

        def write(self, t):
            say = getattr(me, "say", None)
            if say:
                say(t, self.err)
            else:
                self.base.write(t)
                self.base.flush()
            return len(t)

        def flush(self):
            pass
    sys.stdout, sys.stderr = Out(False, sys.stdout), Out(True, sys.stderr)
    log = lambda *x: print(time.strftime("%H:%M:%S"), *x, file=sys.stdout.base, flush=True)
    import priority
    priority.apply()
    priority.follow()
    hub = socket.create_server(("127.0.0.1", 0), backlog=64)
    note = os.path.join(d, "port.json")
    with open(note + ".new", "w", encoding="utf-8") as f:
        json.dump(dict(port=hub.getsockname()[1], word=word, pid=os.getpid(), version=version()), f)
    os.replace(note + ".new", note)
    log(f"camera of {style}, {tabs_of()} tabs, process {os.getpid()}")
    cam, calls, heavy, here = [], [], threading.Lock(), threading.Lock()

    def ready():
        """numpy, the browser code and the rest: with the first order, and the port is open before"""
        with heavy:
            if not cam:
                import prove
                cam.append(Camera(d, me, log))
                prove.DESK = cam[0]
        import prove
        return prove, cam[0]

    def over():
        try:
            if (where(d) or {}).get("pid") == os.getpid():
                os.unlink(note)
        except OSError:
            pass
        if cam:
            cam[0].look._shut(cam[0].own, 10)
        log("camera closed")
        os._exit(0)

    def prove_(q, o):
        prove, c = ready()
        with c.cv:
            c.orders.append(o)
        try:
            return prove.main(q["argv"], q["cwd"], q.get("no_gsap"), q.get("times"))
        finally:
            with c.cv:
                o.over = True
                c.orders.remove(o)
                c.cv.notify_all()

    def one(s):
        gate, order = threading.Lock(), None

        def put(x):
            with gate:
                try:
                    s.sendall((json.dumps(x, ensure_ascii=False) + "\n").encode("utf-8", "replace"))
                except OSError:                                       # the caller was stopped: the order is finished all the same
                    if order:
                        order.alive = False
        try:
            with s, s.makefile("r", encoding="utf-8", newline="\n") as f:
                q = json.loads(f.readline() or "{}")
                if q.get("word") != word:
                    return
                if q["do"] != "prove":
                    if q["do"] in ("stop", "retire"):
                        state["end"] = q["do"]
                    c = cam[0] if cam else None
                    return put(dict(pid=os.getpid(), orders=state["now"], done=state["n"], line=len(c.todo) if c else 0, tabs=tabs_of(), end=state["end"]))
                with here:
                    if state["end"]:
                        return                                        # the caller starts the next server
                    state["now"] += 1
                    state["no"] = state.get("no", 0) + 1
                    calls.append(put)
                    order = Order(state["no"], lambda t, err=False: put({"began": err} if t is None else {"say": t, "err": 1} if err else {"say": t}))

                def gone():
                    try:
                        while f.readline():
                            pass
                    except (OSError, ValueError):
                        pass
                    order.alive = False
                threading.Thread(target=gone, daemon=True).start()
                me.say, me.order, code, t = order.say, order, 1, time.time()
                try:
                    code = prove_(q, order) or 0
                except SystemExit as e:
                    code = e.code if isinstance(e.code, int) else 0 if e.code is None else 1
                    if isinstance(e.code, str):
                        print(e.code, file=sys.stderr)
                except Exception as e:  # noqa: BLE001
                    import traceback
                    sys.stderr.base.write(traceback.format_exc())
                    print(f"prove: {type(e).__name__}: {e}", file=sys.stderr)
                finally:
                    me.say = me.order = None
                    with here:
                        state["now"] -= 1
                        state["n"] += 1
                        state["last"] = time.time()
                log(f"order {order.no} {' '.join(sorted(order.ids)) or ' '.join(q['argv'][1:])}: {(order.began or time.time()) - t:.0f} s in line, {time.time() - t:.0f} s in all, code {code}"
                    + ("" if order.alive else ", its caller had gone") + f", {priority.memory()[1] or 0:.1f} GB free")
                put({"code": code})
        except (OSError, ValueError, KeyError):
            pass
        finally:
            if put in calls:
                calls.remove(put)

    def watch():
        while True:
            time.sleep(1)
            with here:
                rest = not state["now"]
                ends = state["end"] == "stop" or rest and (state["end"] or time.time() - state["last"] > IDLE_S or not os.path.isdir(style) or not os.path.exists(note) or
                                                           closed(os.path.dirname(style), t0) and time.time() - state["last"] > 3)
                if ends:
                    state["end"] = state["end"] or "over"
            if ends:
                for put in list(calls):                               # `stop` in the middle of their orders
                    put({"say": "the camera was stopped by hand\n", "err": 1})
                    put({"code": 1})
                over()
    threading.Thread(target=watch, daemon=True).start()
    while True:
        s, _ = hub.accept()
        threading.Thread(target=one, args=(s,), daemon=True).start()


def main(argv):
    if argv[:1] == ["_serve"]:
        return serve(argv[1])
    if len(argv) == 2 and argv[0] in ("status", "stop"):
        style = kit(argv[1])
        j = style and where(home(style))
        a = j and small(j, {"status": "hello"}.get(argv[0], "stop"))
        print(json.dumps(a) if a else "no camera runs for this kit")
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
