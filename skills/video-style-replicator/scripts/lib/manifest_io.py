"""One shot's entry of BROLL_DIR/manifest.json, updated safely when several sourcing runs write the same manifest at once
(source.py library's stock run, source.py real, source.py posts): a lock file, the manifest re-read from disk, only this
shot's entry changed, an atomic replace. Without it the last writer's in-memory copy wiped the others' entries."""
import json
import os
import time
from pathlib import Path


def update(mpath, sid, fn, timeout=120.0):
    """fn(prev_entry: dict) -> new entry; returns the whole manifest as written"""
    mpath = Path(mpath)
    lock = mpath.with_name(mpath.name + ".lock")
    t0 = time.time()
    while True:
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:                                            # a lock left by a killed run
                if time.time() - lock.stat().st_mtime > 60:
                    lock.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.time() - t0 > timeout:
                raise TimeoutError(f"{lock} held for {timeout:.0f} s")
            time.sleep(0.05)
    try:
        man = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {}
        man[sid] = fn(man.get(sid) or {})
        tmp = mpath.with_name(mpath.name + f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, mpath)
        return man
    finally:
        os.close(fd)
        lock.unlink(missing_ok=True)
