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
"""
import os
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

LEVELS = {"idle": (0x00000040, 19), "below": (0x00004000, 10), "normal": (0x00000020, 0)}
_CLASS_MASK = 0x00000040 | 0x00004000 | 0x00000020 | 0x00008000 | 0x00000080 | 0x00000100
_state = {"applied": None}


def level(name=None):
    """the level name to use: an explicit one, else $VSR_PRIORITY / $QA_PRIORITY, else below"""
    name = (name or os.environ.get("VSR_PRIORITY") or os.environ.get("QA_PRIORITY") or "below").strip().lower()
    return name if name in LEVELS else "below"


def flags(name=None):
    """creationflags for a child at this level (0 off Windows)"""
    return LEVELS[level(name or _state["applied"])][0] if os.name == "nt" else 0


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


class _Popen(subprocess.Popen):
    """every child: the chosen class (unless the caller set one) and no efficiency-mode throttling"""

    def __init__(self, *a, **kw):
        if os.name == "nt" and _state["applied"]:
            cf = kw.get("creationflags", 0) or 0
            if not cf & _CLASS_MASK:
                kw["creationflags"] = cf | LEVELS[_state["applied"]][0]
        super().__init__(*a, **kw)
        if os.name == "nt":
            try:
                unthrottle(int(self._handle))
            except Exception:  # noqa: BLE001
                pass


def apply(name=None):
    """set this process to the level and make every later child follow it; returns the level name"""
    lv = level(name)
    os.environ["VSR_PRIORITY"] = lv                     # Python children read the same level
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
        elif hasattr(os, "setpriority"):
            cur = os.getpriority(os.PRIO_PROCESS, 0)
            if nice > cur:                              # never raise priority (needs root), never stack nice
                os.setpriority(os.PRIO_PROCESS, 0, nice)
    except Exception:  # noqa: BLE001
        pass
    _state["applied"] = lv
    subprocess.Popen = _Popen
    return lv


def descendants(pid):
    """the pids below a process (Windows)"""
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
    h, e, kids = k.CreateToolhelp32Snapshot(2, 0), Entry(), {}
    e.dwSize = ctypes.sizeof(Entry)
    ok = k.Process32First(h, ctypes.byref(e))
    while ok:
        kids.setdefault(e.parent, []).append(e.pid)
        ok = k.Process32Next(h, ctypes.byref(e))
    k.CloseHandle(h)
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
    if os.name != "nt" or not _state["applied"] or _state["applied"] == "normal":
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
                        k.SetPriorityClass(h, LEVELS[_state["applied"]][0])
                        unthrottle(h)
                        k.CloseHandle(h)
            except Exception:  # noqa: BLE001
                pass
            time.sleep(every)
    threading.Thread(target=loop, daemon=True).start()


def browsers():
    """how many renders this machine's memory carries at once ($VSR_RENDERS when set): 2 under 12 GB, 3 under 24, else 4"""
    env = os.environ.get("VSR_RENDERS", "").strip()
    if env.isdigit() and int(env) > 0:
        return int(env)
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
                f = open(Path(tempfile.gettempdir()) / (f"{name}.{k}.lock" if k else f"{name}.lock"), "a+")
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
                    f.close()
                    f = None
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


if __name__ == "__main__":                              # python priority.py CMD ...: run any command at the level
    import sys
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    apply()
    sys.exit(subprocess.run(sys.argv[1:]).returncode)
