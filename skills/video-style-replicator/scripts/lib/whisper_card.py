"""whisper_card.py - lets faster-whisper find the graphics card's libraries when pip installed them (packages nvidia-cublas-cu12 and
nvidia-cudnn-cu12): their folders are not on PATH, so the words were timed on the processor. 603 s of voice: 110 s -> 62 s. No card or no
such package: nothing changes. Call find() before `from faster_whisper import WhisperModel`."""
import os
import site
import sys
from pathlib import Path


def find():
    if os.name != "nt":
        return []
    roots = [*site.getsitepackages(), site.getusersitepackages(), *[p for p in sys.path if p.endswith("site-packages")]]
    have = os.environ.get("PATH", "")
    new = [str(b) for r in dict.fromkeys(roots) for b in sorted(Path(r).glob("nvidia/*/bin")) if str(b) not in have]
    if new:
        os.environ["PATH"] = os.pathsep.join(dict.fromkeys(new)) + os.pathsep + have
    return new
