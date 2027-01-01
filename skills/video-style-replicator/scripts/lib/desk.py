"""desk.py - one small server for the clip work of the whole computer: `source_queue.py cut`, `clip_index.py look`, `material.py crops`.

A command of a writer is then only a few lines of Python: it hands its words over, prints the answer and gives back the exit code. It starts at once and
holds 12 MB while it waits, where every command used to load numpy and Pillow for itself (12 writers: 12 times, on a machine short of memory).
Nobody has to start or stop it: the first command does, and it ends by itself after 30 minutes without work. It writes nothing into the film but what
the commands write. What a stopped command has ordered is done all the same, so nothing stays half made.
All clips and looks of all callers share some places (class Line), on the processor: the graphics card belongs to the film camera. Looks, clips and slower takes have places of their own,
so a long or slowed cut holds up no strip and no short cut. The clips of a short order come before those of a long one, which moves up while it waits. desk/items.csv says of each what it was, how long it waited and how long it took. An order that takes longer than 20 s says so and why. Orders of several writers for the same seconds of one video are seen here and named at once,
and an order for a clip that somebody has ordered again is thrown away. While orders are in hand the film camera steps back (priority.People).

    python desk.py status | stop           VSR_DESK=off: every command does its own work, as before (it also does when the server does not answer)

A changed script gets a server of its own: the name of the server holds the times of the scripts."""
import json
import os
import socket
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
PARTS = [os.path.join(HERE, x) for x in ("desk.py", "cut_orders.py", "priority.py")] + [os.path.join(UP, x) for x in ("clip_index.py", "material.py", "source_queue.py")]
ROOT = os.environ.get("VSR_DESK_DIR") or os.path.join(os.path.expanduser("~"), ".cache", "video-style-replicator", "desk")
OWN_WAY = ("VSR_GATE", "VSR_GATE_NAME", "VSR_GATE_PLACES", "VSR_GATE_LOG", "VSR_GATE_LIMIT")      # a caller with rules of his own works for himself
IDLE_S = 3 * 60


def mark():
    import zlib
    said = "|".join([UP.lower()] + [f"{os.stat(p).st_size}.{os.stat(p).st_mtime_ns}" for p in PARTS])
    return f"{zlib.crc32(said.encode()):08x}"


def where(m):
    try:
        with open(os.path.join(ROOT, m + ".json"), encoding="utf-8") as f:
            x = json.load(f)
        return x["port"], x["word"]
    except (OSError, ValueError, KeyError):
        return None


def knock(m):
    """a connection to the server of these scripts, or None"""
    w = where(m)
    if not w:
        return None
    try:
        s = socket.create_connection(("127.0.0.1", w[0]), 3)
        s.settimeout(None)
        return s, w[1]
    except OSError:
        return None


def start(m):
    """start the server; of several callers at once only one does"""
    import subprocess
    os.makedirs(ROOT, exist_ok=True)
    lock = os.path.join(ROOT, m + ".starting")
    try:
        if time.time() - os.stat(lock).st_mtime > 40:
            os.unlink(lock)
    except OSError:
        pass
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
    except OSError:
        return
    cmd, log = [sys.executable, os.path.join(HERE, "desk.py"), "serve", m], open(os.path.join(ROOT, "log.txt"), "a", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in OWN_WAY and k != "ALGROW_API_KEY"}
    for flags in ((0x08000000 | 0x200 | 0x01000000, 0x08000000 | 0x200) if os.name == "nt" else (0,)):      # no window, a group of its own; out of the caller's job where that is allowed
        try:
            subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=flags, close_fds=True, cwd=HERE, env=env, start_new_session=os.name != "nt")
            return
        except OSError:
            continue


def ask(kind, argv):
    """hand an order over and print what comes back: the exit code, or None when the caller has to do the work himself"""
    if os.environ.get("VSR_DESK", "").lower() in ("off", "0", "no") or any(k in os.environ for k in OWN_WAY) or any(a in ("-h", "--help") for a in argv):
        return None
    try:
        m = mark()
        said = sys.stdin.read() if "-" in argv and kind == "cut" else None
    except OSError:
        return None
    for _ in range(2):                                                # a second time when the server ended just now
        got, t0 = knock(m), time.time()
        if not got:
            start(m)
            while not got and time.time() - t0 < 25:
                time.sleep(.05)
                got = knock(m)
            if not got:
                if said is not None:
                    import io
                    sys.stdin = io.StringIO(said)
                return None
        s, word = got
        any_ = False
        try:
            s.sendall((json.dumps({"word": word, "kind": kind, "argv": argv, "cwd": os.getcwd(), "stdin": said}) + "\n").encode())
            with s, s.makefile("r", encoding="utf-8", newline="\n") as f:
                for line in f:
                    x = json.loads(line)
                    any_ = True
                    if "code" in x:
                        return x["code"]
                    out = sys.stderr if x.get("err") else sys.stdout
                    try:
                        out.write(x["say"])
                    except UnicodeEncodeError:
                        out.write(x["say"].encode("ascii", "replace").decode())
                    out.flush()
        except (OSError, ValueError):
            pass
        if any_:
            sys.stderr.write("desk: the server ended in the middle of this order; give it again\n")
            return 1
    return None


# ---------------------------------------------------------------------------------------------------- the server
class Line:
    """the places for clips and looks, for all orders together. map() is the map of a pool: it gives the results in the order of the items.
    THREE KINDS, each with places of its own, so that none holds up another: looks (strips; a second or two each), clips (a cut of some seconds), and slower takes (half a minute of
    processor time). Of the n places for looks and clips a third belongs to each and the rest to whoever needs it; the slower takes have theirs beside them, two at most. (In one queue
    of six places twelve writers waited 45 to 157 s a call: four long cuts and two slower takes held everything)"""
    LONG = 20                                                         # s: an order that takes longer says why

    def __init__(self, n, me=None, slow=None, log=None):
        import threading
        self.n, self.slow, self.cv, self.todo, self.me, self.log = max(1, n), slow or min(2, max(1, n // 3)), threading.Condition(), [], me or threading.local(), log
        self.own, self.now, self.long = self.n // 3, {"looks": 0, "clips": 0, "slow": 0}, 0
        for _ in range(self.n + self.slow):
            threading.Thread(target=self._place, daemon=True).start()

    def _may(self, j):
        """may this one start now?"""
        o, kind, w = j[0], j[4], self.now
        if kind == "slow":
            return w["slow"] < self.slow
        both, other = w["looks"] + w["clips"], w["clips" if kind == "looks" else "looks"]
        if both >= self.n or self.own and both + max(0, self.own - other) >= self.n:      # what is left belongs to the other kind
            return False
        if w[kind] >= max(1, self.own) and scarce():                  # little memory: only the places of its own
            return False
        return not o["long"] or self.long < max(1, (self.n - self.own) // 2)              # an order of many clips leaves half of the places to the short ones

    def _place(self):
        while True:
            with self.cv:
                while not (free := [j for j in self.todo if self._may(j)]):
                    self.cv.wait(5)
                t = time.time()
                job = min(free, key=lambda j: (j[0]["left"] * j[0]["cost"] - (t - j[0]["t0"]) / 4, j[0]["t0"], j[1]))      # the order with the fewest left; four seconds of waiting are worth a clip
                self.todo.remove(job)
                o, i, do, x, kind = job
                long_ = o["long"] and kind != "slow"
                self.now[kind] += 1
                self.long += long_
            self.me.say = o["say"]
            try:
                o["got"][i] = do(x)
            except BaseException as e:  # noqa: BLE001
                o["fault"] = o["fault"] or e
            self.me.say = None
            with self.cv:
                self.now[kind] -= 1
                self.long -= long_
                o["left"] -= 1
                self.cv.notify_all()
            if self.log:
                self.log(kind, len(o["got"]), t - o["t0"], time.time() - t)

    def map(self, do, items, what="clips", big=lambda x: False):
        """big(item): a slower take, half a minute of processor time"""
        items = list(items)
        o = dict(long=len(items) > 7 and what == "clips", cost=1 if what == "clips" else .4, left=len(items), t0=time.time(), got=[None] * len(items), fault=None, say=getattr(self.me, "say", None))
        with self.cv:
            self.todo += [(o, i, do, x, "slow" if big(x) else what) for i, x in enumerate(items)]
            self.cv.notify_all()
            told = self.LONG
            while o["left"]:
                self.cv.wait(max(.05, o["t0"] + told - time.time()))
                if o["left"] and time.time() - o["t0"] >= told:
                    told += 30
                    others, mine = sum(j[0] is not o for j in self.todo), {j[4] for j in self.todo if j[0] is o}
                    at = ", ".join(f"{n} {'slower takes' if k == 'slow' else k}" for k, n in self.now.items() if n) or "nothing"
                    line = (f"{time.time() - o['t0']:.0f} s: {len(items) - o['left']} of {len(items)} {what} ready{', a slower take waits for one of its ' + str(self.slow) + ' places' if 'slow' in mine else ''}. "
                            f"{others} of other orders wait too, {at} at work in {self.n} + {self.slow} places{busy()}. Nothing is lost, it goes on")
                    self.cv.release()                                 # not while others want to work: the caller may read slowly
                    try:
                        print(line, flush=True)
                        sys.__stderr__ and print(time.strftime("%H:%M:%S"), what, line, file=sys.__stderr__, flush=True)
                    finally:
                        self.cv.acquire()
        if o["fault"]:
            raise o["fault"]
        return o["got"]


def scarce():
    """less than the memory that has to stay free is free"""
    try:
        import priority
        return (priority.spare() or 0) < 0
    except Exception:  # noqa: BLE001
        return False


def places(threads):
    """(places for looks and clips, places for slower takes) on a computer with so many threads"""
    return max(3, threads // 2), 2 if threads >= 12 else 1


def busy():
    """what else holds the machine, in words: ", processor 97 %, the film camera uses up to 1 browser" """
    try:
        import priority
        import psutil
        return f", processor {psutil.cpu_percent(.2):.0f} %, {priority.memory()[1] or 0:.0f} GB of memory free, the film camera may use {priority.film_hands()} browser(s)"
    except Exception:  # noqa: BLE001
        return ""


def serve(m):
    import io
    import secrets
    import threading
    import zlib
    sys.path[:0] = [UP, HERE]
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
    os.environ["VSR_GATE_CLASS"] = "first"                            # somebody waits for everything that is done here
    me, word, here = threading.local(), secrets.token_hex(8), threading.Lock()
    state = {"last": time.time(), "now": 0, "done": 0, "where": None, "inside": 0}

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
    import priority
    priority.apply(priority.first())
    hub = socket.create_server(("127.0.0.1", 0))
    import host
    app = host.owner()
    note = os.path.join(ROOT, m + ".json")
    last = os.path.join(ROOT, f"last_{zlib.crc32(UP.lower().encode()):08x}")       # the newest server of these scripts: the others end when their work is done
    with open(last, "w", encoding="utf-8") as f:
        f.write(m)

    def newest():
        try:
            with open(last, encoding="utf-8") as f:
                return f.read() == m
        except OSError:
            return True
    with open(note + ".new", "w", encoding="utf-8") as f:
        json.dump({"port": hub.getsockname()[1], "word": word, "pid": os.getpid()}, f)
    os.replace(note + ".new", note)
    try:
        os.unlink(os.path.join(ROOT, m + ".starting"))
    except OSError:
        pass
    import clip_index
    import cut_orders
    import numpy  # noqa: F401
    from PIL import Image  # noqa: F401
    cut_orders.SERVED = True                                          # it remembers what is being cut at this moment
    n, slow = places(priority.threads())
    # its programs do not stand at the common gate behind those of others: the places above are their limit, and the gate only gives them their threads and ends what hangs
    os.environ.update(VSR_GATE_NAME="desk", VSR_GATE_PLACES=str(n + slow + 2))

    def item(kind, many, waited, took):
        f = os.path.join(ROOT, "items.csv")
        try:
            if os.path.exists(f) and os.path.getsize(f) > 2_000_000:
                os.replace(f, f + ".old")
            with open(f, "a", encoding="ascii") as o:
                o.write(f"{time.strftime('%m-%d %H:%M:%S')},{kind},{many},{waited:.1f},{took:.1f}\n")
        except OSError:
            pass
    cut_orders.LINE = Line(n, me, slow, item)
    people, pages = priority.People("clips"), threading.Semaphore(3)
    moved = threading.Condition()

    def crops(argv, cwd):
        """material.py works in the folder of the film: two films do not work at the same moment"""
        import material
        with moved:
            while state["inside"] and state["where"] != cwd:
                moved.wait()
            state["where"] = cwd
            state["inside"] += 1
            os.chdir(cwd)
        try:
            return material.main(["crops", *argv])
        finally:
            with moved:
                state["inside"] -= 1
                if not state["inside"]:
                    os.chdir(HERE)
                moved.notify_all()

    def work(q):
        kind, argv, cwd = q["kind"], q["argv"], q["cwd"]
        if kind == "status":
            print(json.dumps({"pid": os.getpid(), "working": state["now"] - 1, "done": state["done"], "mark": m}))
            return 0
        if kind not in ("cut", "look", "crops"):
            print(f"desk: unknown order {kind!r}")
            return 2
        with people:
            if kind == "cut":
                return cut_orders.main(argv, cwd, q.get("stdin"))
            if kind == "look":
                return clip_index.main(["look", *argv], cwd)
            with pages:
                return crops(argv, cwd)

    def one(s):
        lock, alive = threading.Lock(), [True]

        def send(x):
            with lock:
                if alive[0]:
                    try:
                        s.sendall((json.dumps(x, ensure_ascii=False) + "\n").encode("utf-8", "replace"))
                    except OSError:                                   # the caller was stopped: the order is finished all the same
                        alive[0] = False
        try:
            with s, s.makefile("r", encoding="utf-8", newline="\n") as f:
                q = json.loads(f.readline() or "{}")
                if q.get("word") != word:
                    return
                if q["kind"] == "stop":
                    send({"code": 0})
                    os._exit(0)
                with here:
                    state["now"] += 1
                me.say = lambda t, err: send({"say": t, "err": 1} if err else {"say": t})
                code = 1
                try:
                    code = work(q) or 0
                except SystemExit as e:
                    code = e.code if isinstance(e.code, int) else 0 if e.code is None else 1
                    if isinstance(e.code, str):
                        print(e.code, file=sys.stderr)
                except Exception as e:  # noqa: BLE001
                    import traceback
                    sys.stderr.base.write(traceback.format_exc())
                    print(f"{q['kind']}: {type(e).__name__}: {e}", file=sys.stderr)
                finally:
                    me.say = None
                    with here:
                        state["now"] -= 1
                        state["done"] += 1
                        state["last"] = time.time()
                send({"code": code})
        except (OSError, ValueError):
            pass

    def over():
        while True:
            time.sleep(20)
            if host.gone(app) and not state["now"]:               # what is in hand may be for another Algrow on this computer
                os._exit(0)
            if not state["now"] and (time.time() - state["last"] > IDLE_S or not os.path.exists(note) or not newest()):
                try:
                    os.unlink(note)
                except OSError:
                    pass
                os._exit(0)
    threading.Thread(target=over, daemon=True).start()
    while True:
        s, _ = hub.accept()
        threading.Thread(target=one, args=(s,), daemon=True).start()


def main(argv):
    if argv[:1] == ["serve"]:
        return serve(argv[1])
    if argv[:1] in (["status"], ["stop"]):
        got = knock(mark())
        if not got:
            print("desk: not running")
            return 0
        got[0].close()
        return ask(argv[0], []) or 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
