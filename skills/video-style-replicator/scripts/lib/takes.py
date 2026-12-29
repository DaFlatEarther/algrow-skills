"""takes.py - which seconds of a passage can be cut out as ONE clean take, and is the cut clip really a clip? (helper of moments.py)

It stands on clean_window.py (cuts, black frames, slow changes) and clean_check.py (logos, text, slides), and adds what a search over
many lines needs: one scan of a passage answers for every start in it, dissolves of 0.3 to 1.5 s are seen, a photo shown by a video is
named, and the text reader stays on two processor threads instead of all of them. Change those two files, not this one, for a new rule."""
import json
import subprocess
import threading

import numpy as np

import clean_check
import clean_window as cw

FPS = 16                                        # grey frames a second: enough to see a dissolve, and clean_window's test at every offset. One decode for
cw.DRIFT_FPS, cw._CACHE = FPS, cw._CACHE / "takes"      # both, in this process only, with its own cache
MIX_S, MIX_FLAT, MIX_SAME = (0.4, 0.7, 1.0, 1.4), 0.5, 0.93     # 268 clips tried, the 34 marked ones looked at: dissolves lost 0.6 to 1.1 of the detail a mix loses, most camera moves under 0.4
AFTER_CUT = 0.1
STILL = .25                                     # mean change of a pixel over the clip: a photo shown by a video has 0.0, the quietest tripod shot is far above
_L = threading.Lock()


def grey(path, t0, dur, fps):
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{t0:.3f}", *(["-t", f"{dur:.3f}"] if dur else []), "-i", str(path), "-an",
                        "-vf", f"fps={fps},scale=64:36:flags=area,format=gray", "-f", "rawvideo", "-"], capture_output=True)
    n = len(p.stdout) // 2304
    return np.frombuffer(p.stdout[:n * 2304], np.uint8).reshape(n, 2304)


def mixes(fr, fps, t0):
    """the frames of a dissolve (film s). Between the moments A and B, each frame is A + a (B - A) with a going up steadily, and its detail
    (differences between neighbour pixels) falls as it does in that mix. A change of light has the same details in A and B: it is not one."""
    out = set()
    for c in range(0, len(fr), 960):            # a minute at a time: a long film would not fit in memory
        F = fr[c:c + 960 + int(max(MIX_S) * fps) + 1].astype(np.float32)
        n, X = len(F), F.reshape(-1, 36, 64)
        H = np.concatenate([np.diff(X, axis=1)[:, :, 1:].reshape(n, -1), np.diff(X, axis=2)[:, 1:].reshape(n, -1)], 1)
        e, Z = (H * H).mean(1), F - F.mean(1, keepdims=True)
        Z /= np.linalg.norm(Z, axis=1, keepdims=True) + 1e-6
        for s in MIX_S:
            k = int(s * fps + .5)
            if n <= k or k < 4:
                continue
            A, D, ea, eb, ab = F[:-k], F[k:] - F[:-k], e[:-k], e[k:], (H[:-k] * H[k:]).mean(1)
            d, dd = np.abs(D).mean(1), (D * D).sum(1) + 1e-6
            alike = (Z[:-k] * Z[k:]).sum(1)     # the more A and B look alike, the closer to a mix a slow move gets
            ok, al, flat = (d > 6) & (ab < MIX_SAME * np.sqrt(ea * eb)), [], []
            for j in (k // 3, k // 2, k - k // 3):
                m = F[j:n - k + j] - A
                a = (m * D).sum(1) / dd
                ok &= np.abs(m - a[:, None] * D).mean(1) < np.minimum(.42, .18 + .35 * (1 - alike)) * d
                lin, mix = (1 - a) * ea + a * eb, (1 - a) ** 2 * ea + a ** 2 * eb + 2 * a * (1 - a) * ab
                al.append(a)
                flat.append((lin - e[j:n - k + j]) / np.maximum(lin - mix, .02 * lin + 1e-3))
            ok &= (al[0] > .08) & (al[0] < .6) & (al[1] - al[0] > .07) & (al[2] - al[1] > .07) & (al[2] < .95) & (np.median(flat, 0) > np.where(alike > .9, .7, MIX_FLAT))
            for i in np.nonzero(ok)[0]:
                a = (F[i:i + k + 1] - F[i]) @ D[i] / dd[i]
                out.update(c + i + int(j) for j in np.nonzero((a > .03) & (a < .97))[0])
    return [round(t0 + i / fps, 3) for i in sorted(out)]


def bad_and_end(path, t0=0.0, dur=None):
    """(every second of [t0, t0 + dur] that must not be seen, where the last frame ends); (.., None) when nothing could be read"""
    t0 = max(0.0, float(t0))
    kept = cw._CACHE / f"{cw._key(str(path), t0, dur)}.takes.json"
    try:
        return tuple(json.loads(kept.read_text()))
    except (OSError, ValueError):
        pass
    sc, h = cw.scan(path, t0, dur)
    fr = cw._FRAMES.pop((str(path), round(t0, 3)), None)      # 37 KB a second: not kept in memory
    if not sc:
        return [], None
    cuts = cw.bad_from_scores(sc)
    drift = [d for d in cw.drift_from_hist(h, t0, fr) if not any(abs(d - c) <= cw.DRIFT_MERGE for c in cuts)]
    end = sc[-1][0] + (float(np.median(np.diff([r[0] for r in sc]))) if len(sc) > 2 else 0.0)
    bad = sorted({float(x) for x in cuts + drift} | set(mixes(fr, FPS, t0) if fr is not None else ()))
    try:
        kept.write_text(json.dumps([bad, end]))
    except OSError:
        pass
    return bad, end


def stretches(bad, lo, hi, need, tol=cw.TOL):
    """the stretches [start, end] of [lo, hi] without a cut that can hold a take of `need` s"""
    out, a = [], lo
    for x, y in cw.events(bad):
        b = min(hi, x - tol - .001)
        if b - a >= need:
            out.append((a, b))
        a = max(a, y + AFTER_CUT)
    if hi - a >= need:
        out.append((a, hi))
    return out


def calm():
    """the text reader opened once, with two threads that sleep when idle: as the package opens it every check takes all cores. Same models,
    same answers; any surprise in the package leaves the reader as it came"""
    with _L:
        if clean_check._OCR is not None:
            return
        try:
            from ocr_compat import RapidOCR
            eng = RapidOCR()
        except Exception:                       # noqa: BLE001 (not installed: clean_check says so itself)
            return
        try:
            import onnxruntime as ort
            seen, todo = set(), [eng] + [c.cell_contents for c in getattr(eng, "__closure__", None) or ()]
            while todo and len(seen) < 400:
                o = todo.pop()
                if id(o) in seen:
                    continue
                seen.add(id(o))
                for k, v in list(getattr(o, "__dict__", {}).items()):
                    p = getattr(v, "_model_path", None)
                    if isinstance(v, ort.InferenceSession) and p:
                        so = ort.SessionOptions()
                        so.log_severity_level, so.intra_op_num_threads = 4, 2
                        so.add_session_config_entry("session.intra_op.allow_spinning", "0")
                        setattr(o, k, ort.InferenceSession(p, so, providers=["CPUExecutionProvider"]))
                    elif hasattr(v, "__dict__") and not isinstance(v, type) and type(v).__module__.split(".")[0] not in ("onnxruntime", "logging", "numpy", "cv2"):
                        todo.append(v)
        except Exception:                       # noqa: BLE001
            pass
        clean_check._OCR = eng


def check(path):
    """clean_check of the written clip, plus "still picture" for a photo that a video only shows"""
    calm()
    r = clean_check.check(path)
    g = grey(path, 0, None, 4)
    if len(g) > 3 and float(g.astype(np.float32).std(0).mean()) < STILL:
        r["flags"] = r.get("flags", []) + ["still picture"]
    return r
