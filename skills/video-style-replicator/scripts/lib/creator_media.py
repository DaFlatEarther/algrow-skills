"""creator_media.py - files in and out for scripts/creator.py: what a clip is, its pictures one after the other (with alpha), the encoder of this computer,
a take brought to the film's rate. Windows, macOS, Linux. One thread a decoder, the encoder on the graphics card when there is one."""
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "threads;1")
import cv2
import numpy as np

NOWIN = 0x08000000 if os.name == "nt" else 0
THREADS = int(os.environ.get("CREATOR_THREADS", 2))         # somebody works on the computer: two threads, one encoder at a time
PHOTO = (".png", ".jpg", ".jpeg", ".webp")
cv2.setNumThreads(THREADS)
try:
    cv2.setLogLevel(0)
except Exception:  # noqa: BLE001
    pass


def sh(c, **k):
    return subprocess.run([shutil.which(c[0]) or c[0], *map(str, c[1:])], creationflags=NOWIN, stdin=subprocess.DEVNULL, **k)


def die(t):
    sys.exit("creator.py: " + t)


def rate(fps):
    """29.97 -> 30000/1001, 30 -> 30"""
    f = Fraction(fps).limit_denominator(1001)
    for n in (24000, 30000, 60000, 120000):
        if abs(float(fps) - n / 1001) < .006:
            f = Fraction(n, 1001)
    return f


def imread(f, how=cv2.IMREAD_COLOR):
    """also from a folder whose name has accents, which OpenCV cannot open on Windows"""
    g = cv2.imdecode(np.fromfile(str(f), np.uint8), how)
    if g is None:
        die(f"{f} is no picture")
    return g


def imwrite(f, g, *args):
    ok, b = cv2.imencode(Path(f).suffix, g, *args)
    b.tofile(str(f))
    return ok


# ---------------------------------------------------------------- what a file is
_P = {}


def probe(f, soft=False):
    f = str(f)
    if f in _P:
        return _P[f]
    if f.lower().endswith(PHOTO):                            # a photo is a clip that stands still
        g = imread(f, cv2.IMREAD_UNCHANGED)
        _P[f] = dict(w=g.shape[1], h=g.shape[0], fps=30., rfps=30., n=0, dur=1e5, pix="", alpha=g.ndim == 3 and g.shape[2] == 4 and bool((g[..., 3] < 250).any()), turn=0, hdr=False, codec="photo")
        return _P[f]
    r = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
            "stream=codec_name,width,height,avg_frame_rate,r_frame_rate,nb_frames,pix_fmt,color_transfer:stream_tags=alpha_mode,ALPHA_MODE:stream_side_data=rotation:format=duration", "-of", "json", f],
           stdout=subprocess.PIPE, **(dict(stderr=subprocess.DEVNULL) if soft else {}))
    d = json.loads(r.stdout or "{}")
    if not d.get("streams"):
        return None if soft else die(f"no picture in {f}")
    s = d["streams"][0]

    def q(v):
        a, b = (str(v).split("/") + ["1"])[:2]
        return float(a) / float(b) if float(b or 0) else 0.
    turn = next((int(x["rotation"]) for x in s.get("side_data_list") or [] if x.get("rotation")), 0)
    w, h, pix = int(s["width"]), int(s["height"]), s.get("pix_fmt", "")
    alpha = str((s.get("tags") or {}).get("alpha_mode") or (s.get("tags") or {}).get("ALPHA_MODE") or "") == "1" or pix.startswith(("yuva", "rgba", "bgra", "argb", "abgr", "gbrap", "ya", "pal8"))
    _P[f] = dict(w=h if turn % 180 else w, h=w if turn % 180 else h, fps=q(s["avg_frame_rate"]) or q(s["r_frame_rate"]), rfps=q(s["r_frame_rate"]), n=int(s.get("nb_frames") or 0),
                 dur=float(d["format"].get("duration", 0)), pix=pix, alpha=alpha, turn=turn, hdr=s.get("color_transfer") in ("arib-std-b67", "smpte2084"), codec=s.get("codec_name", ""))
    return _P[f]


def count(f):
    p = probe(f)
    return p["n"] or max(1, round(p["dur"] * (p["fps"] or 30)))


# ---------------------------------------------------------------- pictures in
class Reader:
    """the pictures of a file one after the other, from picture n0 on, as BGR; decoded inside this program (no ffmpeg beside the encoder)"""
    def __init__(s, f, n0=0, size=None):
        s.size, s.still = size, None
        if str(f).lower().endswith(PHOTO):
            s.still = imread(f)
            s.h, s.w = s.still.shape[:2]
            return
        s.v = cv2.VideoCapture(str(f), cv2.CAP_FFMPEG)
        if not s.v.isOpened():
            die(f"{f} cannot be opened")
        s.w, s.h = int(s.v.get(3)), int(s.v.get(4))
        if n0:
            s.v.set(cv2.CAP_PROP_POS_FRAMES, n0)

    def skip(s, k):
        for _ in range(0 if s.still is not None else k):
            s.v.grab()

    def read(s):
        ok, g = (True, s.still) if s.still is not None else s.v.read()
        if not ok:
            return None
        return g if not s.size or (g.shape[1], g.shape[0]) == s.size else cv2.resize(g, s.size, interpolation=cv2.INTER_AREA if s.size[0] < g.shape[1] else cv2.INTER_CUBIC)

    def close(s):
        if s.still is None:
            s.v.release()


def flat(f, work):
    """OpenCV drops the alpha of a clip: once, ffmpeg writes the colours with the alpha as a second picture under them, without loss"""
    g = Path(work) / f"alpha_{hashlib.md5(f'{f}{Path(f).stat().st_mtime}'.encode()).hexdigest()[:10]}.mkv"
    if not g.exists():
        c = probe(f)["codec"]
        r = sh(["ffmpeg", "-nostdin", "-y", "-v", "error", "-threads", "1", *(["-c:v", "libvpx-vp9" if c == "vp9" else "libvpx"] if c in ("vp9", "vp8") else []), "-i", f, "-an", "-filter_complex",
                "[0:v]format=rgba,split[a][b];[b]alphaextract,format=gray,format=bgr0[m];[a]format=bgr0[c];[c][m]vstack", "-c:v", "ffv1", "-level", "3", "-g", "1", "-threads", "1", "-f", "matroska", f"{g}.part"])
        if r.returncode:
            die(f"{f}: its alpha cannot be read")
        os.replace(f"{g}.part", g)
    return g


class Frames:
    """picture n of a clip, for any n; after the end the last one stays. alpha: 4 channels"""
    def __init__(s, f, work=None, alpha=False, size=None):
        s.f, s.alpha, s.size, s.R, s.n, s.g = f, alpha, size, None, -1, None
        s.photo = str(f).lower().endswith(PHOTO)
        if s.photo:
            g = imread(f, cv2.IMREAD_UNCHANGED)
            g = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR) if g.ndim == 2 else g
            g = np.uint8(g / 257) if g.dtype == np.uint16 else g
            s.g = (g if g.shape[2] == 4 else cv2.cvtColor(g, cv2.COLOR_BGR2BGRA)) if alpha else g[..., :3]
            s.g = np.ascontiguousarray(s.g if not size else cv2.resize(s.g, size, interpolation=cv2.INTER_AREA))
        elif alpha:
            s.f = flat(f, work)

    def get(s, n):
        n = max(0, n)
        if s.photo or n == s.n:
            return s.g
        if s.R is None or n < s.n or n > s.n + 90:
            s.R and s.R.close()
            s.R, s.n = Reader(s.f, n, None if s.alpha else s.size), n - 1
        if n > s.n + 1:
            s.R.skip(n - s.n - 1)
        g, s.n = s.R.read(), n
        if g is not None:
            if s.alpha:
                h = g.shape[0] // 2
                g = np.dstack([g[:h], g[h:, :, 1]])
            s.g = g
        elif s.g is None:                                    # asked for a moment after the end: its last picture
            for k in range(max(0, count(s.f) - 1), -1, -1):
                R = Reader(s.f, k)
                g = R.read()
                R.close()
                if g is not None:
                    h = g.shape[0] // 2
                    s.g = np.dstack([g[:h], g[h:, :, 1]]) if s.alpha else g if not s.size else cv2.resize(g, s.size, interpolation=cv2.INTER_AREA)
                    break
                if k < count(s.f) - 12:
                    die(f"{s.f}: no picture can be read at its end")
        return s.g

    def close(s):
        s.R and s.R.close()
        s.R = None


# ---------------------------------------------------------------- pictures out
def encoders(fps):
    g = str(round(fps))
    return [("nvenc", ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "constqp", "-qp", "15", "-bf", "0", "-g", g]),
            ("videotoolbox", ["-c:v", "h264_videotoolbox", "-q:v", "82", "-bf", "0", "-g", g]),
            ("videotoolbox", ["-c:v", "h264_videotoolbox", "-b:v", "60M", "-bf", "0", "-g", g]),      # Intel Macs know no -q:v
            ("x264", ["-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-bf", "0", "-g", g, "-threads", str(THREADS)])]


def encoder(work, fps, want=None):
    """the first one that really works here. A job keeps the one it began with: pieces of two encoders cannot be joined without a new render"""
    f = Path(work) / "encoder.json"
    had = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    if had and want in (None, had["name"]) and had["fps"] == float(fps):
        return had["name"], had["args"]
    for name, args in encoders(fps):
        if want in (None, "auto", name) and not sh(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "color=s=640x360:r=30:d=0.2", "-threads", "1", *args, "-pix_fmt", "yuv420p", "-f", "null", "-"],
                                                  stderr=subprocess.DEVNULL).returncode:
            f.write_text(json.dumps(dict(name=name, args=args, fps=float(fps))), encoding="utf-8")
            return name, args
    die(f"no H.264 encoder works here (asked for: {want or 'auto'}): ffmpeg with libx264 is the least")


def tags(fps):
    r = rate(fps)
    return ["-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-video_track_timescale", str(r.numerator * 512 if r.denominator == 1 else r.numerator)]


class Writer:
    def __init__(s, f, size, fps, enc):
        s.f, s.enc = Path(f), enc
        s.tmp = s.f.with_suffix(".part.mp4")
        s.p = subprocess.Popen([shutil.which("ffmpeg") or "ffmpeg", "-nostdin", "-y", "-v", "error", "-threads", "1", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{size[0]}x{size[1]}", "-r", str(rate(fps)), "-i", "-",
                                "-filter_threads", "1", "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p", *enc[1], *tags(fps), str(s.tmp)],
                               stdin=subprocess.PIPE, creationflags=NOWIN)

    def write(s, a):
        try:
            s.p.stdin.write(a.tobytes())
        except OSError:
            s.p.wait()
            die(f"the encoder {s.enc[0]} stopped. The same command again goes on; --encoder x264 makes all shots on the processor")

    def close(s):
        s.p.stdin.close()
        if s.p.wait():
            die(f"the encoder {s.enc[0]} could not write {s.f}. The same command again goes on; --encoder x264 makes all shots on the processor")
        os.replace(s.tmp, s.f)


# ---------------------------------------------------------------- the take
SOUND = ["-af", "aresample=async=1:first_pts=0"]             # a phone starts the sound a little after the picture: both count from the same zero


def conform(f, work, fps, enc):
    """a take of another or an uneven rate, turned, 10 bit or HDR: one clean copy at the film's rate"""
    f = Path(f)
    if not f.exists():
        die(f"no source {f}")
    p = probe(f)
    if abs(p["fps"] - fps) < .02 and abs(p["rfps"] - fps) < .02 and p["h"] <= 2160 and "10" not in p["pix"] and not p["turn"] and not p["hdr"]:
        return f
    g = Path(work) / f"take_{hashlib.md5(f'{f}{f.stat().st_size}{float(fps)}'.encode()).hexdigest()[:8]}.mov"
    if not g.exists():
        vf = [f"fps={rate(fps)}:start_time=0"]
        if p["hdr"]:
            if b" zscale " in sh(["ffmpeg", "-hide_banner", "-filters"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout:
                vf.append("zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:desat=0,zscale=t=bt709:m=bt709:r=tv")
            else:
                print("   the take is HDR and this ffmpeg cannot turn it into normal colours (zscale is missing): it will look pale", flush=True)
        print(f"the take has {p['fps']:.2f} pictures a second{', HDR' if p['hdr'] else ''}{', turned' if p['turn'] else ''}: a clean copy at {float(fps):.2f} is made once", flush=True)
        if sh(["ffmpeg", "-nostdin", "-y", "-v", "error", "-threads", "1", "-i", f, "-map", "0:v:0", "-map", "0:a:0?", "-filter_threads", "1", "-vf", ",".join([*vf, "format=yuv420p"]), *enc[1], *tags(fps), *SOUND,
               "-c:a", "pcm_s16le", "-f", "mov", f"{g}.part"]).returncode:
            die("ffmpeg could not read the take")
        os.replace(f"{g}.part", g)
    return g


def silent(f):
    return not sh(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", f], stdout=subprocess.PIPE).stdout.strip()


def sound(f, sr, ch=1):
    """the voice as numbers from -1 to 1"""
    if silent(f):
        die(f"{f} has no sound")
    r = sh(["ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-i", f, "-vn", *SOUND, "-ac", ch, "-ar", sr, "-f", "f32le", "-"], stdout=subprocess.PIPE).stdout
    if not r:
        die(f"the sound of {f} cannot be read")
    x = np.frombuffer(r, np.float32)
    return x if ch == 1 else x.reshape(-1, ch)


def db(x):
    return 20 * math.log10(float(np.abs(x).max()) + 1e-9) if len(x) else -180.
