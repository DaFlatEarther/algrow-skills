"""computer.py - what the skill needs on a computer (the lists `doctor.py` tests), and how a command is written so that it can be copied into a shell there."""
import os
import re
import shutil
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
PROGRAMS = [("ffmpeg", "install ffmpeg and put it on PATH"),
            ("ffprobe", "comes with ffmpeg"),
            ("yt-dlp", "optional: pip install yt-dlp  (reference links, YouTube b-roll)")]
PACKAGES = [("numpy", "numpy", True), ("cv2", "opencv-python", True),
            ("PIL", "Pillow", True), ("scipy", "scipy", True),
            ("scenedetect", "scenedetect[opencv]", True), ("requests", "requests", True),
            ("yt_dlp", "yt-dlp", False), ("torch", "torch", False), ("transformers", "transformers", False),
            ("sentencepiece", "sentencepiece", False), ("faster_whisper", "faster-whisper", False),
            ("psutil", "psutil", False), ("playwright", "playwright", False)]
GET_HF = "npx -y hyperframes@0.8.162 --version"


def hyperframes_here():
    """is the package there, with the puppeteer-core the page checks use? (npx alone says nothing: its store can be emptied). The places shot_probe.mjs looks at"""
    roots = [Path(os.environ["LOCALAPPDATA"]) / "npm-cache/_npx"] if os.environ.get("LOCALAPPDATA") else []
    if any(next(r.glob("*/node_modules/puppeteer-core/package.json"), None) for r in [*roots, Path.home() / ".npm/_npx"]):
        return True
    exe = shutil.which("hyperframes")                     # npm i -g: beside the program on Windows, in lib elsewhere
    return bool(exe) and any((d / "node_modules/hyperframes").is_dir() for d in (Path(exe).parent, Path(exe).resolve().parents[1], Path(exe).parent.parent / "lib"))


def python():
    """how the user's shell calls Python: macOS often has only python3"""
    return "python" if shutil.which("python") else "python3"


def quoted(p):
    p = Path(p).as_posix()
    return f'"{p}"' if re.search(r"[^\w./:~-]", p) else p


def script(name):
    return f"{python()} {quoted(SCRIPTS / name)}"
