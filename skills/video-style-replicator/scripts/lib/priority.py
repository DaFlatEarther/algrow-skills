"""
priority.py - the ONE CPU-priority setting of every heavy step (shared helper, cross-platform).

Heavy local work (decodes, scans, encodes, indexing) runs below normal so the computer stays usable, but it must still
progress. On Windows 11, an idle or below-normal process is also put in "efficiency mode" (EcoQoS): on a busy hybrid
CPU it lands on the slow cores at a low clock, and a 0.1 s frame grab took 11-30 s, a numpy import minutes. So:

  below  (default)  BELOW_NORMAL class (Windows) / nice 10 (Linux, macOS), efficiency-mode throttling switched OFF
                    for this process and for every child it starts (ffmpeg, ffprobe, node, Python helpers)
  idle              IDLE class / nice 19, throttling off as well (only on a machine nobody is using)
  normal            normal class, throttling off

The level comes from --priority where a script has it, else $VSR_PRIORITY (QA_PRIORITY is read as an alias), else
"below". Unsupported platforms and failures are silent no-ops: the job runs, just at the inherited priority.

    from priority import apply, run
    apply()                          # once, at the start of main(): this process + every child it starts
    r = run(["ffmpeg", ...])         # subprocess.run with output captured and stdin closed (optional helper)

ONE SWITCH for how much of the computer a job takes. Every script reads it when it starts, and `watch` moves the programs
that are already running within a second:

    python lib/priority.py power light|normal|full     # for 12 hours, whichever shell or agent starts the scripts; `power` alone shows it.
                                                       # Before and after that: what the user chose at the first use (onboard.py save --power usable|full)
  light   the owner works on it: idle class, half of the CPU threads, one browser (and one tab for stills), 2 decoders
  normal  (default) below normal, all threads, 4 browsers (3 under 24 GB of memory, 2 under 12)
  full    nobody is there: below normal too, so that the small commands of the agents answer at once beside the heavy work; all threads,
          all decoders, 6 browsers while the memory allows it (24 GB in all, 6 GB free), else 4
$VSR_POWER=light|normal|full does the same for one shell. VSR_PRIORITY and VSR_JOBS, when set, win over normal and full, never over light: when the owner
says "slow down", `power light` moves every program of the job at once, whatever level their shells were given. VSR_RENDERS or VSR_BROWSERS only
make the number of browsers smaller.

ONE BUDGET OF BROWSERS (browsers()): films, clips and stills share that number, two tabs for stills count as one browser. look.py deals it out:
a film that is being made keeps its own number (cameras(), at least half), stills take the rest, and what one side leaves the other one uses. 5 GB of memory stay free
(a sixth of a smaller computer's): under that there are fewer browsers, from one piece of the film to the next.
THE CAMERA (camera(), cameras()): when all scenes are written the film is what everybody waits for, so fast_render.py and its browsers run one step above the other jobs of the
skill (normal with the full switch; never above "below" while the owner works), what writers wait for (first(): desk.py, film_server.py) on the same step, and it keeps its own number of browsers:
4 with the full switch, 2 with the normal one. PEOPLE COME BEFORE IT only above the first two (film_hands()): while orders of writers wait for clips or stills, a film that is made ahead keeps two
browsers, one when the memory is short, however many orders stand in line.
heavy() says how many other big jobs (a picture model, a mix) may run at once beside them, on the whole machine; ffmpeg has its own gate (scripts/bin).

ONCE PER JOB, on Windows: efficiency mode also catches the programs these scripts do not start (your own small scripts, a
wrapper, ffmpeg from a shell, browsers), and they then sit on the slow cores while the fast ones are idle. `run.py start`
starts a watch with the process that keeps the computer awake; it lifts that mode for every program of the job, and for
nothing else. For a folder without a RUN.json (or after --no-awake), start it yourself, in the background:

    python lib/priority.py watch --dir JOB [--dir JOB2] [--level below|normal|idle] [--cores all|N] [--hours 12]

A program belongs to the job when its command line names the job folder or when it works inside it (Python, ffmpeg, node,
browsers), and everything it starts belongs too; never the shell or the agent that started the watch. It ends by itself when
the folder is gone, when `run.py finish` has closed the job, when JOB/watch.stop exists, or after --hours. macOS and Linux
have no such mode: it says so and ends.
"""
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

# OpenCV asks for OpenCL at its first bigger step, and a graphics driver that is busy with a render can then keep the program
# waiting for ever, with no load at all. Nothing here uses it. Children inherit it
os.environ.setdefault("OPENCV_OPENCL_RUNTIME", "disabled")
# numpy asks for a buffer for every CPU thread: a small script then holds 500 to 1000 MB of promised memory instead of about 100
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
# every ffmpeg of these scripts passes the common gate (scripts/bin/ffgate.rs: so many big jobs at once on the whole machine)
_GATE = Path(__file__).resolve().parents[1] / "bin"
if os.name == "nt" and (_GATE / "ffmpeg.exe").exists() and str(_GATE).lower() not in os.environ.get("PATH", "").lower().split(os.pathsep):
    os.environ["PATH"] = str(_GATE) + os.pathsep + os.environ.get("PATH", "")

if os.environ.get("VSR_CORES", "").isdigit():
    os.cpu_count = lambda: int(os.environ["VSR_CORES"])

LEVELS = {"idle": (0x00000040, 19), "below": (0x00004000, 10), "normal": (0x00000020, 0)}
_CLASS_MASK = 0x00000040 | 0x00004000 | 0x00000020 | 0x00008000 | 0x00000080 | 0x00000100
_state = {"applied": None, "name": None}
POWERS = {"light": "idle", "normal": "below", "full": "below"}
CAMERA = {"light": "idle", "normal": "below", "full": "normal"}
# what writers wait for runs like the camera: never above the normal level of Windows, also with the full switch. The computer belongs to its owner
FIRST = dict(CAMERA)
POWER_FILE = Path(os.environ.get("BROLL_STATE_DIR") or Path.home() / ".cache" / "video-style-replicator") / "power.json"
POWER_S = 12 * 3600                                     # a switch left on "full" does not outlive the job by days


def power():
    """light / normal / full: $VSR_POWER, else what `priority.py power` saved less than 12 h ago, else what the user chose at the first use (onboard.py), else normal"""
    p = os.environ.get("VSR_POWER", "").strip().lower()
    if p in POWERS:
        return p
    try:
        d = json.loads(POWER_FILE.read_text(encoding="utf-8"))
        if d["power"] in POWERS and time.time() - d["t"] < POWER_S:
            return d["power"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        import profile_file
        return profile_file.power()
    except Exception:  # noqa: BLE001 - this file also runs alone, on a rented machine
        return "normal"


def level(name=None):
    """the level name to use: an explicit one, else $VSR_PRIORITY / $QA_PRIORITY, else the power switch's (below)"""
    if power() == "light":                              # somebody works on this computer now: no level named in a brief, a shell or a script wins over that
        return POWERS["light"]
    name = (name or os.environ.get("VSR_PRIORITY") or os.environ.get("QA_PRIORITY") or POWERS[power()]).strip().lower()
    return name if name in LEVELS else "below"


def camera():
    """the level of the programs that film: an explicit $VSR_PRIORITY, else one step above the others when nobody is at the computer"""
    env = (os.environ.get("VSR_PRIORITY") or os.environ.get("QA_PRIORITY") or "").strip().lower()
    return env if env in LEVELS and power() != "light" else CAMERA[power()]


def first():
    """the level of what people wait for at this moment: clips and looks (desk.py), stills (film_server.py)"""
    env = (os.environ.get("VSR_PRIORITY") or os.environ.get("QA_PRIORITY") or "").strip().lower()
    return env if env in LEVELS and power() != "light" else FIRST[power()]


def of_now(table):
    """the level a table (POWERS, CAMERA, FIRST) gives at this moment, for a program that lives longer than the setting of the switch; what a person has said wins,
    except over the light switch"""
    said = os.environ.get("VSR_PRIORITY_SAID", os.environ.get("VSR_PRIORITY") or os.environ.get("QA_PRIORITY") or "").strip().lower()
    return said if said in LEVELS and power() != "light" else table[power()]


def threads():
    """the CPU threads a job may use here: all, or half with the light switch"""
    n = os.cpu_count() or 4
    return max(2, n // 2) if power() == "light" else n


def jobs(most=12):
    """how many decoders or cuts side by side: $VSR_JOBS when set, 2 with the light switch, else 3/4 of the threads (all with full)"""
    env, p = os.environ.get("VSR_JOBS", "").strip(), power()
    if env.isdigit() and int(env) > 0:
        return int(env)
    return 2 if p == "light" else max(2, min(most, threads() if p == "full" else threads() * 3 // 4))


def flags(name=None):
    """creationflags for a child at this level (0 off Windows)"""
    return LEVELS[level(name or _state["name"])][0] if os.name == "nt" else 0


def _mask(n):
    """the last n CPU threads: the first ones, the fast ones of a hybrid chip, stay free for the owner"""
    total = os.cpu_count() or n
    return ((1 << n) - 1) << max(0, total - n)


def unthrottle(handle):
    """switch EcoQoS execution-speed throttling off for one process handle (Windows 10 1709+ / 11; no-op elsewhere)"""
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import wintypes

        class State(ctypes.Structure):
            _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]

        s = State(1, 1, 0)        # version 1; control EXECUTION_SPEED; state 0 = never throttled
        ctypes.windll.kernel32.SetProcessInformation(wintypes.HANDLE(handle), 4, ctypes.byref(s), ctypes.sizeof(s))
    except Exception:  # noqa: BLE001
        pass


def _no_console():
    """this process has no console at all, not even a hidden one (Windows)"""
    try:
        import ctypes
        return ctypes.windll.kernel32.GetConsoleCP() == 0
    except Exception:  # noqa: BLE001
        return False


class _Popen(subprocess.Popen):
    """every child: the chosen class (unless the caller set one) and no efficiency-mode throttling"""

    def __init__(self, *a, **kw):
        if os.name == "nt" and _state["applied"]:
            cf = kw.get("creationflags", 0) or 0
            if not cf & _CLASS_MASK:
                cf |= flags()
            if _no_console() and not cf & 0x18:          # 0x10 new console, 0x8 detached: the caller's own choice
                cf |= 0x08000000                         # a parent without a console: every child would open a black window on the screen
            kw["creationflags"] = cf
        cmd = a[0] if a else kw.get("args")
        exe = cmd[0] if isinstance(cmd, (list, tuple)) and cmd else ""
        if len(a) < 4 and kw.get("stdin") is None and Path(str(exe)).stem.lower() in ("ffmpeg", "ffprobe"):
            kw["stdin"] = subprocess.DEVNULL            # ffmpeg reads the open stdin of an agent's shell and stands still for minutes
        super().__init__(*a, **kw)
        if os.name == "nt":
            try:
                unthrottle(int(self._handle))
            except Exception:  # noqa: BLE001
                pass


def apply(name=None):
    """set this process to the level and make every later child follow it; returns the level name"""
    lv = level(name)
    if name:
        os.environ.setdefault("VSR_PRIORITY_SAID", os.environ.get("VSR_PRIORITY") or os.environ.get("QA_PRIORITY") or "")       # what a person said, apart from what one program tells the next
        os.environ["VSR_PRIORITY"] = lv                 # Python children read the same level; without a name they read the switch
    if power() == "light" and "VSR_JOBS" not in os.environ:      # for the children that read it themselves
        os.environ["VSR_JOBS"], _state["jobs_by_light"] = "2", True
    cls, nice = LEVELS[lv]
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = wintypes.HANDLE
            k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            k.SetPriorityClass.restype = wintypes.BOOL
            h = k.GetCurrentProcess()
            k.SetPriorityClass(h, cls)
            unthrottle(h)
            if threads() < (os.cpu_count() or 1) <= 64:
                k.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
                k.SetProcessAffinityMask(h, _mask(threads()))
        elif hasattr(os, "setpriority"):
            cur = os.getpriority(os.PRIO_PROCESS, 0)
            if nice > cur:                              # never raise priority (needs root), never stack nice
                os.setpriority(os.PRIO_PROCESS, 0, nice)
            if threads() < (os.cpu_count() or 1) and hasattr(os, "sched_setaffinity"):       # Linux; macOS has no such call
                os.sched_setaffinity(0, set(sorted(os.sched_getaffinity(0))[-threads():]))
    except Exception:  # noqa: BLE001
        pass
    _state.update(applied=lv, name=name and lv)
    subprocess.Popen = _Popen
    try:
        import clock                                    # which kind of work the minutes of the job went to (CLOCK.jsonl)
        clock.auto()
    except Exception:  # noqa: BLE001
        pass
    return lv


def snapshot():
    """{pid: (parent pid, program name)} of everything that runs (Windows), in one quick call"""
    import ctypes
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t),
                    ("module", wintypes.DWORD), ("threads", wintypes.DWORD), ("parent", wintypes.DWORD), ("base", ctypes.c_long),
                    ("flags", wintypes.DWORD), ("exe", ctypes.c_char * 260)]
    k = ctypes.WinDLL("kernel32")
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k.Process32First.argtypes = k.Process32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    h, e, out = k.CreateToolhelp32Snapshot(2, 0), Entry(), {}
    e.dwSize = ctypes.sizeof(Entry)
    ok = k.Process32First(h, ctypes.byref(e))
    while ok:
        out[e.pid] = (e.parent, e.exe.decode("mbcs", "replace").lower())
        ok = k.Process32Next(h, ctypes.byref(e))
    k.CloseHandle(h)
    return out


def descendants(pid):
    """the pids below a process (Windows)"""
    kids = {}
    for c, (parent, _) in snapshot().items():
        kids.setdefault(parent, []).append(c)
    out, todo = [], [pid]
    while todo:
        for c in kids.get(todo.pop(), []):
            if c not in out and c != pid:
                out.append(c)
                todo.append(c)
    return out


def end_with_me(proc):
    """Windows: `proc` (a Popen) and all it starts from now on end when this process ends, however it ends. A browser whose keeper was stopped
    from outside otherwise stays open for days, with half a gigabyte each. Elsewhere, or when Windows says no: nothing happens"""
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        class Basic(ctypes.Structure):
            _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", wintypes.DWORD), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t),
                        ("e", wintypes.DWORD), ("f", ctypes.c_size_t), ("g", wintypes.DWORD), ("h", wintypes.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [("Basic", Basic), ("io", ctypes.c_uint64 * 6), ("m", ctypes.c_size_t * 4)]
        k = ctypes.WinDLL("kernel32")
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        job, info = k.CreateJobObjectW(None, None), Extended()
        info.Basic.LimitFlags = 0x2000                  # KILL_ON_JOB_CLOSE: Windows closes our handle when this process is gone
        ok = job and k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)) and k.AssignProcessToJobObject(job, int(proc._handle))
        _state.setdefault("jobs", []).append(job)       # open for as long as this process lives
        return bool(ok)
    except Exception:  # noqa: BLE001
        return False


def guard_tree(proc, every=.5, want=None):
    """a browser starts its own children, and Windows puts each of them in efficiency mode when its class is below normal (a
    page then takes a minute instead of a second). While `proc` (a Popen) runs, a thread keeps every process below it at the
    applied level with that throttling off. No-op elsewhere. want(): the level of this moment, for a browser that is kept while the power switch is
    turned; without it Chrome's own children stand above normal, where nothing of these scripts belongs"""
    if os.name != "nt" or not _state["applied"] or not want and level(_state["name"]) == "normal":
        return
    import ctypes
    import threading
    import time
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.CloseHandle.argtypes = [wintypes.HANDLE]

    def loop():
        while proc.poll() is None:
            try:
                to = LEVELS[want()][0] if want else flags()
                for c in [proc.pid, *descendants(proc.pid)] if want else descendants(proc.pid):
                    h = k.OpenProcess(0x0200, False, c)          # PROCESS_SET_INFORMATION
                    if h:
                        k.SetPriorityClass(h, to)
                        unthrottle(h)
                        k.CloseHandle(h)
            except Exception:  # noqa: BLE001
                pass
            time.sleep(every)
    threading.Thread(target=loop, daemon=True).start()


# ---------------------------------------------------------------- one watch per job
TOOLS = ("python", "ffmpeg", "ffprobe", "node", "chrome", "chromium", "msedge", "headless_shell")      # what a job runs


def _names(text, d):
    """does this text name the folder d (as C:\\x\\job, C:/x/job or /c/x/job), and not only a longer name that starts like it?"""
    t, d = text.replace("\\\\", "/").replace("\\", "/").lower(), str(d).replace("\\", "/").rstrip("/").lower()
    forms = [d] + ([f"/{d[0]}{d[2:]}"] if d[1:2] == ":" else [])
    return any(re.search(r"(?<![\w.-])" + re.escape(f) + r"(?![\w.-])", t) for f in forms)


def belongs(exe, cmdline, cwd, d):
    """is this program one of the job in folder d? By its command line; by its working folder only for the tools of a job, since
    the agent itself (a node program) and an editor may have been opened in that folder"""
    if not exe.startswith(TOOLS):
        return False
    line = " ".join(cmdline)
    if exe.startswith("node") and re.search(r"claude-code|codex|cursor|\\mcp\\|/mcp/|mcp-server", line, re.I):
        return False
    if _names(line, d):
        return True
    if not cwd or exe.startswith("node") and "hyperframes" not in line:
        return False
    if _names(cwd, d):
        return True
    return any(_names(os.path.normpath(os.path.join(cwd, a)), d) for a in cmdline[1:] if a[:1] != "-" and re.search(r"[\\/]", a) and len(a) < 400)


def is_camera(cmdline):
    """does this command line film? fast_render.py, but not its quick questions (--stretch, --stop, --check), the kept browsers for films (b0, b1, ...), and the server of a
    film's stills with its browser (film_server.py): twelve writers wait for it"""
    line = " ".join(cmdline).replace("\\", "/")
    return "fast_render.py" in line and not re.search(r"--(stretch|join|stop|check)\b", line) or bool(re.search(r"/look\.py _keep \S*/(b\d+|sv_\w+)( |$)|/film_server\.py _serve ", line))


def ancestors():
    """this process and all above it: the shell and the agent that started it"""
    snap, p = snapshot() if os.name == "nt" else {}, os.getpid()
    out = {0, 4, p}
    while p in snap and snap[p][0] not in out:
        p = snap[p][0]
        out.add(p)
    return out


def _lock(name):
    """an open file that holds this name for the whole machine until it is closed, or None when somebody has it"""
    f = open(Path(tempfile.gettempdir()) / f"{name}.lock", "a+")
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


def watch(dirs, name=None, cores=None, hours=12.0, every=1.5, over=None, above=None, say=print):
    """while the job runs: every program of these folders, and all it starts, at the job's level and out of efficiency mode"""
    if os.name != "nt":
        say("watch: nothing to do here (only Windows puts background programs on its slow cores)")
        return 0
    above = (above or set()) | ancestors()              # never touched
    dirs = [Path(d).resolve() for d in dirs]
    held = _lock("vsr_watch_" + hashlib.sha1("|".join(sorted(str(d).lower() for d in dirs)).encode()).hexdigest()[:12])
    if not held:
        say("watch: this job has its watch already (`run.py start` starts one)")
        return 0
    try:
        import psutil
    except ImportError:
        say("watch: NOT running, it needs psutil to see which programs belong to the job: pip install psutil")
        return 1
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    stops = [d / "watch.stop" for d in dirs]
    for f in stops:
        f.unlink(missing_ok=True)
    total, t0 = os.cpu_count() or 1, time.time()

    def born(pid):
        try:
            return psutil.Process(pid).create_time()
        except psutil.Error:
            return None

    def closed(d):
        try:                                            # run.py finish has written its report after this watch began
            return not d.exists() or (d / "RUN_REPORT.md").stat().st_mtime > t0 and "## Not finished" not in (d / "RUN_REPORT.md").read_text(encoding="utf-8")
        except OSError:
            return False
    seen, done, n, shown = {}, {}, 0, 0
    say(f"watch: programs of {', '.join(d.name for d in dirs)} at level {level(name)}, power {power()}, out of efficiency mode")
    while time.time() - t0 < hours * 3600 and not (over and over()):
        if any(f.exists() for f in stops) or all(closed(d) for d in dirs):
            break
        snap = snapshot()
        for pid in [x for x in seen if x not in snap or seen[x][:2] != snap[x]]:         # ended, or its number went to another program
            seen.pop(pid)
            done.pop(pid, None)
        for pid, (parent, exe) in snap.items():
            if pid not in seen:
                mine = films = False
                if pid not in above and exe.startswith(TOOLS):
                    try:
                        q = psutil.Process(pid)
                        line = q.cmdline()
                        mine = any(belongs(exe, line, "", d) for d in dirs) or any(belongs(exe, line, q.cwd(), d) for d in dirs)
                        films = is_camera(line)
                    except (psutil.Error, OSError):
                        pass
                seen[pid] = (parent, exe, mine, films)
        ours = {x for x, v in seen.items() if v[2]}
        todo = list(ours)
        while todo:                                     # and what they started: a child is never older than its parent
            up = todo.pop()
            for c, v in seen.items():
                if v[0] == up and c not in ours and c not in above and (c in done or (born(c) or 0) >= (born(up) or 1e18) - .05):
                    ours.add(c)
                    todo.append(c)
        cam, todo = {x for x in ours if seen[x][3]}, [x for x in ours if seen[x][3]]
        while todo:                                     # what the camera started belongs to the camera
            up = todo.pop()
            for c in ours - cam:
                if seen[c][0] == up:
                    cam.add(c)
                    todo.append(c)
        base, c_n = level(name), min(total, cores or threads())
        for pid in ours:
            lv = (CAMERA[power()] if not name else name) if pid in cam else base
            if done.get(pid) == (lv, c_n):
                continue
            h = k.OpenProcess(0x0200 | 0x1000, False, pid)
            if h:
                k.SetPriorityClass(h, LEVELS[lv][0])
                unthrottle(h)
                if total <= 64 and (c_n < total or done.get(pid) or cores):
                    k.SetProcessAffinityMask(h, _mask(c_n))
                k.CloseHandle(h)
                n += pid not in done
            done[pid] = (lv, c_n)
        if time.time() - shown > 60:
            shown = time.time()
            say(f"watch {time.strftime('%H:%M')}: {len(ours)} programs of the job run now, {n} treated, level {base}{f', {len(cam)} of the camera at {CAMERA[power()]}' if cam and not name else ''}, {c_n} of {total} threads")
        time.sleep(every)
    held.close()
    say(f"watch: over, {n} programs treated in {(time.time() - t0) / 60:.0f} min")
    return 0


def memory():
    """(GB of this machine, GB free now); 0 and None when it does not say. On Windows free is also what may still be promised to programs: when memory and
    page file are given away, a program gets none although there is some free"""
    if os.name == "nt":
        try:
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "free", "page", "pagefree", "virt", "virtfree", "ext")]
            m = Status(ctypes.sizeof(Status))
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return m.total / 2 ** 30, min(m.free, m.pagefree) / 2 ** 30
        except Exception:  # noqa: BLE001
            pass
    try:
        import psutil
        v = psutil.virtual_memory()
        return v.total / 2 ** 30, v.available / 2 ** 30
    except Exception:  # noqa: BLE001
        pass
    try:
        page = os.sysconf("SC_PAGE_SIZE") / 2 ** 30
        total = page * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, ValueError, OSError):
        return 0, None
    try:
        return total, page * os.sysconf("SC_AVPHYS_PAGES")
    except (ValueError, OSError):                          # macOS
        return total, None


def spare():
    """GB of memory that are free beyond what has to stay free (5 GB, a sixth of a smaller computer's); below 0: too little. None: it does not say"""
    gb, free = memory()
    return None if free is None else free - min(5., gb / 6 or 5.)


def floor(second=False):
    """GB that have to be free before a tab, a browser or a comparison starts beside what runs: 6 on a computer with 32 GB, 8 with the light switch; a fifth of the memory
    (light: a quarter) of a smaller one. second: a second browser, only above 12 GB (three eighths of a smaller one). $VSR_MEMORY_FLOOR names another number"""
    try:
        return max(0., float(os.environ["VSR_MEMORY_FLOOR"]))
    except (KeyError, ValueError):
        pass
    gb, light = memory()[0] or 32., power() == "light"
    n = min(8., gb / 4) if light else min(6., gb / 5)
    return max(n, min(12., gb * 3 / 8)) if second else n


def short(soon=0., second=False):
    """"" when there is memory for something new, else why not, in words. soon: GB that things started a moment ago will still take"""
    free, need = memory()[1], floor(second)
    return "" if free is None or free - soon >= need else f"{free:.1f} GB of memory free, {need:.0f} have to be free before {'a second browser' if second else 'anything new'} starts (power {power()})"


def _treat(pid, lv, n):
    """a program and everything below it: this level, the last n CPU threads (Windows)"""
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import wintypes
        k, total = ctypes.WinDLL("kernel32"), os.cpu_count() or 1
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        for x in [pid, *descendants(pid)]:
            h = k.OpenProcess(0x0200 | 0x1000, False, x)
            if h:
                k.SetPriorityClass(h, LEVELS[lv][0])
                unthrottle(h)
                if total <= 64:
                    k.SetProcessAffinityMask(h, _mask(n))
                k.CloseHandle(h)
    except Exception:  # noqa: BLE001
        pass


def before_end(pid):
    """just before a program is ended. Its last thread has to run to give its memory back, and at the idle level, on the few CPU threads of the light switch and beside a film,
    it got no turn: a closed browser stayed for minutes"""
    _treat(pid, "below", os.cpu_count() or 1)


def follow(every=1.):
    """for a program that lives for hours: itself and all it has started take the level and the CPU threads of the switch as soon as it is turned"""
    import threading

    def loop():
        was = (power(), level())
        while True:
            time.sleep(every)
            now = (power(), level())
            if now == was:
                continue
            was = now
            if os.environ.get("VSR_JOBS") == "2" and now[0] != "light" and _state.get("jobs_by_light"):
                os.environ.pop("VSR_JOBS")
            apply()
            _treat(os.getpid(), level(), threads())
    threading.Thread(target=loop, daemon=True).start()


def browsers(working=None):
    """how many browsers may work at once on this machine, whoever asks (two tabs for stills count as one): one with the light switch; else by the
    memory 2 under 12 GB, 3 under 24, 4 from there on, and 6 with the full switch while 6 GB are free. $VSR_RENDERS or $VSR_BROWSERS can only make it
    smaller. With too little free memory there are fewer. working: how many work just now. They have their memory already, so one more needs one GB
    more, and one less gives one back"""
    p, gb, free, room = power(), *memory(), spare()
    n = 1 if p == "light" else 2 if gb < 12 else 3 if gb < 24 else 4
    if n == 4 and p == "full" and free is not None and (working is not None or free >= 6):
        n = 6
    env = next((int(e) for e in (os.environ.get(v, "").strip() for v in ("VSR_RENDERS", "VSR_BROWSERS")) if e.isdigit() and int(e) > 0), n)
    n = min(n, env)
    if room is not None and working is not None:
        n = min(n, working + math.floor(room))
    elif room is not None and room < 0:
        n += math.floor(room)
    return max(1, n)


def cameras():
    """how many browsers the camera keeps for itself while it has something to film, whatever the others ask for. Fewer only when the memory is nearly gone"""
    p, (gb, free) = power(), memory()
    n = 1 if p == "light" or gb < 12 else 2 if p == "normal" or gb < 24 else 4        # 6 filmed no more than 4, and the graphics card opens 8 encoders at once
    if free is not None and free < 3:
        n = max(1, n // 2)
    env = next((int(e) for e in (os.environ.get(v, "").strip() for v in ("VSR_RENDERS", "VSR_BROWSERS")) if e.isdigit() and int(e) > 0), n)
    return min(n, env)


# ---------------------------------------------------------------- people first
class People:
    """what the servers of a film (clips: desk.py, stills: film_server.py) tell the camera: so many orders of waiting people are in their hands. A small file, touched every second
    while there are any; a server that dies leaves nothing behind that counts"""

    def __init__(self, name):
        import threading
        d = _people()
        d.mkdir(parents=True, exist_ok=True)
        self.f, self.n, self.cv = d / f"{name}_{os.getpid()}", 0, threading.Condition()
        threading.Thread(target=self._tell, daemon=True).start()

    def _tell(self):
        while True:
            with self.cv:
                if not self.n:
                    self.cv.wait()
            try:
                self.f.write_text(str(self.n))
            except OSError:
                pass
            time.sleep(1)

    def __enter__(self):
        with self.cv:
            self.n += 1
            self.cv.notify()
        return self

    def __exit__(self, *_):
        with self.cv:
            self.n -= 1


def _people():
    return Path(os.environ.get("VSR_PEOPLE_DIR") or Path(tempfile.gettempdir()) / "vsr_people")


def waiting(within=4.):
    """how many orders of people the servers of this machine have in their hands, now or some seconds ago"""
    n, now = 0, time.time()
    try:
        for f in _people().iterdir():
            try:
                old = now - f.stat().st_mtime
                n += max(1, int(f.read_text() or 1)) if old < within else 0
                if old > 3600:
                    f.unlink()
            except (OSError, ValueError):
                pass
    except OSError:
        pass
    return n


_TWO = [False]                                          # the second browser of the camera is allowed: it comes with a GB to spare and goes when one is lacking, not to and fro


def film_floor():
    """the browsers the camera keeps whatever stands in line: two, one while the memory is short. (With "none beside ten orders" twelve writers had ten in line all the
    time: 22 s of a film were there at minute 25, and the last scene was filmed 12 minutes after the last writer)"""
    room = spare()
    _TWO[0] = room is None or room >= (-1 if _TWO[0] else 1)
    return min(cameras(), 2 if _TWO[0] else 1)


def film_hands():
    """how many browsers the camera uses at this moment, while it has something to film. film_floor() of them always. PEOPLE FIRST decides about those above: all of cameras() when nobody
    waits for a clip or a still, half of them beside one or two orders, none of them beside more. A piece takes ten seconds and more: who has asked a moment ago asks again, so all of them only after 15 s without an order"""
    n, w = cameras(), waiting()
    return max(film_floor(), n // 2 if w or waiting(15) else n) if w < 3 else film_floor()


def heavy(running=0, gb=1.):
    """how many big jobs beside the browsers (a picture model, a mix) may run at once now on this machine, whoever starts them: one for every four
    CPU threads the switch gives, and fewer when the memory is short. ffmpeg is not counted here, it has its gate. running: how many run already; gb: what one more needs. At least 1"""
    n, room = max(1, threads() // 4), spare()
    return n if room is None else max(1, min(n, running + math.floor(room / gb)))


@contextmanager
def slot(name, n=1, wait=1200):
    """one of n places on this machine, whoever asks (several builders work at once); the locks are the system's own, so a
    place is free again when its process ends, however it ends. After `wait` seconds the work goes on without one"""
    t0, said, f = time.time(), False, None
    try:
        while not f and time.time() - t0 < wait:
            for k in range(n):
                f = _lock(f"{name}.{k}" if k else name)
                if f:
                    break
            if not f:
                if not said:
                    print(f"waiting: {n} of these run on this machine already", file=sys.stderr, flush=True)
                    said = True
                time.sleep(.25)
        if said:
            try:
                import clock
                clock.note("waiting", f"for a free place: {name}", t0)
            except Exception:  # noqa: BLE001
                pass
        yield
    finally:
        if f:
            f.close()


lower_self = apply                                      # older name


def run(cmd, input=None, capture_output=True, text=False, errors=None, check=False, stdin=None, **kw):
    """subprocess.run at the applied level, unthrottled; output captured by default, stdin closed unless input"""
    if not _state["applied"]:
        apply()
    pipe = subprocess.PIPE if capture_output else None
    p = _Popen(cmd, stdin=subprocess.PIPE if input is not None else (stdin or subprocess.DEVNULL),
               stdout=pipe, stderr=pipe, text=text or bool(errors), errors=errors, **kw)
    out, err = p.communicate(input)
    r = subprocess.CompletedProcess(cmd, p.returncode, out, err)
    if check:
        r.check_returncode()
    return r


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if a[0] == "power":
        if len(a) > 1:
            if a[1] not in POWERS:
                sys.exit(f"power: light, normal or full, not {a[1]!r}")
            POWER_FILE.parent.mkdir(parents=True, exist_ok=True)
            POWER_FILE.write_text(json.dumps({"power": a[1], "t": time.time()}), encoding="utf-8")
        print(f"power {power()}: level {level()}, {threads()} of {os.cpu_count()} CPU threads, {jobs()} decoders, {browsers()} browser(s) at once, {memory()[1] or 0:.1f} GB of memory free")
        return 0
    if a[0] == "watch":
        import argparse
        ap = argparse.ArgumentParser(prog="priority.py watch")
        ap.add_argument("--dir", action="append", required=True, help="the job folder (repeat it for a pack and its film)")
        ap.add_argument("--level", choices=sorted(LEVELS), help="default: what the power switch says")
        ap.add_argument("--cores", default="", help="all, or a number of CPU threads (default: what the power switch says)")
        ap.add_argument("--hours", type=float, default=12.0)
        o = ap.parse_args(a[1:])
        gone = [d for d in o.dir if not Path(d).is_dir()]
        if gone:
            sys.exit(f"watch: no such folder: {', '.join(gone)}")
        cores = (os.cpu_count() or 1) if o.cores == "all" else int(o.cores) if o.cores.isdigit() and int(o.cores) else None
        apply("below")                                  # the watch itself is small
        os.environ.pop("VSR_PRIORITY", None)            # its own level is not the job's
        return watch(o.dir, o.level, cores, o.hours, say=lambda x: print(x, flush=True))
    apply()                                             # python priority.py CMD ...: run any command at the level
    return subprocess.run(a).returncode


if __name__ == "__main__":
    sys.exit(main())
