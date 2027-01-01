"""film_server.py - one server per film for stills, late texts and scene events. The first who asks starts it, it ends by itself, no window opens.

    python film_server.py look PROJECT ID ID --who w6 --out look/w6.jpg --wait 60 [--all] [--json FILE]    -> the sheet, the notes, the late texts, in one call
    python film_server.py review PROJECT ID ID ... --out review/0_80 [--wait 100]      -> review/0_80_1.jpg, 0_80_2.jpg ...: sheets for a reviewer, of any scenes that are written, nothing has to be
                                                filmed: each scene just after it begins, once a second and just before it ends, with film second and second of the scene. Exit 3: not all there yet, call it again
    python film_server.py stop PROJECT          python film_server.py status PROJECT

    import film_server                                                 # only the standard library
    r = film_server.look(project, ids, who="w6", sheet="look/w6.jpg", wait=60)          # None = no server here: go the old way
    r["ready"]    False: `wait` seconds are over; r["waiting"] names the scenes that are not there yet, the others are on the sheet. The server goes on: ask again
    r["stills"]   lines to print        r["late"]    lines to print, [] = every text is complete in time
    r["sheets"]   the files; the .json beside each says which still lies where       r["changed"]  ids that are on it
    r["events"]   {id: [what happens in the scene and when]}        r["errors"]  {id: why it cannot be shown}        r["seconds"]

HOW IT WORKS. One process holds a fixed number of tabs ($VSR_FILM_TABS, else 5, 3 under 24 GB, 2 under 12 GB) of a browser of its own, whatever else runs. A scene is one job:
its page is opened once for its events and its moments, then for its pictures. Whoever asks has ONE place in the line (`who`; without it the path of the sheet): a newer order replaces what
of the older one has not begun. Short orders come first, a long one moves up while it waits. A scene whose text, pictures, clips and theme are the same is answered from
the store. The pictures of clips are decoded without the common ffmpeg gate and kept (look.Pics). A scene counts as looked at when the answer was taken, not before.
The asker is small: it sends a line, waits, prints. When the server does not answer, look.py and shotbook.py do the work themselves, as before."""
import hashlib
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import film_rate  # noqa: E402
PARTS = ("film_server.py", "../look.py", "scene_clock.py", "scene_events.js", "tabs.py", "cdp_direct.py")
IDLE = float(os.environ.get("VSR_SERVER_IDLE") or 900)                 # s without an order: it ends
HIDDEN = 0x08000000 if os.name == "nt" else 0


# ------------------------------------------------------------------------------------------------- the small side: who asks
def home(project):
    who = "" if os.name == "nt" else f"_{os.getuid()}"
    d = Path(tempfile.gettempdir()) / f"vsr_look{who}" / f"server_{hashlib.sha1(str(Path(project).resolve()).lower().encode()).hexdigest()[:16]}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def version():
    """another number = the programs were changed: the old server ends, a new one starts"""
    return hashlib.sha1("|".join(str((HERE / f).stat().st_mtime_ns) for f in PARTS).encode()).hexdigest()[:12]


def serves(project):
    """is this a film with scenes (a kit's pack goes the old way), and may a server run?"""
    return os.environ.get("VSR_SERVER") != "0" and (Path(project) / "build" / "shots").is_dir() and (Path(project) / "compositions").is_dir()


def _port(d):
    try:
        return json.loads((d / "port.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _send(j, msg, wait):
    """one line to the server, one line back"""
    with socket.create_connection(("127.0.0.1", j["port"]), timeout=5) as s:
        s.settimeout(wait)
        s.sendall(json.dumps(dict(msg, token=j["token"])).encode() + b"\n")
        with s.makefile("rb") as f:
            line = f.readline()
        if not line:
            raise OSError("no answer")
        r = json.loads(line)
        if r.get("ready") is not None:
            s.sendall(b"ok\n")                                            # taken: from now on these scenes count as looked at
        return r


def alone(cmd, cwd, log, mode="a", env=None):
    """starts a program that stays when its caller ends or is stopped with everything below it (a time limit of a shell, a stopped command): a small program starts it and
    ends at once, so nothing leads from the caller to it. No window"""
    with open(log, mode, encoding="utf-8") as f:
        kw = dict(stdin=subprocess.DEVNULL, stdout=f, stderr=f, cwd=str(cwd), close_fds=True, env=env)
        cmd = [str(x) for x in cmd]
        if os.name != "nt":
            subprocess.Popen(cmd, start_new_session=True, **kw)
            return
        me = [sys.executable, "-I", "-S", "-c", "import subprocess,sys\nf=0x08000200\nfor x in (f|0x01000000,f):\n try:\n  subprocess.Popen(sys.argv[1:],creationflags=x,stdin=subprocess.DEVNULL)\n  break\n except OSError: pass", *cmd]
        try:
            subprocess.Popen(me, creationflags=HIDDEN | 0x01000000, **kw).wait(30)
        except OSError:                                                     # this job lets nobody out
            subprocess.Popen(me, creationflags=HIDDEN, **kw).wait(30)


def _begin(project, d):
    """starts the server, once, whoever asks at the same time -> its port, or None"""
    f = open(d / "start.lock", "a+")
    t0 = time.time()
    try:
        while True:                                                         # one after the other
            try:
                if os.name == "nt":
                    import msvcrt
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.time() - t0 > 40:
                    return None
                time.sleep(.05)
        j = _port(d)
        if j and j["version"] == version():
            try:
                if _send(j, {"do": "hello"}, 5):
                    return j
            except (OSError, ValueError):
                pass
        if j:
            try:
                _send(j, {"do": "stop"}, 5)
            except (OSError, ValueError):
                pass
        (d / "port.json").unlink(missing_ok=True)
        cmd = [sys.executable, str(Path(__file__).resolve()), "_serve", str(Path(project).resolve())]
        env = {k: v for k, v in os.environ.items() if k != "VSR_CLOCK"}
        alone(cmd, d, d / "log.txt", "a", env)
        t = time.time()
        while time.time() - t < 45:
            j = _port(d)
            if j:
                return j
            time.sleep(.05)
        return None
    finally:
        f.close()


def ask(project, msg, wait=60):
    """the answer of the film's server, or None when there is none"""
    if not serves(project):
        return None
    d = home(project)
    for _ in range(3):
        try:
            j = _port(d)
            if not j or j["version"] != version():
                j = _begin(project, d)
            if not j:
                return None
            r = _send(j, dict(msg, wait=wait), wait + 20)
            if not r.get("ended"):
                return r
            time.sleep(1)                                                   # it was just ending: a new one is started
        except (OSError, ValueError, KeyError) as e:
            if isinstance(e, TimeoutError):                                 # it does not answer at all
                return None
            try:                                                            # it has gone, or ends just now
                if _port(d) == j:
                    (d / "port.json").unlink(missing_ok=True)
            except (OSError, UnboundLocalError):
                pass
            time.sleep(.2)
    return None


def look(project, ids, who=None, sheet=None, wait=60, changed=True, words=None, cols=0, late=True, plain="events"):
    """stills, late texts and events of these scenes in one call: see above. ids may be given as for `look.py stills` too (ID@0.5,1.2); plain: what an ID without @ means"""
    r = ask(project, dict(do="look", ids=[str(i) for i in ids], who=str(who or (Path(sheet).resolve() if sheet else os.getpid())), sheet=str(Path(sheet).resolve()) if sheet else None,
                          changed=bool(changed), words=str(Path(words).resolve()) if words else None, cols=cols, late=bool(late), plain=plain), wait)
    return None if r is None or r.get("fault") else r


def review(project, ids, out, wait=100):
    """the sheets for a reviewer (see above) -> {"ready", "waiting", "sheets", "errors", "seconds"} or None. `out` without an ending: OUT_1.jpg, OUT_2.jpg ...
    They show the scenes as they are written: how one comes in over the one before is made by the book and seen in the filmed stretch only"""
    out = Path(out).resolve()
    r = ask(project, dict(do="look", review=True, ids=[str(i) for i in ids], who=f"review {out.stem}", sheet=str(out.with_name(out.stem + ".jpg") if out.suffix != ".jpg" else out), changed=False, words=None, cols=5, late=False, plain="review"), wait)
    return None if r is None or r.get("fault") else r


def events(project, ids, wait=100):
    """{id: events} of these scenes, or None"""
    r = ask(project, dict(do="events", ids=list(ids), who=f"events {os.getpid()} {secrets.token_hex(2)}"), wait)
    return None if r is None or r.get("fault") or not r["ready"] else r["events"]


def cli_stills(a):
    """`look.py stills PROJECT ... --out SHEET` over the server -> its exit code, or None: this call is not for the server"""
    import argparse
    ap = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    ap.add_argument("project")
    ap.add_argument("scenes", nargs="*")
    ap.add_argument("--changed", action="store_true")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cols", type=int, default=0)
    try:
        if any(x in ("-h", "--help") or x.startswith("--full") for x in a):
            return None
        o = ap.parse_args(a)
    except SystemExit:
        return None
    if not serves(o.project) or not o.scenes and not o.changed:
        return None
    _clock_in()
    t0 = time.time()
    while True:                                                             # this command waits until all is there, as it always did
        r = look(o.project, o.scenes, None, o.out, 100, o.changed, cols=o.cols, late=False, plain="three")
        if r is None or r["ready"] or r.get("replaced") or time.time() - t0 > 900:
            break
    if r is None:
        return None
    if r.get("replaced"):
        print("a newer call for the same sheet has taken this one's place")
        return 0
    print("\n".join(r["stills"]), flush=True)
    return 1 if r["errors"] or not r["ready"] else 0


def _clock_in():
    try:
        import clock
        clock.auto()
    except Exception:  # noqa: BLE001
        pass


# ------------------------------------------------------------------------------------------------- the server
def tabs_of():
    env = (os.environ.get("VSR_FILM_TABS") or "").strip()
    if env.isdigit() and int(env) > 0:
        return min(6, int(env))
    import priority
    gb = priority.memory()[0]
    return 1 if priority.power() == "light" else 2 if gb and gb < 12 else 3 if gb and gb < 24 else 5


def every_second(d):
    """the moments of a scene of d seconds that a reviewer sees"""
    at, last = [min(.12, d / 4)], max(d / 2, d - .12)
    while at[-1] + 1 < d - .4:
        at.append(at[-1] + 1)
    return tuple(round(t, 3) for t in dict.fromkeys(at + [last]))


class Task:
    """one scene to open: at these times (None = the moments that matter; () = only its events)"""

    def __init__(self, sid, file, times):
        self.sid, self.file, self.times, self.key, self.state, self.res, self.orders = sid, file, times, None, "waits", None, []
        self.t0 = self.at = time.time()
        self.said = ""


class Order:
    def __init__(self, who):
        self.who, self.t0, self.tasks, self.gone = who, time.time(), [], False

    def left(self):
        return sum(t.state != "done" for t in self.tasks)


class Server:
    KEEP = 900                                                              # MB of small stills in the store

    def __init__(self, project):
        import threading
        import look as L
        import scene_clock as C
        import shotbook as B
        import priority
        self.L, self.C, self.B, self.P, self.d, self.people = L, C, B, Path(project).resolve(), home(project), priority.People("stills")
        self.own = self.d.parent / f"sv_{self.d.name[7:15]}"                 # its browser
        self.store = self.d / "store"
        self.store.mkdir(exist_ok=True)
        self.cv, self.todo, self.now, self.last, self.orders, self.end, self.n = threading.Condition(), [], [], time.time(), {}, False, 0
        self.pics, self.js, self.words_ = L.Pics(6), C.JS.read_text(encoding="utf-8"), {}
        self.tidy()

    def tidy(self):
        files, room = [], self.KEEP * 1e6
        for f in self.store.iterdir():
            try:
                files.append((f.stat().st_mtime, f.stat().st_size, f))
            except OSError:
                pass
        for _, n, f in sorted(files, reverse=True):
            room -= n
            if room < 0:
                f.unlink(missing_ok=True)

    # what a scene is made of: another key = another still, or other events
    def pic_key(self, sc, times):
        return hashlib.sha1(f"{self.L.made_of(sc)}|{times}|{self.L.ENGINE}|1".encode()).hexdigest()[:24]

    def ev_key(self, sc):
        css = self.P / "theme.css"
        return hashlib.sha1((self.js + (css.read_text(encoding="utf-8") if css.exists() else "") + sc.file.read_text(encoding="utf-8")).encode()).hexdigest()

    def kept(self, sc, times):
        r = self.C.read(self.store / f"{self.pic_key(sc, times)}.json")
        return r if r and all((self.store / c).exists() for c in r["cells"]) else None

    def kept_events(self, sid, sc):
        """what is known of this scene as it is now; a scene without its record has no clock, so no events"""
        r = self.C.read(self.P / "build" / "events" / f"{sid}.json", {})
        return r["events"] if r.get("key") == self.ev_key(sc) else None if (self.P / "build" / "shots" / f"{sid}.json").exists() else []

    def keep_events(self, sid, key, ev, **more):
        d = self.P / "build" / "events"
        d.mkdir(parents=True, exist_ok=True)
        n = d / f"{sid}.{os.getpid()}.{secrets.token_hex(2)}"
        n.write_text(json.dumps(dict(key=key, events=ev, **more), ensure_ascii=False), encoding="utf-8", newline="\n")
        self.L.move(n, d / f"{sid}.json")

    # ------------------------------------------------------------ the line
    def pick(self):
        """the next scene: of the order that has the fewest left, a long one moves up while it waits"""
        now = time.time()
        rank = lambda t: min((o.left() - (now - o.t0) / 5, o.t0) for o in t.orders)
        t = min(self.todo, key=rank)
        self.todo.remove(t)
        self.now.append(t)
        t.state, t.at = "runs", now
        return t

    def tab(self):
        """one tab: takes the next scene from the line, for as long as the server lives"""
        desk, site, free = self.L.Desk(self.own), self.L.Site(self.P, self.d, keep=True), time.time()
        desk.site = site
        while not self.end:
            with self.cv:
                if not self.todo:
                    self.cv.wait(5)
                if not self.todo:
                    t = None
                else:
                    t = self.pick()
            if t is None:
                if desk.f and time.time() - free > 20:                      # an empty page: the memory of the last scene goes
                    desk._leave()
                continue
            try:
                self.one(desk, t)
            except BaseException as e:  # noqa: BLE001
                t.res = dict(error=f"{t.sid}: {(str(e).splitlines() or [type(e).__name__])[0][:300]}")
            if time.time() - t.at > 6:                                      # what a slow one waited for
                print(f"{time.strftime('%H:%M:%S')}   {t.sid} took {time.time() - t.at:.1f} s, after {t.at - t.t0:.1f} s in line" + (f": {t.said}" if t.said else ""), flush=True)
            free = self.last = time.time()
            with self.cv:
                t.state = "done"
                self.now.remove(t)
                self.n += 1
                self.cv.notify_all()
        desk.close()
        site.close()

    def one(self, desk, t):
        """opens the scene once for its events and moments, then for its pictures"""
        L, out = self.L, {}
        sc = L.Scene(self.P, str(t.file))
        key, ekey = self.pic_key(sc, t.times), self.ev_key(sc)
        t.key = (key, ekey)
        ev, old = self.kept_events(t.sid, sc), self.kept(sc, t.times) if t.times != () else None
        rec = self.P / "build" / "shots" / f"{t.sid}.json"
        r = self.C.read(rec, {})
        if ev is not None and (old or t.times == ()):
            t.res = dict(old or {}, events=ev)
            return
        cells, times, got = {}, t.times and list(t.times), {}

        def save(i, _t, data):
            from PIL import Image
            import io
            im = Image.open(io.BytesIO(data))
            im.draft("RGB", (1000, 1000 * im.height // im.width))
            im = im.convert("RGB").resize((1000, round(1000 * im.height / im.width)), Image.LANCZOS)
            f = self.store / f"{key}_{i}.jpg"
            im.save(f, quality=92)
            cells[i] = f.name
        for go in (1, 2, 3):
            q = L.Job(L.Stage(self.P, [sc]), times if t.times != () else [], save)
            if ev is None and r.get("start_f") is not None and not got:
                q.walk = (self.js, t.sid, (r.get("cut_f", r["start_f"]) - r["start_f"]) / film_rate.of(self.P), 30, 1000 * self.C.PAGE_S)
            cells.clear()
            try:
                L._film(desk, q, "jpeg", 92, self.pics)
                break
            except RuntimeError as e:
                q.error = str(e)
                break
            except Exception as e:  # noqa: BLE001                          (the tab closed or hung: once more in a new one)
                q.error = (str(e).splitlines() or [type(e).__name__])[0][:300]
                if go == 3 or go == 2 and "Error" in q.error:
                    break
                desk.again()
            finally:
                got = q.walked or got
                t.said += " ".join(f"{k} {v:.1f}" for k, v in q.took.items()) + "; "
        if q.error:
            out["error"] = q.error if q.error.startswith(sc.name) else f"{sc.name}: {q.error}"
        if got and not got.get("error"):
            ev = self.C.number(got["events"])
            if got.get("step", 1) > 1:
                out["heavy"] = f"{t.sid}: a heavy page, read every {got['step']} frames in {got['ms'] / 1000:.0f} s: its times are right to {got['step'] / 30:.2f} s"
            self.keep_events(t.sid, ekey, ev)
        elif ev is None and r.get("start_f") is not None:
            out["marks"] = f"{t.sid}: its events cannot be read in the browser ({got.get('error') or q.error or '?'}), taken from the marks of its page"[:260]
            ev = self.C.marks(sc.src)
            if re.search("too heavy|no answer", out["marks"]):                                # kept too: the next call would wait for it again
                self.keep_events(t.sid, ekey, ev, marks=True)
        out["events"] = ev or []
        if t.times != () and not q.error:
            row = dict(name=sc.name, times=q.times, cells=[cells[i] for i in sorted(cells)], notes=L.said_lines(q) + L.plain_lines(sc), made=L.made_of(sc))
            if self.pic_key(L.Scene(self.P, str(t.file)), t.times) == key:  # nobody has written it meanwhile
                (self.store / f"{key}.json").write_text(json.dumps(row), encoding="utf-8")
            out.update(row)
        t.res = out

    def join(self, o, sid, file, times):
        """this scene for this order: the job that waits already, the one that runs when the scene has not changed since, or a new one"""
        for t in self.todo:
            if t.sid == sid and t.times == times:
                break
        else:
            t = None
            for x in self.now:
                if x.sid == sid and x.times == times and x.key:
                    try:
                        sc = self.L.Scene(self.P, str(file))
                        t = x if x.key == (self.pic_key(sc, times), self.ev_key(sc)) else None
                    except (SystemExit, OSError):
                        pass
            if t is None:
                t = Task(sid, file, times)
                self.todo.append(t)
        t.orders.append(o)
        o.tasks.append(t)
        return t

    def replace(self, o):
        """a newer order of the same one: what of the older has not begun goes"""
        old = self.orders.get(o.who)
        if old:
            old.gone = True
            for t in old.tasks:
                if old in t.orders:
                    t.orders.remove(old)
                if t.state == "waits" and not t.orders and t in self.todo:
                    self.todo.remove(t)
        self.orders[o.who] = o

    # ------------------------------------------------------------ the answers
    def words(self, given):
        P = self.P
        w = Path(given) if given else next((f for f in (P / "words.json", P.parent / "build" / "words.json", P / "build" / "words.json") if f.exists()), None)
        k = w and (str(w), w.stat().st_mtime_ns)
        if k not in self.words_:
            self.words_ = {k: self.B.word_clock(w)}
        return self.words_[k]

    def look(self, m):
        """-> (answer, what to write down once it was taken)"""
        L, t0, o = self.L, time.time(), Order(m["who"])
        lines, errors, want, files = [], {}, [], []
        was = L.Looked(self.P).read() if m["changed"] else {}
        comps = {f.stem.lower(): f for f in (self.P / "compositions").glob("*.html")}
        for x in m["ids"] or sorted(comps):
            name, times = L.moments_of(x)
            times = None if times == "three" and m["plain"] == "events" else times
            hit = [comps[name.lower()]] if name.lower() in comps else [f for n, f in sorted(comps.items()) if n.startswith(name.lower())]
            if not hit or len(hit) > 1 and not m["changed"]:
                errors[name] = f"no scene {name}" if not hit else f"{name} is the start of {len(hit)} scenes"
            files += [(f, times) for f in hit]
        files = list(dict.fromkeys(files))
        ready, evs = {}, {}
        for f, times in files:
            try:
                sc = L.Scene(self.P, str(f))
            except SystemExit as e:                                         # somebody is writing it
                (lines.append(f"  {f.stem}: passed over ({e})") if m["changed"] else errors.update({f.stem: str(e)}))
                continue
            if m["changed"]:
                times = None
            elif m.get("review"):
                times = every_second(sc.dur or 3.)
            elif times == "three":
                d = sc.dur or 3.
                times = (round(min(.12, d / 4), 3), round(d / 2, 3), round(d - min(.12, d / 4), 3))
            ev = self.kept_events(sc.name, sc)
            if m["changed"] and was.get(sc.name) == L.made_of(sc):
                times = ()                                                  # looked at already
            old = self.kept(sc, times) if times != () else {}
            if times != ():
                want.append((sc.name, times))
            if ev is not None and (old or times == ()):
                ready[(sc.name, times)] = dict(old, events=ev)
            else:
                evs[(sc.name, times)] = f
                if len(evs) <= 8:                                           # their clips are decoded before the page is open
                    L.ahead(L.Stage(self.P, [sc]), times or (), self.pics)
        if m["changed"]:
            lines.append(f"{len(want)} of {len(files)} scenes changed since their last still" + (": " + " ".join(n for n, _ in want) if want else ""))
        with self.cv:
            self.replace(o)
            jobs = {k: self.join(o, k[0], f, k[1]) for k, f in evs.items()}
            self.cv.notify_all()
            self.cv.wait_for(lambda: o.gone or self.end or not o.left(), timeout=max(.1, m["wait"] - (time.time() - t0)))
        res = {**ready, **{k: t.res for k, t in jobs.items() if t.state == "done"}}
        waiting = [k[0] for k, t in jobs.items() if t.state != "done"]
        errors.update({k[0]: r["error"] for k, r in res.items() if r.get("error")})
        shown, sheets = [(n, res[(n, t)]) for n, t in want if res.get((n, t), {}).get("cells")], []
        lines += [x for _, r in shown for x in r["notes"]]
        if m["sheet"] and shown and not o.gone:
            sheets = self.sheet(shown, Path(m["sheet"]), m)
        a = dict(ready=not waiting, replaced=o.gone, waiting=waiting, changed=[n for n, _ in shown], sheets=[str(f) for f in sheets], errors=errors, events={k[0]: r["events"] for k, r in res.items() if "events" in r})
        if m["late"] and not o.gone:
            got = [r[x] for r in res.values() for x in ("heavy", "marks") if r.get(x)]
            a["late"] = got + ["  " + self.C.late_line(x) for x in self.C.late(self.P, set(a["events"]), self.words(m["words"]), E=a["events"])]
        a["seconds"] = round(time.time() - t0, 1)
        if sheets:
            lines.append(f"{', '.join(a['sheets'])}: {sum(len(r['cells']) for _, r in shown)} stills of {len(shown)} scenes in {a['seconds']} s")
        if waiting:
            lines.append(f"not ready yet: {' '.join(waiting)}; they are being made, the next call has them")
        if errors:
            lines.append("NOT SHOWN: " + "\n  ".join(errors.values()))
        a["stills"] = lines
        return a, {n: r["made"] for n, r in shown}

    def sheet(self, shown, out, m):
        """the small stills on one sheet, or on two and more when it would be too long to read"""
        from PIL import Image
        L = self.L
        if m.get("review"):
            return self.for_review(shown, out)
        cols = m["cols"] or min(5, max(2, max(len(r["cells"]) if t else 5 for (_, r), t in zip(shown, [not m["changed"]] * len(shown)))))
        w, ims, say = 2000 // cols, [], L.spoken(self.P)
        for name, r in shown:
            for t, c in zip(r["times"], r["cells"]):
                im = Image.open(self.store / c).convert("RGB")
                im = L.tag(im.resize((w, round(w * im.height / im.width)), Image.LANCZOS), f"{name} {t:g}")
                ims.append((name, t, im.height, L.under(im, say(name, t))))
        h = max(x.height for *_, x in ims)
        most = cols * max(4, 2000 // h) if m["changed"] else 10 ** 6
        files = []
        for k in range(0, len(ims), most):
            part, f = ims[k:k + most], out if not k else out.with_name(f"{out.stem}_{k // most + 1}{out.suffix}")
            new = f.with_name(f"{f.stem}.{secrets.token_hex(3)}{f.suffix}")
            L.sheet([x for *_, x in part], cols, new)
            L.move(new, f)
            f.with_suffix(".json").write_text(json.dumps([dict(id=n, t=t, file=f.name, x=c % cols * w, y=c // cols * h, w=w, h=tall) for c, (n, t, tall, _) in enumerate(part)]), encoding="utf-8")
            files.append(f)
        return files

    def for_review(self, shown, out):
        """35 pictures a sheet, in the order of the film"""
        from PIL import Image
        L, ims, files, W, H, say = self.L, [], [], 5, 7, self.L.spoken(self.P)
        for old in out.parent.glob(f"{out.stem}_[0-9]*.jpg"):
            if re.fullmatch(re.escape(out.stem) + r"_\d+", old.stem):
                old.unlink(missing_ok=True)
        for name, r in shown:
            a = self.C.read(self.P / "build" / "shots" / f"{name}.json", {}).get("start_f", 0) / film_rate.of(self.P)
            ims += [(a + t, f"{name} {int((a + t) // 60)}:{(a + t) % 60:04.1f} +{t:.1f}", c, say(name, t)) for t, c in zip(r["times"], r["cells"])]
        ims.sort(key=lambda x: x[0])
        for k in range(0, len(ims), W * H):
            f = out.with_name(f"{out.stem}_{k // (W * H) + 1}.jpg")
            new = f.with_name(f"{f.stem}.{secrets.token_hex(3)}.jpg")
            cells = [Image.open(self.store / c).convert("RGB") for *_, c, _ in ims[k:k + W * H]]
            L.sheet([L.under(L.tag(im.resize((384, round(384 * im.height / im.width)), Image.LANCZOS), text, 13), words, 12) for im, (_, text, _, words) in zip(cells, ims[k:k + W * H])], W, new)
            L.move(new, f)
            files.append(f)
        return files

    def events(self, m):
        t0, o, out, jobs = time.time(), Order(m["who"]), {}, {}
        with self.cv:
            self.orders[o.who] = o
        for i in m["ids"]:
            f = self.P / "compositions" / f"{i}.html"
            try:
                sc = self.L.Scene(self.P, str(f))
            except SystemExit:
                continue
            ev = self.kept_events(i, sc)
            if ev is None:
                jobs[i] = f
            else:
                out[i] = ev
        with self.cv:
            jobs = {i: self.join(o, i, f, ()) for i, f in jobs.items()}
            self.cv.notify_all()
            self.cv.wait_for(lambda: self.end or not o.left(), timeout=m["wait"])
            self.orders.pop(o.who, None)
        out.update({i: t.res["events"] for i, t in jobs.items() if t.state == "done" and "events" in t.res})
        return dict(ready=all(t.state == "done" for t in jobs.values()), events=out, seconds=round(time.time() - t0, 1))

    def answer(self, s):
        """one asker"""
        try:
            s.settimeout(10)
            f = s.makefile("rb")
            m = json.loads(f.readline() or b"{}")
            if m.get("token") != self.token:
                return
            self.last, note = time.time(), None
            if m["do"] == "stop":
                self.end = True
                r = dict(ok=1)
            elif self.end:
                r = dict(ended=1)
            elif m["do"] in ("look", "events"):
                try:
                    with self.people:                                       # the camera steps back meanwhile
                        r, note = self.look(m) if m["do"] == "look" else (self.events(m), None)
                    if self.end and not r["ready"]:
                        r, note = dict(ended=1), None
                except Exception as e:  # noqa: BLE001                      (the asker goes the old way)
                    import traceback
                    traceback.print_exc()
                    r = dict(fault=f"{type(e).__name__}: {e}")
                self.last = time.time()
                if m["do"] == "look" and "ready" in r:
                    print(f"{time.strftime('%H:%M:%S')} {Path(m['who']).stem}: {len(r['changed'])} on the sheet, {len(r['waiting'])} wait, {len(r['errors'])} faults, {r['seconds']} s; in line {len(self.todo)}", flush=True)
            else:
                r = dict(ok=1, pid=os.getpid(), line=len(self.todo), works=len(self.now), made=self.n, tabs=self.k)
            s.sendall(json.dumps(r).encode() + b"\n")
            if note:
                s.settimeout(5)
                if f.readline().strip() == b"ok":
                    self.L.Looked(self.P).add(note)
        except (OSError, ValueError, KeyError):
            pass
        finally:
            s.close()

    def run(self):
        import threading
        self.k, self.token = tabs_of(), secrets.token_hex(12)
        os.environ["VSR_STILL_TABS"] = str(self.k)
        for _ in range(self.k):
            threading.Thread(target=self.tab, daemon=True).start()
        door = socket.create_server(("127.0.0.1", 0), backlog=64)
        door.settimeout(1)
        import host
        app = host.owner()
        new = self.d / "port.new"
        new.write_text(json.dumps(dict(port=door.getsockname()[1], token=self.token, pid=os.getpid(), version=version())), encoding="utf-8")
        os.replace(new, self.d / "port.json")
        print(f"{time.strftime('%H:%M:%S')} server of {self.P}: {self.k} tabs", flush=True)
        n = 0
        while not self.end:
            try:
                s, _ = door.accept()
                threading.Thread(target=self.answer, args=(s,), daemon=True).start()
            except TimeoutError:
                pass
            except OSError:
                break
            if time.time() - self.last > IDLE and not self.todo and not self.now or not self.P.is_dir() or host.gone(app):
                break
            if self.n - n > 60:
                n = self.n
                self.pics.trim()
        self.end = True
        j = _port(self.d)
        if j and j["pid"] == os.getpid():
            (self.d / "port.json").unlink(missing_ok=True)
        door.close()
        with self.cv:
            self.cv.notify_all()
        t = time.time()
        while self.now and time.time() - t < 20:                            # the scene in hand
            time.sleep(.1)
        time.sleep(.5)                                                      # and its answer
        self.pics.close()
        self.L._shut(self.own, 10)


def _serve(project):
    sys.path[:0] = [str(HERE.parent), str(HERE)]
    d = home(project)
    if (d / "log.txt").stat().st_size > 2e6:
        (d / "log.txt").write_text("", encoding="utf-8")
    import look as L
    import priority
    lock = L._lock(d / "serve.lock")
    t = time.time()
    while not lock and time.time() - t < 30:                                # the one before is just ending
        time.sleep(.2)
        lock = L._lock(d / "serve.lock")
    if not lock:
        return
    L.STUCK = 90                                                            # a tab that says nothing for 45 s is closed and the scene goes to a new one
    os.environ["VSR_CLOCK"] = "server"                                      # the asker's minutes count, not these
    L.outside()
    priority.apply(priority.first())                                        # what writers wait for: the level of the camera, never above normal
    Server(project).run()
    os._exit(0)


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "_serve":
        return _serve(a[1])
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    if len(a) == 2 and a[0] in ("stop", "status"):
        j = _port(home(a[1]))
        try:
            return print(json.dumps(_send(j, {"do": a[0]}, 10)) if j else "no server runs for this film")
        except (OSError, ValueError):
            return print("no server runs for this film")
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("look", "review"))
    ap.add_argument("project")
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--who", help="one place in the line for each writer: w6")
    ap.add_argument("--out", help="the sheet")
    ap.add_argument("--wait", type=float, default=60)
    ap.add_argument("--all", action="store_true", help="also the scenes that have not changed since their last still")
    ap.add_argument("--words")
    ap.add_argument("--json", help="the whole answer, for a program")
    o = ap.parse_args(a)
    _clock_in()
    if o.do == "review":
        if not o.out or not o.ids:
            sys.exit("review PROJECT ID ID ... --out review/0_80")
        r = review(o.project, o.ids, o.out, o.wait)
        if r is None:
            print("no server for this folder: fast_render.py --stretch makes the sheets of what is filmed")
            return 4
        print("\n".join([f"{', '.join(r['sheets']) or 'no sheet'}: {len(r['changed'])} scenes, a picture a second, each one's first and last too, in {r['seconds']} s"]
                        + ([f"NOT READY YET, call it again: {' '.join(r['waiting'])}"] if r["waiting"] else []) + [f"NOT SHOWN {i}: {e}" for i, e in r["errors"].items()]))
        return 0 if r["ready"] else 3
    r = look(o.project, o.ids, o.who, o.out, o.wait, not o.all, o.words)
    if r is None:
        print("no server for this folder: look.py stills and shotbook.py late do it")
        return 4
    if o.json:
        Path(o.json).write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    print("\n".join(["STILLS", *r["stills"], "LATE", *(r.get("late") or (["  OK: every text and marker is complete in time"] if r["ready"] else [])), f"({r['seconds']} s)"]))
    return 0 if r["ready"] else 3


if __name__ == "__main__":
    sys.exit(main())
