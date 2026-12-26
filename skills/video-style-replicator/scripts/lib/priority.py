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

    python lib/priority.py power light|normal|full     # for 12 hours, whichever shell or agent starts the scripts; `power` alone shows it
  light   the owner works on it: idle class, half of the CPU threads, one browser, 2 decoders
  normal  (default) below normal, all threads
  full    nobody is there: normal class, all threads
$VSR_POWER=light|normal|full does the same for one shell. VSR_PRIORITY, VSR_JOBS and VSR_RENDERS, when set, win over it.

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

LEVELS = {"idle": (0x00000040, 19), "below": (0x00004000, 10), "normal": (0x00000020, 0)}
_CLASS_MASK = 0x00000040 | 0x00004000 | 0x00000020 | 0x00008000 | 0x00000080 | 0x00000100
_state = {"applied": None, "name": None}
POWERS = {"light": "idle", "normal": "below", "full": "normal"}
POWER_FILE = Path(os.environ.get("BROLL_STATE_DIR") or Path.home() / ".cache" / "video-style-replicator") / "power.json"
POWER_S = 12 * 3600                                     # a switch left on "full" does not outlive the job by days


def power():
    """light / normal / full: $VSR_POWER, else what `priority.py power` saved less than 12 h ago, else normal"""
    p = os.environ.get("VSR_POWER", "").strip().lower()
    if p in POWERS:
        return p
    try:
        d = json.loads(POWER_FILE.read_text(encoding="utf-8"))
        return d["power"] if d["power"] in POWERS and time.time() - d["t"] < POWER_S else "normal"
    except (OSError, ValueError, KeyError, TypeError):
        return "normal"


def level(name=None):
    """the level name to use: an explicit one, else $VSR_PRIORITY / $QA_PRIORITY, else the power switch's (below)"""
    name = (name or os.environ.get("VSR_PRIORITY") or os.environ.get("QA_PRIORITY") or POWERS[power()]).strip().lower()
    return name if name in LEVELS else "below"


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
        os.environ["VSR_PRIORITY"] = lv                 # Python children read the same level; without a name they read the switch
    if power() == "light":                              # for the children that read these two themselves
        os.environ.setdefault("VSR_JOBS", "2")
        os.environ.setdefault("VSR_RENDERS", "1")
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


def guard_tree(proc, every=.5):
    """a browser starts its own children, and Windows puts each of them in efficiency mode when its class is below normal (a
    page then takes a minute instead of a second). While `proc` (a Popen) runs, a thread keeps every process below it at the
    applied level with that throttling off. No-op elsewhere"""
    if os.name != "nt" or not _state["applied"] or level(_state["name"]) == "normal":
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
                for c in descendants(proc.pid):
                    h = k.OpenProcess(0x0200, False, c)          # PROCESS_SET_INFORMATION
                    if h:
                        k.SetPriorityClass(h, flags())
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
                mine = False
                if pid not in above and exe.startswith(TOOLS):
                    try:
                        q = psutil.Process(pid)
                        line = q.cmdline()
                        mine = any(belongs(exe, line, "", d) for d in dirs) or any(belongs(exe, line, q.cwd(), d) for d in dirs)
                    except (psutil.Error, OSError):
                        pass
                seen[pid] = (parent, exe, mine)
        ours = {x for x, v in seen.items() if v[2]}
        todo = list(ours)
        while todo:                                     # and what they started: a child is never older than its parent
            up = todo.pop()
            for c, v in seen.items():
                if v[0] == up and c not in ours and c not in above and (c in done or (born(c) or 0) >= (born(up) or 1e18) - .05):
                    ours.add(c)
                    todo.append(c)
        lv, c_n = level(name), min(total, cores or threads())
        for pid in ours:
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
            say(f"watch {time.strftime('%H:%M')}: {len(ours)} programs of the job run now, {n} treated, level {lv}, {c_n} of {total} threads")
        time.sleep(every)
    held.close()
    say(f"watch: over, {n} programs treated in {(time.time() - t0) / 60:.0f} min")
    return 0


def browsers():
    """how many renders this machine's memory carries at once ($VSR_RENDERS when set; one with the light switch): 2 under 12 GB,
    3 under 24, else 4"""
    env = os.environ.get("VSR_RENDERS", "").strip()
    if env.isdigit() and int(env) > 0:
        return int(env)
    if power() == "light":
        return 1
    try:
        gb = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 30
    except (AttributeError, ValueError, OSError):          # Windows
        try:
            import psutil
            gb = psutil.virtual_memory().total / 2 ** 30
        except Exception:  # noqa: BLE001
            gb = 0
    return 2 if gb < 12 else 3 if gb < 24 else 4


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
                time.sleep(1)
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
        print(f"power {power()}: level {level()}, {threads()} of {os.cpu_count()} CPU threads, {jobs()} decoders, {browsers()} browser(s) at once")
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
