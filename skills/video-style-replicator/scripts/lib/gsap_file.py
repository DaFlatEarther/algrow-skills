"""gsap_file.py - the animation library every page of a kit or film loads (assets/gsap.min.js), put there when it is missing.

    import gsap_file
    why = gsap_file.ensure(PACK / "assets")          # "" when it is there now, else one sentence that says what to do
    python lib/gsap_file.py PACK/assets

It is not part of the skill (its licence is its own: https://gsap.com/standard-license): the first call on a computer takes it once
from jsdelivr into ~/.cache/video-style-replicator/, every later one copies it from there. Without it a page still has its first
picture, but nothing moves and no page check can run. Never raises, never writes over a file that is there."""
import hashlib
import os
import sys
import threading
import time
import urllib.request
from pathlib import Path

VERSION = "3.14.2"
URL = f"https://cdn.jsdelivr.net/npm/gsap@{VERSION}/dist/gsap.min.js"
SHA256 = "c174bfce53a729418d57a8ad8625e7247c793a22fef8e2851e3cfa3de9cd8280"
STORE = Path(os.environ.get("BROLL_STATE_DIR") or Path.home() / ".cache" / "video-style-replicator") / f"gsap-{VERSION}.min.js"
_done = {}


def right(f):
    try:
        return hashlib.sha256(Path(f).read_bytes()).hexdigest() == SHA256
    except OSError:
        return False


def _put(f, data):
    """whole or not at all: several agents may ask at the same second"""
    f.parent.mkdir(parents=True, exist_ok=True)
    n = f.with_name(f".{f.name}.{os.getpid()}.{threading.get_ident()}")
    n.write_bytes(data)
    for k in range(10):
        try:
            os.replace(n, f)
            return
        except OSError:                                                    # Windows: somebody reads it right now
            if f.is_file() and f.stat().st_size:
                break
            time.sleep(.05 * (k + 1))
    n.unlink(missing_ok=True)


def fetch(timeout=20):
    """the file of the store, downloaded when it is not there or damaged"""
    if not right(STORE):
        with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout) as r:
            data = r.read(1_000_000)
        if hashlib.sha256(data).hexdigest() != SHA256:
            raise OSError(f"{len(data)} bytes came that are not GSAP {VERSION} (a login page of the network?)")
        _put(STORE, data)
    return STORE


def ensure(assets, timeout=20):
    """"" when ASSETS/gsap.min.js is there (now), else why not. One try per folder and program when the network refuses"""
    f = Path(assets) / "gsap.min.js"
    if f.is_file() and f.stat().st_size:
        return ""
    k = str(f.resolve()).lower()
    if k not in _done:
        try:
            _put(f, fetch(timeout).read_bytes())
            return ""
        except OSError as e:                                               # URLError, a time limit and a full disk are OSErrors too
            _done[k] = f"gsap.min.js is missing in {Path(assets).as_posix()} and could not be fetched ({str(e)[:120]}): save {URL} there"
    return _done[k]


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    sys.exit(ensure(sys.argv[1]) or print(f"{sys.argv[1]}/gsap.min.js is there"))
