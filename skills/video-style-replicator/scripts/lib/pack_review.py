"""Observable failure checks for pack jobs. Visual judgement still belongs to the reviewer."""
import json
import re
import subprocess
from pathlib import Path


def scaffold(name, html):
    # Repeated empty gradient thumbnails with skeleton text. A gradient alone is legitimate.
    tiles = re.findall(r'<div\b[^>]*linear-gradient\([^>]+>\s*</div>', html, re.I)
    empty = re.findall(r'<div\b[^>]*class=["\x27]([^"\x27]+)["\x27]\s*>\s*</div>', html, re.I)
    if len(tiles) >= 4 and len(empty) >= len(tiles) and not re.search(
            r'<(?:img|video|canvas|svg:image)\b|url\(|backgroundImage|drawImage', html, re.I):
        return [f"{name}: repeated empty gradient tiles and blank rows. Populate the grid with real thumbnails and labels"]
    return []


def audio(path):
    try:
        result = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0",
                                 "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
                                capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
        return result.returncode == 0 and "audio" in result.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False


def moment(style, name, base=None):
    """(reference video, from, to) of a device, as its proof recorded it (proof/<ID>/diff.json), or None"""
    try:
        ref = json.loads((Path(style) / "proof" / name / "diff.json").read_text(encoding="utf-8"))["reference"]
        a, b = float(ref["from"]), float(ref["to"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    p = Path(str(ref["path"]).replace("\\", "/"))
    for root in [Path(), *Path(style).resolve().parents[:3], *([Path(base), *Path(base).resolve().parents[:2]] if base else [])]:
        if (root / p).is_file():
            return root / p, a, b
    return None


def reference_frames(style, reap, ids, base=None, fps=15):
    """the frames `fidelity` compares with: reap/style/zoom/<ID>/frame_*.jpg, cut from the moment the proof was scored on. Nobody has to
    make them by hand; a folder that has three frames or more is left alone. -> ids written"""
    made = []
    for name in ids:
        out = Path(reap) / "style" / "zoom" / name
        if len(list(out.glob("frame_*.jpg"))) >= 3:
            continue
        m = moment(style, name, base)
        if not m:
            continue
        out.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-threads", "2", "-ss", f"{m[1]:.3f}", "-t", f"{max(.3, m[2] - m[1]):.3f}", "-i", str(m[0]), "-an",
                        "-vf", f"fps={fps},scale=960:-2", "-q:v", "3", str(out / "frame_%03d.jpg")], stdin=subprocess.DEVNULL)
        made.append(name)
    return made
