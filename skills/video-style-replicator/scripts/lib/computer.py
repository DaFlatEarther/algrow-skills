"""computer.py - what this computer has, found in under a second without loading anything: the tools, the graphics card, memory, free disk.

The lists of what the skill needs live here: `doctor.py` tests each of them for real (it loads them, that takes longer), `onboard.py` only looks whether they
are there and says it in plain words, with the one command that installs what is missing. Nothing here installs anything."""
import importlib.util
import os
import platform
import re
import shutil
import subprocess
import sys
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
DISK = 30                                                        # GB: under that the user is told


def hyperframes_here():
    """is the package there, with the puppeteer-core the page checks use? (npx alone says nothing: its store can be emptied). The places shot_probe.mjs looks at"""
    if os.environ.get("HYPERFRAMES_DIST") and Path(os.environ["HYPERFRAMES_DIST"]).is_dir():      # a copy the program brought
        return True
    roots = [Path(os.environ["LOCALAPPDATA"]) / "npm-cache/_npx"] if os.environ.get("LOCALAPPDATA") else []
    if any(next(r.glob("*/node_modules/puppeteer-core/package.json"), None) for r in [*roots, Path.home() / ".npm/_npx"]):
        return True
    exe = shutil.which("hyperframes")                     # npm i -g: beside the program on Windows, in lib elsewhere
    return bool(exe) and any((d / "node_modules/hyperframes").is_dir() for d in (Path(exe).parent, Path(exe).resolve().parents[1], Path(exe).parent.parent / "lib"))


def there(module):
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def program(name):
    """on PATH, and not only the skill's own gate in front of ffmpeg (scripts/bin)"""
    gate = str(SCRIPTS / "bin").lower()
    return shutil.which(name, path=os.pathsep.join(d for d in os.environ.get("PATH", "").split(os.pathsep) if d.lower().rstrip("\\/") != gate))


def python():
    """how the user's shell calls Python: macOS often has only python3"""
    return "python" if shutil.which("python") else "python3"


def quoted(p):
    p = Path(p).as_posix()
    return f'"{p}"' if re.search(r"[^\w./:~-]", p) else p


def script(name):
    return f"{python()} {quoted(SCRIPTS / name)}"


def graphics():
    """the name of the graphics card, "" when this computer does not say it quickly"""
    names = []
    try:
        if os.name == "nt":
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}") as h:
                for k in range(winreg.QueryInfoKey(h)[0]):
                    try:
                        with winreg.OpenKey(h, winreg.EnumKey(h, k)) as c:
                            names.append(str(winreg.QueryValueEx(c, "DriverDesc")[0]))
                    except OSError:
                        pass
        elif sys.platform == "darwin":
            if platform.machine() == "arm64":
                names.append(subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True, timeout=3).stdout.strip())
        else:
            names += [m[1] for f in Path("/proc/driver/nvidia/gpus").glob("*/information") for m in [re.search(r"Model:\s*(.+)", f.read_text())] if m]
    except (OSError, subprocess.SubprocessError):
        pass
    for maker in (r"nvidia", r"\bamd\b|radeon", r"intel|apple"):
        for n in names:
            if re.search(maker, n, re.I):
                return re.sub(r"\((?:R|TM)\)", "", n).strip()
    return ""


def installs(tools, system=sys.platform):
    """the commands that install programs (python, ffmpeg, node) on this system"""
    if system == "win32":
        return [f"winget install -e --id {dict(python='Python.Python.3.12', ffmpeg='Gyan.FFmpeg', node='OpenJS.NodeJS.LTS')[t]}" for t in tools]
    if not tools:
        return []
    return ["brew install " + " ".join(tools) if system == "darwin" else "sudo apt install " + " ".join(dict(python="python3", node="nodejs npm").get(t, t) for t in tools)]


def look(folder="."):
    """{ready, card, memory, disk, missing: [(name, what it does)] without which nothing works, extras: the same for what would help, fix: the one command}"""
    import host
    import priority
    must, more, pip, tools, last = [], [], [], [], []
    if sys.version_info < (3, 10):
        must.append(("a newer Python (3.10 or later)", "runs all of this"))
        tools.append("python")
    if not (program("ffmpeg") and program("ffprobe")):
        must.append(("ffmpeg", "cuts and joins the video"))
        tools.append("ffmpeg")
    node = program("node")
    try:
        major = int(re.match(r"v(\d+)", subprocess.run([node, "--version"], capture_output=True, text=True, timeout=5, stdin=subprocess.DEVNULL).stdout)[1]) if node else 0
    except (OSError, subprocess.SubprocessError, TypeError):
        major = 0
    if major < 22 or not program("npx"):
        must.append(("a newer Node.js" if major else "Node.js", "draws the animations"))
        tools.append("node")
    if tools[-1:] == ["node"] or not hyperframes_here():
        must.append(("HyperFrames", "turns the animations into video"))
        last.append(GET_HF)
    if any(not there(m) for m, _, need in PACKAGES if need) or not there("yt_dlp") or not (there("rapidocr_onnxruntime") or there("rapidocr")):
        must.append(("some Python packages", "measure pictures and sound"))
        pip.append(f"-r {quoted(SCRIPTS / 'requirements.txt')}")
    if not there("faster_whisper"):
        more.append(("faster-whisper", "finds the moment of every spoken word"))
        pip.append('faster-whisper "av<17"')
    if not (there("playwright") and (there("pymupdf") or there("fitz"))):
        more.append(("playwright and pymupdf", "take pictures of web pages and documents"))
        pip.append("playwright pymupdf")
        last.insert(0, f"{python()} -m playwright install chromium")
    try:
        d = Path(folder).resolve()
        disk = shutil.disk_usage(next(x for x in (d, *d.parents) if x.exists())).free / 2 ** 30
    except (OSError, StopIteration):
        disk = None
    if host.READY:
        must, more, tools, pip, last = [], [], [], [], []
    return dict(ready=not must, card=graphics(), memory=priority.memory()[0] or None, disk=disk, missing=must, extras=more,
                fix="; ".join(installs(tools) + ([f"{python()} -m pip install {' '.join(pip)}"] if pip else []) + last))


def said(c):
    """the same for the user, in plain words"""
    names = lambda rows: ", ".join(f"{n} ({why})" for n, why in rows)
    have = [x for x in (c["card"], f"{c['memory']:.0f} GB of memory" if c["memory"] else "", f"{c['disk']:.0f} GB of free disk" if c["disk"] is not None else "") if x]
    out = [f"Your computer is {'ready' if c['ready'] else 'not quite ready yet'}" + (f": {', '.join(have)}." if have else ".")]
    if c["missing"]:
        out.append(f"Missing: {names(c['missing'])}. I install that first, unless you say no.")
    if c["extras"]:
        out.append(f"Also useful: {names(c['extras'])}. I add {'that' if len(c['extras']) == 1 else 'them'}{' too' if c['missing'] else ', unless you say no'}.")
    if c["memory"] and c["memory"] < 12:
        out.append("That is little memory: I do fewer things at once, so a video takes longer.")
    if c["disk"] is not None and c["disk"] < DISK:
        out.append("That is little free disk: a video needs a lot of room while it is made. Please free some space.")
    return " ".join(out)
