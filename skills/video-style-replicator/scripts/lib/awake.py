#!/usr/bin/env python3
"""
awake.py - keeps the computer from going to sleep while a job runs. `run.py start` starts it, `run.py finish` stops it.

    python awake.py start  --dir JOB_DIR [--hours 6]
    python awake.py status --dir JOB_DIR
    python awake.py stop   --dir JOB_DIR          # when you leave a job unfinished

One small Python process per job holds the request; the job folder's AWAKE.json says which one (pid, a token, its start time,
its end). It ends by itself at the end time, when the job folder is gone, or when AWAKE.json is removed or names another process.
What it asks for, without admin rights, and never about the display, which goes dark as usual:
  Windows  SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
  macOS    caffeinate -i, tied to our process (-w), so it cannot outlive it
  Linux    systemd-inhibit --what=idle:sleep, also tied to our process; without systemd-inhibit it says so and does nothing
A laptop still sleeps when its lid is closed.
On Windows the same process runs `priority.py watch` for the job folder: the programs of the job stay out of efficiency mode,
which would put them on the slow cores.
"""
import argparse
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import priority  # noqa: E402

HOURS = 6.0
FILE = "AWAKE.json"


def _read(d):
    try:
        r = json.loads((Path(d) / FILE).read_text(encoding="utf-8"))
        return r if isinstance(r, dict) and r.get("pid") else None
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- is that process ours?
def birth(pid):
    """when a process started, as the system says it; with the pid it names one process for good. None: no such process"""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32")
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        k.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        h = k.OpenProcess(0x1000, False, int(pid))                     # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return None
        try:
            t, code = [wintypes.FILETIME() for _ in range(4)], wintypes.DWORD()
            if not k.GetProcessTimes(h, *(ctypes.byref(x) for x in t)) or not k.GetExitCodeProcess(h, ctypes.byref(code)) or code.value != 259:
                return None
            return str((t[0].dwHighDateTime << 32) + t[0].dwLowDateTime)
        finally:
            k.CloseHandle(h)
    r = subprocess.run(["ps", "-o", "lstart=", "-p", str(int(pid))], capture_output=True, text=True,
                       env=dict(os.environ, LC_ALL="C", TZ="UTC0"))    # the same words after a change of time zone
    return " ".join(r.stdout.split()) or None


def ours(rec):
    """the process AWAKE.json names is running and is the one we started (a pid can be given to another program later)"""
    if not rec or not rec.get("birth") or birth(rec["pid"]) != rec["birth"]:
        return False
    if os.name != "nt":
        r = subprocess.run(["ps", "-ww", "-o", "command=", "-p", str(int(rec["pid"]))], capture_output=True, text=True)
        return str(rec.get("token")) in r.stdout
    return True


# ---------------------------------------------------------------- the process that holds the request
def _request():
    """ask the system -> (what was used, child process or None); (None, None) when nothing here can do it"""
    me = str(os.getpid())
    if os.name == "nt":
        import ctypes
        ok = ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(0x80000000 | 0x00000001))
        return ("SetThreadExecutionState", None) if ok else (None, None)
    quiet = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if sys.platform == "darwin":
        tries = {"caffeinate -i": ["caffeinate", "-i", "-w", me]}
    else:                                                              # some sessions may only hold off the idle timer
        tries = {f"systemd-inhibit {what}": ["systemd-inhibit", f"--what={what}", "--who=video-style-replicator", "--why=a job is running",
                                             "--mode=block", "sh", "-c", f"while kill -0 {me} 2>/dev/null; do sleep 5; done"] for what in ("idle:sleep", "idle")}
    for how, cmd in tries.items():
        if shutil.which(cmd[0]):
            c = subprocess.Popen(cmd, **quiet)
            time.sleep(1)
            if c.poll() is None:                                       # refused (a sandbox, no session): it ends at once
                return how, c
    return None, None


def hold(d, seconds, token):
    """the background process: one per job, over when the time is up, the folder is gone or AWAKE.json is not ours any more"""
    d, f = Path(d), Path(d) / FILE
    now = time.time()
    rec = {"pid": os.getpid(), "token": token, "birth": birth(os.getpid()), "started": round(now), "until": round(now + seconds, 1), "how": "starting"}
    for _ in range(5):                                                 # claim the job, or leave it to the one that has it
        try:
            with open(f, "x", encoding="utf-8") as h:
                json.dump(rec, h)
            break
        except FileExistsError:
            other = _read(d)
            if other is None:
                time.sleep(0.3)                                        # being written this very moment, or left broken
                other = _read(d)
            if ours(other):
                return
            f.unlink(missing_ok=True)
        except OSError:
            return
    else:
        return
    if os.name == "nt":                                                # our starter still waits, so its shell and its agent are known here
        threading.Thread(target=priority.watch, args=([d],), kwargs={"hours": seconds / 3600, "above": priority.ancestors(), "say": lambda x: None},
                         daemon=True).start()
    how, child = _request()

    def bye(*_):
        if child and child.poll() is None:
            child.terminate()
        if (_read(d) or {}).get("token") == token:
            f.unlink(missing_ok=True)
        os._exit(0)
    signal.signal(signal.SIGTERM, bye)
    if not how:
        rec["how"] = None                                              # start() reads it, says so and removes the file
        f.write_text(json.dumps(rec), encoding="utf-8")
        time.sleep(3)
        bye()
    rec["how"] = how
    f.write_text(json.dumps(rec), encoding="utf-8")
    while time.time() < now + seconds:
        time.sleep(max(0.2, min(5.0, now + seconds - time.time())))
        if (_read(d) or _read(d) or {}).get("token") != token or (child and child.poll() is not None):
            break
    bye()


# ---------------------------------------------------------------- start / stop / status
def start(d, hours=HOURS):
    """-> one line for the user. Starts nothing when this job already has its process."""
    d = Path(d).resolve()
    rec = _read(d)
    if ours(rec):
        return f"computer kept awake until {_clock(rec['until'])} (pid {rec['pid']})"
    token = secrets.token_hex(8)
    exe = (os.name == "nt" and getattr(sys, "_base_executable", None)) or sys.executable      # a venv's python.exe starts a second process
    cmd = [exe, str(Path(__file__).resolve()), "hold", "--dir", str(d), "--seconds", str(max(1.0, hours * 3600)), "--token", token]
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "close_fds": True,
          "cwd": tempfile.gettempdir()}                                # not the job folder: Windows could not delete it
    if exe != sys.executable:                                          # and that python.exe does not see the venv's psutil
        kw["env"] = dict(os.environ, PYTHONPATH=os.pathsep.join(p for p in sys.path if "site-packages" in p))
    try:
        if os.name == "nt":
            base = 0x08000000 | 0x00000200                             # no window, own process group
            try:
                subprocess.Popen(cmd, creationflags=base | 0x01000000, **kw)       # outside the job object of the calling shell
            except OSError:
                subprocess.Popen(cmd, creationflags=base, **kw)
        else:
            subprocess.Popen(cmd, start_new_session=True, **kw)
    except OSError as e:
        return f"the computer is NOT kept awake ({e}): turn its sleep off for this job"
    t_end = time.time() + 15
    while time.time() < t_end:
        rec = _read(d)
        if rec and rec.get("how") != "starting" and (rec.get("token") == token or ours(rec)):
            break
        time.sleep(0.1)
    if rec and rec.get("how") and ours(rec):
        return f"computer kept awake until {_clock(rec['until'])} at most (pid {rec['pid']}, {rec['how']}; the screen may turn off, a laptop's lid stays open)"
    if os.name == "nt" or sys.platform == "darwin" or rec and rec.get("how") == "starting":      # both always have what it needs: only slow to begin
        return "the process that keeps the computer awake is still starting (the computer is busy): `run.py status` shows it, or `lib/awake.py status --dir JOB`"
    return "the computer is NOT kept awake (no caffeinate or systemd-inhibit here): turn its sleep off for this job"


def stop(d):
    """stops this job's process, after checking that it is ours; -> one line"""
    d = Path(d).resolve()
    rec = _read(d)
    if not rec:
        return "nothing to stop: this job keeps no computer awake"
    if ours(rec):
        try:
            os.kill(int(rec["pid"]), signal.SIGTERM)
        except OSError:
            pass
        t_end = time.time() + 5
        while birth(rec["pid"]) == rec["birth"] and time.time() < t_end:
            time.sleep(0.1)
            if os.name != "nt":
                try:
                    os.waitpid(int(rec["pid"]), os.WNOHANG)            # only when it is our own child
                except OSError:
                    pass
        line = f"the computer may sleep again (pid {rec['pid']} stopped)" if birth(rec["pid"]) != rec["birth"] else \
            f"pid {rec['pid']} did not stop; it ends by itself at {_clock(rec['until'])}"
    else:
        line = "the process that kept the computer awake had already ended"
    if (_read(d) or {}).get("token") == rec.get("token"):
        (d / FILE).unlink(missing_ok=True)
    return line


def status(d):
    rec = _read(Path(d).resolve())
    return f"computer kept awake until {_clock(rec['until'])} (pid {rec['pid']})" if ours(rec) else None


def _clock(t):
    return time.strftime("%H:%M", time.localtime(t))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["start", "status", "stop", "hold"])
    ap.add_argument("--dir", default=".")
    ap.add_argument("--hours", type=float, default=HOURS)
    ap.add_argument("--seconds", type=float, help=argparse.SUPPRESS)
    ap.add_argument("--token", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.cmd == "hold":
        return hold(a.dir, a.seconds or a.hours * 3600, a.token or secrets.token_hex(8))
    print({"start": lambda: start(a.dir, a.hours), "stop": lambda: stop(a.dir),
           "status": lambda: status(a.dir) or "this job keeps no computer awake"}[a.cmd]())


if __name__ == "__main__":
    main()
