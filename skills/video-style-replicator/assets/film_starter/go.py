"""go.py - the loop of a scene writer in one call. Copied to shots/ beside film.py and drafts.py:

    python shots/film.py go w6 [d04 d05] [--ok d06 d07] [--hold d08]
        makes the scenes that changed, writes their records, puts their stills on look/w6.jpg and says what a viewer would notice.
        A scene you have changed counts as accepted: the camera films it. --ok ID: an untouched draft is good as it is. --hold ID: the camera leaves this scene alone until you say --ok ID
    python shots/film.py go w6 --cut "d05 clip_d05 = VIDEO 171-177 : what is seen" ...      cuts these clips first (the lines of source_queue.py cut; --again after them replaces a clip of another scene on purpose), then all of the above: one call
    python shots/film.py go w6 --fixed d05    the MUST lines of a reviewer on d05 are repaired (or you looked and it is no fault). They stay until you say so, however often the scene changes
    python shots/film.py go w6 --done         hands the scenes over: the camera takes them at once, and it waits a minute for the findings of the reviewers
    python shots/film.py stop                 ends the helper of this film (it ends by itself after 15 minutes without an order)

HOW IT WORKS. The call itself is small: it sends one line to the helper of the film and prints the answer. The helper (one process a film, started by the first call, no window) keeps film.py, the kit
and the lists of the material loaded and has up to 3 makers, processes that keep the kit loaded too: a scene costs 0.1 s there and not a new Python with everything it reads, of which a hundred stood
side by side in the last film. A scene whose text, words, files and kit are the same is not made again. The stills, late texts and events come from the skill's film_server.py.
A writer has ONE order: a newer one replaces the older. Nothing is left behind in a queue, there is nothing to wait for between two calls."""
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILM = next((p for p in HERE.parents if (p / "RUN.json").exists()), HERE.parent)
PORT = FILM / "build" / "tmp" / "go.json"
NOWIN = 0x08000000 if os.name == "nt" else 0
IDLE = float(os.environ.get("VSR_GO_IDLE") or 900)
LONGEST = 80                                         # s of one call: a shell ends it after 120 s and the answer is lost
STILLS = 45                                          # s it waits for the sheet: what is not there by then comes with the next call
MAKERS = 3
WATCHED = ("shots/film.py", "shots/drafts.py", "shots/go.py", "build/timeline.json", "build/words.json", "build/done_by.json")


def stamp():
    """another one = the plan, the words or the helpers have changed: everything is loaded again"""
    out = []
    for f in WATCHED:
        try:
            out.append(str((FILM / f).stat().st_mtime_ns))
        except OSError:
            out.append("-")
    return " ".join(out)


# ------------------------------------------------------------------------------------------------- the small side: who asks
def _send(msg, wait):
    j = json.loads(PORT.read_text(encoding="utf-8"))
    with socket.create_connection(("127.0.0.1", j["port"]), timeout=3) as s:
        s.settimeout(wait)
        s.sendall(json.dumps({**msg, "key": j["key"]}).encode() + b"\n")
        with s.makefile("rb") as f:
            line = f.readline()
    if not line:
        raise OSError("no answer")
    return json.loads(line)


def _start():
    """the helper of this film. Two calls at once: the first one to take the lock starts it"""
    PORT.parent.mkdir(parents=True, exist_ok=True)
    lock = PORT.with_suffix(".start")
    try:
        if time.time() - lock.stat().st_mtime > 60:
            lock.unlink()
    except OSError:
        pass
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
    except OSError:
        return
    PORT.unlink(missing_ok=True)
    log = open(PORT.with_suffix(".log"), "ab")
    subprocess.Popen([sys.executable, str(HERE / "film.py"), "serve"], cwd=FILM, stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=NOWIN | (0x00000200 if os.name == "nt" else 0),
                     **({} if os.name == "nt" else {"start_new_session": True}))


def ask(msg, longest=LONGEST):
    """the answer of the helper, which is started when it is not there, or None"""
    end, started = time.time() + longest, False
    while time.time() < end:
        try:
            r = _send({**msg, "left": max(5, end - time.time())}, max(5, end - time.time() + 8))
            if not r.get("again"):
                return r
            time.sleep(.3)
        except (OSError, ValueError, KeyError) as e:
            if not started and (not PORT.exists() or isinstance(e, ConnectionRefusedError)):
                _start()
                started = True
            time.sleep(.25)
    return None


def cut(orders, w, most=50):
    """the clips of a writer, before his scenes are made. What is not cut within `most` s goes on by itself and the next go has it. -> what to say at the end"""
    if not orders:
        return ""
    S = os.environ.get("S") or os.environ.get("PYTHONPATH", "").split(os.pathsep)[0]
    log = PORT.parent / f"cut_{w}_{os.getpid()}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "wb") as f:
        p = subprocess.Popen([sys.executable, str(Path(S) / "source_queue.py"), "cut", ".", *orders], cwd=FILM, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, creationflags=NOWIN)
    end = time.time() + most
    while p.poll() is None and time.time() < end:
        time.sleep(.1)
    print(log.read_text(encoding="utf-8", errors="replace").strip()[-3500:] + "\n")
    return f"\nSTILL BEING CUT: some of your {len(orders)} clips. Go on with others, the next go has them (its answer: {log.relative_to(FILM).as_posix()})" if p.poll() is None else ""


def client(a):
    """film.py go ... | film.py stop"""
    if a[:1] == ["stop"]:
        try:
            _send({"stop": True}, 5)
            print("the helper of this film has ended")
        except (OSError, ValueError, KeyError):
            print("no helper at work")
        return 0
    lists, now = {"ids": [], "ok": [], "hold": [], "fixed": [], "cut": []}, "ids"
    for x in a[1:]:
        if x in ("--ok", "--hold", "--fixed", "--cut"):
            now = x[2:]
        elif x == "--done":
            lists["done"] = True
        elif now == "cut" and (x == "--again" or not x.startswith("--")):
            lists["cut"].append(x)
        elif x.startswith("-"):
            raise SystemExit(__doc__)
        else:
            lists[now] += [q for q in re.split(r"[,\s]+", x) if q]
    t = time.time()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    late = cut(lists.pop("cut"), next((x for x in lists["ids"] if re.fullmatch(r"w\d+", x)), "w"))
    lists["at"] = time.time()
    r = ask(lists, min(LONGEST, 108 - (time.time() - t)))
    if r is None:
        print(f"no answer within {LONGEST} s: the machine is very busy. Go on with the next scene and call go again: nothing is lost, nothing waits in a queue")
        return 1
    print(r["text"] + late + f"\n({time.time() - t:.0f} s)")
    return r.get("code", 0)


# ------------------------------------------------------------------------------------------------- the makers: film.py maker
def whole(file):
    """the code of a writer's file; a scene that Python cannot read is left out and named, the others are made"""
    import drafts as dr
    src = Path(file).read_text(encoding="utf-8")
    for _ in range(12):
        try:
            return compile(src, file, "exec")
        except SyntaxError as e:
            at = sum(len(x) for x in src.splitlines(True)[:max(0, (e.lineno or 1) - 1)])
            hit = None
            for m in dr.BLOCK.finditer(src):             # the function only: imports and helpers behind it stay
                a = src.index("@scene", m.start())
                end = re.compile(r"\n(?=[^\s)\]}])").search(src, src.index("def ", a))
                b = end.start() if end else len(src)
                hit = (m[2], a, b) if a <= at < b else hit
            if not hit:
                raise
            print(f"FAILED {hit[0]}: line {e.lineno}: {e.msg}: {(e.text or '').strip()[:160]}")
            src = src[:hit[1]] + "\n" * src[hit[1]:hit[2]].count("\n") + src[hit[2]:]
    return compile(src, file, "exec")


def maker():
    """makes scenes for the helper: a line in = {"file", "ids"}, lines out = what the file prints, then {"end": true}. Every order starts as a fresh Python would"""
    into, out = os.fdopen(os.dup(0), "r", encoding="utf-8"), os.fdopen(os.dup(1), "w", encoding="utf-8")
    nul = os.open(os.devnull, os.O_RDWR)
    os.dup2(nul, 0), os.dup2(nul, 1)                 # a program that a device starts must not write into the answers

    class Say:
        encoding = "utf-8"

        def write(self, s):
            if s:
                out.write(json.dumps({"say": s}) + "\n")
                out.flush()
            return len(s)

        def flush(self):
            pass

        def isatty(self):
            return False
    sys.stdout = Say()
    import film
    sys.modules["__main__"].__dict__.pop("film", None)
    kit = str(film.STYLE)
    first, clean = set(sys.modules), {}

    def fresh():
        """what a writer's file changed in a module of the kit or keeps in a cache is forgotten; the files of the writers and small modules of the film are read again"""
        for n in [n for n in sys.modules if n not in first and str(getattr(sys.modules[n], "__file__", "") or "").startswith(str(HERE))]:
            del sys.modules[n]
        for n, m in list(sys.modules.items()):
            f = str(getattr(m, "__file__", "") or "")
            if not (f.startswith((kit, str(HERE))) or n in ("scenekit", "shotbook", "film_look", "scene_clock")):
                continue
            was = clean.setdefault(n, dict(vars(m)))
            for k, v in was.items():
                if vars(m).get(k) is not v:
                    setattr(m, k, v)
                if hasattr(v, "cache_clear"):
                    v.cache_clear()
    mine, old = stamp(), {}

    def kit_files():
        return {f: os.stat(f).st_mtime_ns for m in list(sys.modules.values()) if (f := str(getattr(m, "__file__", "") or "")).startswith(kit) and os.path.exists(f)}
    fresh()
    out.write('{"ready": true}\n')
    out.flush()
    for line in into:
        q = json.loads(line)
        now = kit_files()
        if stamp() != mine or any(old.get(f, t) != t for f, t in now.items()):
            out.write('{"again": true}\n')            # the helper starts another maker, with the new files
            out.flush()
            return
        try:
            fresh()
            film._want = set(q["ids"])
            sys.argv = [q["file"], *q["ids"]]
            exec(whole(q["file"]), {"__name__": "__main__", "__file__": q["file"], "__builtins__": __builtins__})
        except SystemExit as e:
            print(f"FAILED the file: {e}")
        except BaseException as e:                   # noqa: BLE001
            import traceback
            print(f"FAILED the file: {type(e).__name__}: {e}\n" + "".join(traceback.format_exc().splitlines(True)[-4:]))
        old = kit_files()
        out.write('{"end": true}\n')
        out.flush()


class Maker:
    def __init__(self):
        self.p = subprocess.Popen([sys.executable, str(HERE / "film.py"), "maker"], cwd=FILM, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", creationflags=NOWIN)
        self.busy, self.w = True, None

    def make(self, file, ids, say, limit=240):
        """-> True | "again" (its files are old) | text of the fault"""
        import threading
        late = threading.Timer(limit, self.p.kill)
        late.start()
        try:
            self.p.stdin.write(json.dumps({"file": str(file), "ids": list(ids)}) + "\n")
            self.p.stdin.flush()
            for line in self.p.stdout:
                r = json.loads(line)
                if "say" in r:
                    say(r["say"])
                elif r.get("end"):
                    return True
                elif r.get("again"):
                    return "again"
        except (OSError, ValueError):
            pass
        finally:
            late.cancel()
        self.p.kill()
        return f"a scene took longer than {limit / 60:.0f} minutes, or the maker broke"


# ------------------------------------------------------------------------------------------------- the helper: film.py serve
class Helper:
    def __init__(self, film, dr):
        import threading
        self.film, self.dr, self.stamp, self.last, self.at_work = film, dr, stamp(), time.time(), 0
        self.lock, self.free, self.makers = threading.Lock(), threading.Condition(), []
        self.newest, self.turn, self.made, self.told, self.said, self.stuff = {}, {}, {}, {}, {}, (None, None)
        self.owed = {}

    # --- the makers
    def maker(self, w, until):
        """one that is free, the one this writer had before if possible"""
        with self.free:
            while True:
                self.makers = [m for m in self.makers if m.p.poll() is None or m.busy]
                idle = sorted((m for m in self.makers if not m.busy), key=lambda m: m.w != w)
                if idle:
                    idle[0].busy, idle[0].w = True, w
                    return idle[0]
                if len(self.makers) < MAKERS:
                    m = Maker()
                    m.w = w
                    self.makers.append(m)
                    return m
                if not self.free.wait(max(.1, until - time.time())) and time.time() > until:
                    return None

    def give(self, m):
        with self.free:
            m.busy = False
            self.free.notify()

    def key(self, w, i, head, body):
        """another key = the scene has to be made again: its text, what stands around the scenes of the file, the files it shows, the kit"""
        import hashlib
        A, page = self.film.ASSETS, self.film.ASSETS.parent / "compositions" / f"{i}.html"
        if not page.exists():
            return None
        h = page.read_text(encoding="utf-8", errors="replace")
        names = sorted(set(re.findall(r"assets/([\w.\- ]+\.\w+)", h)) | {f"{n}{e}" for n in re.findall(r'"([\w-]+)"', body) for e in (".mp4", ".png", ".json")} | set(re.findall(r'"([\w-]+\.\w{3,4})"', body)))
        state = []
        for n in names:
            try:
                st = (A / n).stat()
                state.append(f"{n} {st.st_size} {st.st_mtime_ns}")
            except OSError:
                pass
        kit = max((f.stat().st_mtime_ns for f in (self.film.STYLE / "pack" / "devices").glob("*.py")), default=0)
        return hashlib.sha1("\n".join([head, body, *state, str(kit), str(page.stat().st_mtime_ns)]).encode()).hexdigest()

    # --- one order
    def order(self, q):
        """what go prints. Runs in the thread of the caller"""
        t0, dr, film = time.time(), self.dr, self.film
        left = min(LONGEST, float(q.get("left", LONGEST)))
        every, said, ids, ok, hold, fixed = dr.groups_of(film), [], list(q["ids"]), list(q["ok"]), list(q["hold"]), list(q.get("fixed") or [])
        w = next((x for x in ids if x in every), None)
        pick = lambda L: [i for i in film.T if any(i == x or i.startswith(x) and len(x) < len(i) for x in L if x != w)]
        named = [*ids, *ok, *hold, *fixed]
        ids, ok, hold, fixed = pick(ids), pick(ok), pick(hold), pick(fixed)
        w = w or next((k for k, v in every.items() if set(v) & {*ids, *ok, *hold, *fixed}), None)
        if not w or not (film.FILM / "shots" / f"{w}.py").exists():
            return "which writer? " + (" ".join(every) or "no tables yet: film.py tables N") + (f" (you wrote: {' '.join(named)})" if named else ""), 1
        said = dr.close(film, fixed) if fixed else ""        # at once: a newer go must not lose it
        with self.lock:
            n = float(q.get("at") or time.time())            # when it was called: while the helper starts, two calls may arrive the wrong way round
            self.newest[w] = max(n, self.newest.get(w, 0))
            import threading
            turn = self.turn.setdefault(w, threading.Lock())
        older = lambda: self.newest[w] != n
        while not turn.acquire(timeout=.2):
            if older():
                with self.lock:                              # what it accepted or held stays said
                    self.owed.setdefault(w, []).append((ok, hold))
                return f"a newer go of {w} has replaced this one", 0
            if time.time() - t0 > left - 5:
                return f"{w}: the scenes of your last call are still being made. Go on, call go again in a minute", 1
        try:
            with self.lock:
                for o, h in self.owed.pop(w, []):
                    ok, hold = [*ok, *(i for i in o if i not in hold)], [*hold, *(i for i in h if i not in ok)]
            text, code = self.steps(w, every, ids, ok, hold, t0, left, older, bool(q.get("done")))
            return (said + "\n" if said else "") + text, code
        finally:
            turn.release()

    def steps(self, w, every, ids, ok, hold, t0, left, older, hand=False):
        dr, film = self.dr, self.film
        out, f = [], film.FILM / "shots" / f"{w}.py"
        import new_cuts
        out += [x for x in [new_cuts.told(new_cuts.bring(film.FILM, film.ASSETS.parent))] if x]
        text = dr.accept(f, ok, hold)
        (film.FILM / "build" / "handed" / w).unlink(missing_ok=True) if not hand else None
        src = dr.blocks(text)
        known = [i for i in every.get(w, []) if i in src] + [i for i in src if i not in every.get(w, [])]
        ids = [i for i in (dict.fromkeys([*ids, *ok, *hold]) if ids or ok or hold else known) if i in src]
        head = dr.around(text)
        # 1. made, only what has changed
        todo = [i for i in ids if self.made.get(i) != self.key(w, i, head, src[i][1]) or i not in self.made]
        lines, state = [], dict.fromkeys(todo, "open")
        if todo:
            m = self.maker(w, t0 + left - 25)
            done = "open"
            if m:
                import threading

                def work(m):
                    nonlocal done
                    done = m.make(f, todo, lines.append)
                    if done == "again":
                        self.give(m)
                        with self.free:
                            self.makers = [x for x in self.makers if x is not m]
                        m = self.maker(w, time.time() + 60)
                        done = m.make(f, todo, lines.append) if m else "no maker is free"
                    if m:
                        self.give(m)
                    ready = re.findall(r"^made (\w+)$", "".join(lines), re.M)
                    for i in ready:
                        self.made[i] = self.key(w, i, head, src[i][1]) if i in src else None
                    dr.made(film, w, {i: dr.sha(src[i][1]) for i in ready if i in src})
                th = threading.Thread(target=work, args=(m,), daemon=True)
                th.start()
                while th.is_alive() and time.time() - t0 < left - 25:
                    th.join(.2)
            said = "".join(lines)
            for x in re.finditer(r"^(made|WAITS|FAILED) (\w+)", said, re.M):
                state[x[2]] = x[1]
            rest = "\n".join(x for x in said.splitlines() if x.strip() and not re.match(r"made \w+$", x) and "Warning" not in x)
            if rest:
                out.append(rest[:2600])
            late = [i for i in todo if state[i] == "open"]
            if late and not said.count("FAILED the file"):
                out.append(f"STILL BEING MADE: {' '.join(late)} ({done if done not in ('open', True) else 'a device of the kit is reading a clip'}). Go on with others: the next go has them")
        bad = {i for i in todo if state[i] in ("WAITS", "FAILED", "open")}
        P = film.FILM / film._paths["project"]
        there = [i for i in ids if i not in bad and (P / "compositions" / f"{i}.html").exists()]
        t1 = time.time()
        # 2. records: at once, whatever the stills do. A scene that was changed or accepted is filmed as soon as it has one
        stuff, src = self.material(), dr.blocks(f.read_text(encoding="utf-8"))
        accepted = {i for i, v in dr.marks(f).items() if v == "ok"}
        new, unknown = dr.records(film, w, [i for i in known if i in accepted and i not in bad], stuff)
        # 3. stills, late texts, events
        t2 = time.time()
        r = self.look(P, w, there, min(STILLS, max(8, left - (time.time() - t0) - 4))) if there and not older() else None
        if older():
            return f"a newer go of {w} has replaced this one", 0
        t3, events = time.time(), dict((r or {}).get("events") or {})
        if r:
            sheet = f"look/{w}.jpg"
            if r["changed"]:
                out.append(f"STILLS: {sheet} ({' '.join(r['changed'])})")
            elif r.get("ready"):
                out.append(f"STILLS: nothing looks different, {sheet} is as before")
            if not r.get("ready"):
                out.append(f"NOT YET ON THE SHEET: {' '.join(r.get('waiting') or there)}: they come by themselves. Go on, the next go of {w} has them")
            out += [f"CANNOT BE SHOWN {i}: {e}" for i, e in (r.get("errors") or {}).items()]
            if r.get("late"):
                out.append("GONE TOO SOON (write the seconds as given)\n" + "\n".join(f"  {x.strip()}" for x in r["late"][:12]))
        cells = dr.look_at(film, w) if r and r["changed"] else []
        # 4. what a program sees. A line is told once in full
        mine = set(known)
        seen = [*dr.once(dr.twice(film, mine, stuff), dr.faults(film, [i for i in known if (P / "compositions" / f"{i}.html").exists()], cells, events, stuff)), *dr.cue_faults(film, w, events)]
        now, old = [x for x in seen if x not in self.told.setdefault(w, set())], [x for x in seen if x in self.told[w]]
        self.told[w] = set(seen) if len(there) >= len(known) or not cells else self.told[w] | set(seen)
        if now:
            out.append("LOOK AT THESE\n  " + "\n  ".join(now[:14]))
        if old:
            out.append(f"told before, still there: {', '.join(dict.fromkeys(re.sub(r'^(SAME PICTURE )?(same source )?', '', x).split(':')[0].split(' ')[0] for x in old))}")
        shows = [x for x in dr.shows(film, there, stuff) if self.said.get(x.split(":")[0]) != x]
        self.said.update({x.split(":")[0]: x for x in shows})
        if shows:
            out.append("DOES THE PICTURE SHOW THE LINE?\n  " + "\n  ".join(shows[:14]))
        names = dr.event_names(events, self.told.setdefault(w + " events", set()))
        if names:
            out.append("EVENTS, their names for your sounds\n  " + "\n  ".join(names[:14]))
        if unknown:
            out.append(f"ADDRESS NOT IN THE LISTS (filmed all the same; one row each in mat/{w}.md, the file's NAME and its address, else run.py release stops): {', '.join(unknown[:12])}")
        out.append(self.status(w, known, accepted, bad, P))
        if hand:
            out.append(self.hand_over(w, known, accepted, bad, P, t0 + left - 15, older))
        said = [f"  {i} | {x}" for i, x in dr.findings(film, w)]
        if said:
            out.insert(0, f"FROM A REVIEWER, repair these first (scene | film second | MUST or small | what a viewer sees | what to do). A MUST line stays until you close it: go {w} --fixed ID\n" + "\n".join(said[:16]))
        print(f"{time.strftime('%H:%M:%S')} {w} {len(ids)} scenes, made {len(todo) - len(bad)} of {len(todo)} in {t1 - t0:.1f} s, stills {t3 - t2:.1f} s ({'all' if (r or {}).get('ready') else 'not all'}), the rest {t2 - t1 + time.time() - t3:.1f} s", flush=True)
        return "\n".join(out), 0 if there or not ids else 1

    def hand_over(self, w, known, accepted, bad, P, until, older):
        """go wN --done: the camera takes his scenes at once; then it waits a little for the reviewers who have some of them"""
        film, dr = self.film, self.dr
        left = [i for i in known if i not in accepted or i in bad or not (P / "compositions" / f"{i}.html").exists()]
        if left:
            return f"NOT HANDED OVER: {' '.join(left)} are not accepted yet"
        f = film.FILM / "build" / "handed" / w
        f.parent.mkdir(exist_ok=True)
        f.write_text(" ".join(known), encoding="utf-8")
        while True:
            now, open_, back = dr.open_reviews(film, w)
            if not now and not open_:
                return f"HANDED OVER. All {len(back)} blocks of {w} are reviewed: " + ("repair what stands above, then go again with --done" if dr.findings(film, w) else "you are done, hand back")
            if dr.findings(film, w) or time.time() > until or older():
                return "HANDED OVER. " + "".join(f"{x} {k}. " for k, L in (("is with a reviewer", now), ("waits for a reviewer", open_)) for x in L) + f"Call `go {w} --done` again (4 times at most), then hand back"
            time.sleep(1)

    def material(self):
        """the lists of the material, read again only when one has changed"""
        d = self.film.FILM / "mat"
        now = tuple(sorted((f.name, f.stat().st_mtime_ns) for f in [*d.glob("*.md"), *d.glob("*.json")])) + (self.film.ASSETS.stat().st_mtime_ns,)
        if self.stuff[0] != now:
            self.stuff = now, self.dr.material(self.film.FILM, self.film.ASSETS)
        return self.stuff[1]

    def look(self, P, w, ids, wait):
        sheet = self.film.FILM / "look" / f"{w}.jpg"
        sheet.parent.mkdir(exist_ok=True)
        try:
            if os.environ.get("VSR_GO_LIB") and os.environ["VSR_GO_LIB"] not in sys.path:       # another film_server.py (tests)
                sys.path.insert(0, os.environ["VSR_GO_LIB"])
            import film_server
            got = {}
            t = threading.Thread(target=lambda: got.update(r=film_server.look(str(P), ids, who=w, sheet=str(sheet), wait=wait)), daemon=True)
            t.start()
            t.join(wait + 6)                         # a stills server that does not come up may cost the pictures of one go, not the whole answer
            r = got.get("r") if not t.is_alive() else dict(ready=False, waiting=list(ids), stills=[], late=[], sheets=[], changed=[], errors={}, seconds=wait, events={})
        except Exception as e:                       # noqa: BLE001
            print(f"film_server: {type(e).__name__}: {e}", flush=True)
            r = None
        return r if r is not None else self.dr.look_alone(P, w, ids, sheet, wait)

    def status(self, w, known, accepted, bad, P):
        """plain words: what of this writer the camera has, and what the rest waits for"""
        film, dr = self.film, self.dr
        cam = {}
        for c in (P / "renders", film.FILM / "out"):
            try:
                cam = json.loads((c / "pieces" / "state.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
        wait, src = {}, dr.blocks((film.FILM / "shots" / f"{w}.py").read_text(encoding="utf-8"))
        for i in known:
            files = dr.missing(film, i, src[i][1] if i in src else "")
            if files:
                wait[i] = "waits for " + ", ".join(files[:3])
            elif i in bad or not (P / "compositions" / f"{i}.html").exists():
                wait[i] = "is not made yet"
        mark = dr.marks(film.FILM / "shots" / f"{w}.py")
        held, drafts = [i for i in known if mark.get(i) == "held"], [i for i in known if mark.get(i) == "draft"]
        filmed = [i for i in known if i in set(cam.get("filmed") or [])]
        good = [i for i in known if i in accepted and i not in wait]
        out = [f"{w}: {len(known)} scenes. {len(good)} accepted" + (f", {len([i for i in good if i in filmed])} of them filmed" if cam else "") + "."]
        out += [f"  {len(wait)} cannot be filmed: " + "; ".join(f"{i} {v}" for i, v in wait.items())] if wait else []
        d = [i for i in drafts if i not in wait]
        out += [f"  {len(d)} drafts nobody has changed or accepted, the camera leaves them alone: {' '.join(d)}. Good as they are: go {w} --ok {' '.join(d[:4])}"] if d else []
        out += [f"  {len(held)} held by you: {' '.join(held)} (go {w} --ok ID lets the camera have it)"] if held else []
        odd = {i: v for i, v in (cam.get("waits") or {}).items() if i in good and i not in filmed and not re.search(r"changed just now|being written|untouched draft", str(v))}
        out += ["  the camera does not take: " + "; ".join(f"{i} {v}" for i, v in odd.items())] if odd else []
        i = next((i for i in known if i not in good), None)
        out += [f"  next: {i}, in the order of the film, so that its stretch can be reviewed"] if i and good else [f"  all your scenes are there. Sounds: audio/cues_{w}.json" + ("" if (film.FILM / "audio" / f"cues_{w}.json").exists() else " IS MISSING")] if not i else []
        return "\n".join(out)


def serve(film, dr):
    """the helper: one line in, one line out"""
    import socketserver
    import threading
    H, key = Helper(film, dr), secrets.token_hex(12)

    class Hand(socketserver.StreamRequestHandler):
        def handle(self):
            try:
                q = json.loads(self.rfile.readline())
                if q.get("key") != key:
                    return
                H.last = time.time()
                if q.get("stop"):
                    r = {"text": "ended"}
                    threading.Thread(target=S.shutdown, daemon=True).start()
                elif stamp() != H.stamp:             # the plan has changed: this helper ends, the caller starts the next one
                    r = {"again": True}
                    if PORT.exists():
                        PORT.unlink(missing_ok=True)
                    threading.Thread(target=S.shutdown, daemon=True).start()
                else:
                    H.at_work += 1
                    try:
                        text, code = H.order(q)
                    except Exception:                # noqa: BLE001
                        import traceback
                        text, code = "go itself has a fault, tell the lead:\n" + traceback.format_exc()[-900:], 1
                    finally:
                        H.at_work -= 1
                        H.last = time.time()
                    r = {"text": text, "code": code}
                self.wfile.write(json.dumps(r).encode() + b"\n")
            except (OSError, ValueError):
                pass

    class Server(socketserver.ThreadingTCPServer):
        daemon_threads, allow_reuse_address, request_queue_size = True, False, 64
    S = Server(("127.0.0.1", 0), Hand)
    PORT.parent.mkdir(parents=True, exist_ok=True)
    tmp = PORT.with_suffix(".new")
    tmp.write_text(json.dumps({"port": S.server_address[1], "key": key, "pid": os.getpid()}), encoding="utf-8")
    os.replace(tmp, PORT)
    PORT.with_suffix(".start").unlink(missing_ok=True)

    import host
    app = host.owner()

    def rest():
        while H.at_work or time.time() - H.last < IDLE:
            time.sleep(3)
            if host.gone(app) or not (FILM / "RUN.json").exists():
                break
        S.shutdown()
    threading.Thread(target=rest, daemon=True).start()
    try:
        S.serve_forever(poll_interval=.2)
    finally:
        try:
            if json.loads(PORT.read_text(encoding="utf-8"))["key"] == key:
                PORT.unlink(missing_ok=True)
        except (OSError, ValueError, KeyError):
            pass
        t = time.time()
        while H.at_work and time.time() - t < 60:
            time.sleep(.2)
        for m in H.makers:
            m.p.kill()
