#!/usr/bin/env python3
"""
normalize_clips.py - every footage clip made safe for a frame-exact render, BEFORE the build (gate rows 1, 4, 11, 12).

    python normalize_clips.py CLIP_OR_DIR [...] --out DIR [--fps 30] [--size 1920x1080] [--interp mci|blend]
                              [--speeds speeds.json] [--check-only] [--keep-audio] [--threads 4] [--force]
                              [--recursive] [--jobs N] [--skip-crop _rf]
    python normalize_clips.py PROJECT/assets/footage --in-place --recursive [--jobs 8]
                              (on the render host, right before a part renders: only the clips that need a fix are
                              re-encoded, under the same name and length; reframed "_rf" clips get no bar crop)

Per clip, in this order (each step only when needed; the report says which ran):
  1. probe        codec, fps, size, pixel format, colour tags, HDR transfer
  2. stutter      per-frame differences (64x36 grey): the share of near-duplicate frames while the picture moves, and a
                  REGULAR duplicate pattern (every 5th frame: a 24 fps source in a 30 fps file; every 6th: 25 fps).
                  dup share >= 30 % with an estimated real frame rate < 15 fps (a slowed or low-fps re-upload): DROP.
                  Otherwise a duplicate pattern is conformed (step 5).
  3. HDR -> SDR   PQ / HLG sources tone-mapped to BT.709 (zscale + tonemap=hable). An HDR clip in a part switches the
                  whole part to 10-bit and breaks the stream-copy join (green frames). No zscale in this ffmpeg: DROP.
  4. bars         cropdetect + both opposite bands flat and dark on most sampled frames (night and space shots are not
                  bars): the letterbox / pillarbox is cropped away when the picture is < 94 % of the frame.
  5. fps conform  to the film's rate: duplicates removed first (mpdecimate), then motion-interpolated (minterpolate mci) or
                  blended (framerate) up to the rate ONLY when the real rate is lower; a higher rate is dropped to it.
                  An interpolated clip gets a warp-check strip (DIR/_warp/<clip>.jpg): look at it, warping = replace.
  6. speed        --speeds {"clip.mp4": 0.85}: a slow-down; below 0.8x it is blended (0.45-0.8x) or interpolated
                  (< 0.45x), never plain repeated frames.
  7. cover scale  scaled UP to cover the frame (>= WxH, then centre-cropped to it); an upscale is reported (camera moves
                  on that clip <= 1.05x). A portrait clip (aspect < 1.3 after the bar crop) is not cover-cropped: reported
                  for a print / blurred-band treatment.
  8. encode       H.264 yuv420p, BT.709 tags (primaries, transfer, matrix, tv range), CLOSED GOP with a FIXED keyframe
                  interval (-g fps -keyint_min fps -sc_threshold 0): the renderer seeks frame-exactly only with dense
                  keyframes. No audio unless --keep-audio.
Writes DIR/<clip>.mp4 and DIR/normalize_report.json (per clip: actions, warnings, verdict ok / conformed / dropped).
--check-only runs steps 1-4 without encoding (a quick candidate filter). Skips a clip whose output is newer than its
source (--force redoes it). Exit 1 when any clip is dropped.

Safe on a bare render host: ffmpeg + numpy, CPU only, at below-normal priority (shared setting, VSR_PRIORITY). interpolation (mci) is slow
on the CPU (about 1-3 frames a second at 1080p): run it on the render host, or --interp blend for speed.

Download preference (fewer clips to fix here): H.264, <= 1080p, <= 30 fps, SDR. With yt-dlp:
  -f "bv*[vcodec^=avc1][height<=1080][fps<=30]/bv*[height<=1080][fps<=30]/bv*[height<=1080]/b" -S "vcodec:h264,res:1080,fps:30"
"""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))   # helper modules live in scripts/lib
try:                              # the script also runs alone on a bare render host (no scripts/lib next to it)
    import frontdoor  # noqa: E402  (shared CPU priority)
    if __name__ == "__main__":
        frontdoor.start("normalize_clips.py")
except ImportError:
    frontdoor = None
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

BELOW_NORMAL = 0x00004000
DUP_SLOWED = 0.30                 # >= this share of near-duplicate frames while moving: slowed / low-fps footage
MIN_REAL_FPS = 15.0               # under this real rate a conform cannot save it: drop
MOVING = 0.6                      # median 64x36 frame difference under this: too still to judge
BAR_AREA = 0.94                   # crop bars only when the real picture is under this share of the frame
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}
# stems shared by two inputs (source.py stock names its files <provider>_<n>.mp4 in EVERY line's folder): those clips
# are written as <folder>_<stem>.mp4, so s005/mixkit_1.mp4 and s006/mixkit_1.mp4 no longer overwrite each other.
# hf_build.py --clips looks for <folder>_<stem>.mp4 first.
DUP_STEMS = set()


def out_stem(src):
    return f"{src.parent.name}_{src.stem}" if src.stem in DUP_STEMS else src.stem
try:                              # the skill's shared priority helper (scripts/lib); alone on a bare host: nice
    from priority import apply as lower_self, run as run_low
except Exception:  # noqa: BLE001
    run_low = None


def _kw():
    if os.name == "nt":
        return {"creationflags": BELOW_NORMAL}
    return {"preexec_fn": lambda: os.nice(10)}


def sh(cmd, **kw):
    if run_low is not None:                                    # below normal, efficiency-mode throttling off
        return run_low(cmd, **kw)
    return subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, **_kw(), **kw)


def has_filter(name):
    out = sh(["ffmpeg", "-nostdin", "-hide_banner", "-filters"], text=True).stdout
    return bool(re.search(rf"^\s*\S+\s+{re.escape(name)}\s", out, re.M))


# --------------------------------------------------------------------------------------------------- 1. probe
def probe(path):
    out = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
              "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,pix_fmt,color_transfer,color_primaries,"
              "color_space,nb_frames:stream_side_data=rotation:format=duration", "-of", "json", str(path)], text=True).stdout
    j = json.loads(out or "{}")
    s = (j.get("streams") or [{}])[0]
    def rate(x):
        try:
            a, b = str(x).split("/")
            return float(a) / float(b) if float(b) else 0.0
        except ValueError:
            return 0.0
    return {"codec": s.get("codec_name"), "w": int(s.get("width") or 0), "h": int(s.get("height") or 0),
            "fps": rate(s.get("r_frame_rate")), "avg_fps": rate(s.get("avg_frame_rate")), "pix_fmt": s.get("pix_fmt"),
            "transfer": s.get("color_transfer"), "primaries": s.get("color_primaries"), "matrix": s.get("color_space"),
            "dur": float((j.get("format") or {}).get("duration") or 0)}


def is_hdr(p):
    return p.get("transfer") in ("smpte2084", "arib-std-b67") or "10" in str(p.get("pix_fmt")) and p.get("primaries") == "bt2020"


# ------------------------------------------------------------------------------------------------- 2. stutter
def frame_diffs(path, start=0.0, dur=None):
    """mean absolute difference (0-255) between consecutive frames, 64x36 grey, every frame"""
    win = (["-ss", f"{start:.3f}"] if start else []) + (["-t", f"{dur:.3f}"] if dur else [])
    raw = sh(["ffmpeg", "-nostdin", "-v", "error", *win, "-i", str(path), "-an", "-vf", "scale=64:36:flags=area,format=gray",
              "-f", "rawvideo", "-"]).stdout
    n = len(raw) // 2304
    if n < 3:
        return np.zeros(0, np.float32)
    a = np.frombuffer(raw[: n * 2304], np.uint8).reshape(n, 2304).astype(np.float32)
    return np.abs(np.diff(a, axis=0)).mean(axis=1)


def dup_profile(d, fps, relative=False):
    """per-frame differences -> {"moving", "dup_share", "period", "regular", "real_fps", "verdict"}.
    verdict: "ok" | "still" (too little motion to judge) | "judder" (a regular duplicate pattern: a 24/25 fps source in
    a 30 fps file) | "slowed" (>= 30 % duplicates: slowed / low-fps re-upload).
    relative=True (a rendered film, where a camera move rescales the repeated frame): a duplicate is a frame whose
    difference is < 0.45x the median of its 6 neighbours while they move."""
    d = np.asarray(d, np.float32)
    if len(d) < 10:
        return {"moving": False, "dup_share": 0.0, "period": None, "regular": False, "real_fps": fps, "verdict": "still"}
    med = float(np.median(d))
    if relative:
        pad = np.pad(d, 3, mode="edge")
        loc = np.array([np.median(np.r_[pad[i:i + 3], pad[i + 4:i + 7]]) for i in range(len(d))])
        live = loc >= MOVING
        dup = live & (d < 0.45 * loc)
        n_eff = int(live.sum())
        moving = n_eff >= 0.6 * len(d)
    else:
        moving = med >= MOVING
        thr = min(0.25, 0.2 * med) if moving else 0.0
        dup = d < thr
        n_eff = len(d)
    share = float(dup.sum() / max(1, n_eff))
    idx = np.nonzero(dup)[0]
    period, regular = None, False
    if moving and len(idx) >= 4:
        best = 0.0
        for p in (2, 3, 4, 5, 6):
            conc = np.bincount(idx % p, minlength=p).max() / len(idx)
            expected = n_eff / p
            # one residue holds most duplicates AND nearly every period has one: a conform pattern, not chance
            if conc >= 0.7 and len(idx) >= 0.6 * expected and conc > best:
                best, period = conc, p
        regular = period is not None
    real = fps * (1.0 - share) if moving else fps
    if not moving:
        verdict = "still"
    elif share >= DUP_SLOWED:
        verdict = "slowed"
    elif regular or (share >= 0.08 and not relative):
        verdict = "judder"
    else:
        verdict = "ok"
    return {"moving": moving, "median_diff": round(med, 2), "dup_share": round(share, 3), "period": period,
            "regular": regular, "real_fps": round(real, 2), "verdict": verdict}


def confirm_dups(path, prof, secs=6.0):
    """An irregular near-duplicate share can be a near-still shot (frames alike at 64x36, different at full size).
    Re-count real duplicates with ffmpeg mpdecimate at full size; under half the near-duplicate share = not
    duplicated: verdict "ok". (Tested: 27 of 29 irregular hits agreed with mpdecimate; the 2 that did not were dark,
    slow shots with 2-4 % real duplicates.)"""
    def count(vf):
        r = sh(["ffmpeg", "-nostdin", "-hide_banner", "-t", f"{secs}", "-i", str(path), "-an", "-vf", vf, "-f", "framemd5", "-"],
               text=True, errors="replace").stdout
        return sum(1 for l in r.splitlines() if l and not l.startswith("#"))
    total = count("null")
    if not total:
        return prof
    real = 1.0 - count("mpdecimate") / total
    prof = dict(prof, mpdecimate_share=round(real, 3))
    if real < 0.5 * prof["dup_share"]:
        prof.update(verdict="ok", dup_share=round(real, 3), real_fps=prof["real_fps"])
    return prof


# ---------------------------------------------------------------------------------------------------- 4. bars
def _bands(g, loose=False):
    """rows / columns of flat dark band at each edge of a grey frame (h x w): (top, bottom, left, right).
    loose: a row >= 70 % near-black also counts - a trailer's letterbox often carries a channel bug or a hashtag in
    white text ("Roku Original ... #FREERAYSHAWN"); detect_bars only trusts it when the band is static (below)"""
    if loose:
        flat = lambda a: (a < 24).mean() >= 0.7 and np.median(a) < 20
    else:
        flat = lambda a: a.mean() < 20 and a.std() < 4
    def run(lines):
        n = 0
        for r in lines:
            if not flat(r):
                break
            n += 1
        return n
    return run(g), run(g[::-1]), run(g.T), run(g.T[::-1])


def detect_bars(path, p, samples=7):
    """-> crop dict {"w", "h", "x", "y", "share"} or None. Bars = both opposite bands flat and dark on >= 4 of 7 frames
    AND ffmpeg cropdetect agreeing on a picture < 94 % of the frame."""
    W, H = 192, 108
    d = p["dur"] or 1.0
    votes_tb = votes_lr = 0
    seen = []                                                   # (top, bot, left, right) of the frames that voted
    loose = []                                                  # text-tolerant bands (top, bot) per frame
    for k in range(samples):
        t = d * (k + 0.5) / samples
        raw = sh(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1", "-vf",
                  f"scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-"]).stdout
        if len(raw) < W * H:
            continue
        g = np.frombuffer(raw[: W * H], np.uint8).reshape(H, W).astype(np.float32)
        top, bot, left, right = _bands(g)
        seen.append((top, bot, left, right))
        lt, lb, _, _ = _bands(g, loose=True)
        loose.append((lt, lb, top, bot))
        if top >= 3 and bot >= 3 and abs(top - bot) <= 0.5 * max(top, bot) and top + bot < 0.8 * H:
            votes_tb += 1
        if left >= 4 and right >= 4 and abs(left - right) <= 0.5 * max(left, right) and left + right < 0.8 * W:
            votes_lr += 1
    if max(votes_tb, votes_lr) < 4:
        # letterbox with text in it: the SAME text-tolerant band height on every sampled frame (bars do not move,
        # a dark scene does), symmetric, >= 6 % of the height, and a strictly flat edge (>= 3 rows) at both ends
        if (len(loose) == samples and len({(a, b) for a, b, _, _ in loose}) == 1 and loose[0][0] >= 6
                and abs(loose[0][0] - loose[0][1]) <= 2 and all(st >= 3 and sb >= 3 for _, _, st, sb in loose)):
            sy = p["h"] / float(H)
            y0 = int(np.ceil(loose[0][0] * sy)) + 2
            y1 = p["h"] - int(np.ceil(loose[0][1] * sy)) - 2
            share = (y1 - y0) / float(p["h"])
            if 0.5 <= share < BAR_AREA:
                return {"w": p["w"] - p["w"] % 2, "h": (y1 - y0) - (y1 - y0) % 2, "x": 0, "y": y0,
                        "share": round(share, 3), "text_in_bars": True}
        return None
    o = sh(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-i", str(path), "-an", "-vf", "fps=2,cropdetect=limit=24:round=2:reset=0",
            "-f", "null", "-"], text=True, errors="replace").stderr
    m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", o)
    w, h, x, y = map(int, m[-1]) if m else (p["w"], p["h"], 0, 0)
    share = (w * h) / float(p["w"] * p["h"] or 1)
    if share >= BAR_AREA and seen:
        # cropdetect counts text in the bars as picture: crop to the bands measured above instead (+ 2 px)
        md = [float(np.median([s[i] for s in seen])) for i in range(4)]
        sy, sx = p["h"] / float(H), p["w"] / float(W)
        y0 = int(np.ceil(md[0] * sy)) + 2 if votes_tb >= 4 else 0
        y1 = p["h"] - (int(np.ceil(md[1] * sy)) + 2 if votes_tb >= 4 else 0)
        x0 = int(np.ceil(md[2] * sx)) + 2 if votes_lr >= 4 else 0
        x1 = p["w"] - (int(np.ceil(md[3] * sx)) + 2 if votes_lr >= 4 else 0)
        w, h, x, y = x1 - x0, y1 - y0, x0, y0
        share = (w * h) / float(p["w"] * p["h"] or 1)
    if share >= BAR_AREA or w < 0.3 * p["w"] or h < 0.3 * p["h"]:
        return None
    if votes_tb >= 4 and votes_lr >= 4 and share < 0.5:
        # dark on all four sides and under half the frame: a title or logo on black (a "punk'd" title card was cut
        # to 738x380 and blown up 2.6x), not a letterbox / pillarbox
        return None
    if votes_tb < 4:                                            # only crop the axis the band test confirmed
        h, y = p["h"], 0
    if votes_lr < 4:
        w, x = p["w"], 0
    return {"w": w - w % 2, "h": h - h % 2, "x": x, "y": y, "share": round(share, 3)}


# --------------------------------------------------------------------------------------------- 5. warp strip
def warp_strip(path, out_jpg, src_fps, fps, n=6):
    """frames around the largest motion of the interpolated clip, 3 in a row (before, interpolated, after) x n"""
    d = frame_diffs(path)
    if not len(d):
        return None
    step = max(1, int(round(fps / max(src_fps, 1.0))))
    order = np.argsort(-d)
    picks = []
    for i in order:
        if all(abs(int(i) - q) > 10 for q in picks):
            picks.append(int(i))
        if len(picks) == n:
            break
    sel = "+".join(f"between(n\\,{max(0, i - 1)}\\,{i + 1})" for i in sorted(picks))
    r = sh(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(path), "-vf",
            f"select='{sel}',scale=480:-2,tile=3x{len(picks)}", "-frames:v", "1", "-vsync", "vfr", str(out_jpg)])
    return str(out_jpg) if r.returncode == 0 else None


# ------------------------------------------------------------------------------------------------------- main
def plan_filters(p, prof, bars, fps, W, H, speed, interp, hdr_ok):
    vf, acts, warns = [], [], []
    if is_hdr(p):
        vf.append("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
                  "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
        acts.append(f"HDR ({p['transfer']}) tone-mapped to SDR BT.709")
    if bars:
        vf.append(f"crop={bars['w']}:{bars['h']}:{bars['x']}:{bars['y']}")
        acts.append(f"bars cropped ({bars['w']}x{bars['h']} of {p['w']}x{p['h']}, {bars['share']:.0%} of the frame)")
    src = p["fps"] or fps
    real = prof["real_fps"] if prof["verdict"] in ("judder", "slowed") else src
    mi = f"minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
    bl = f"framerate=fps={fps}:interp_start=0:interp_end=255:scene=100"
    if prof["verdict"] in ("judder", "slowed"):
        vf.append("mpdecimate")
        acts.append(f"duplicates removed (mpdecimate: {prof['dup_share']:.0%} dup frames"
                    f"{', every ' + str(prof['period']) + 'th frame' if prof['period'] else ''}, real ~{real:.1f} fps)")
    interpolated = False
    if speed and speed < 0.999:
        vf.append(f"setpts={1.0 / speed:.5f}*PTS")
        eff = real * speed
        if speed < 0.8 or eff < fps - 0.5:
            vf.append(mi if (speed < 0.45 or interp == "mci") else bl)
            interpolated = True
            acts.append(f"slowed to {speed:.2f}x with {'motion interpolation' if 'minterp' in vf[-1] else 'frame blending'}")
        else:
            acts.append(f"slowed to {speed:.2f}x (>= 0.8x)")
    elif real < fps - 0.5:
        vf.append(mi if interp == "mci" else bl)
        interpolated = True
        acts.append(f"{real:.2f} -> {fps:g} fps by {'motion interpolation' if interp == 'mci' else 'frame blending'}")
    elif src > fps + 0.5 or abs(p["avg_fps"] - src) > 0.5:
        acts.append(f"{src:.2f} -> {fps:g} fps (frames dropped)")
    vf.append(f"fps={fps}")
    cw, ch = (bars["w"], bars["h"]) if bars else (p["w"], p["h"])
    if cw and ch and cw / ch < 1.3:
        warns.append(f"portrait / square picture ({cw}x{ch}): not cover-cropped - use a print or blurred-band treatment")
        vf.append(f"scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos:out_color_matrix=bt709:out_range=tv,"
                  f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2")
    else:
        if cw and ch and max(W / cw, H / ch) > 1.01:
            warns.append(f"upscaled from {cw}x{ch}: camera moves on this clip <= 1.05x")
        vf.append(f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos:out_color_matrix=bt709:out_range=tv,"
                  f"crop={W}:{H}")
    vf.append("setsar=1,format=yuv420p")
    if not hdr_ok and is_hdr(p):
        return None, acts, warns + ["HDR source and this ffmpeg has no zscale: cannot tone-map"], interpolated
    return ",".join(vf), acts, warns, interpolated


def collect(paths, recursive=False):
    out = []
    for x in paths:
        q = Path(x)
        if q.is_dir():
            it = q.rglob("*") if recursive else q.iterdir()
            out += sorted(f for f in it if f.is_file() and f.suffix.lower() in VIDEO_EXT and "__norm" not in f.stem)
        elif q.suffix.lower() in VIDEO_EXT:
            out.append(q)
    return out


def process(src, a, W, H, fps, g, out, speeds, hdr_ok, old):
    """one clip -> (report record, dropped?, printed line)"""
    t0 = time.time()
    p = probe(src)
    rec = {"source": str(src), "probe": p, "actions": [], "warnings": []}
    if not p["w"]:
        rec.update(verdict="dropped", reason="no readable video stream")
        return rec, True, f"DROP  {src.name}: unreadable"
    prof = dup_profile(frame_diffs(src), p["fps"] or fps)
    if prof["verdict"] in ("judder", "slowed") and not prof["regular"]:
        prof = confirm_dups(src, prof)
    rec["stutter"] = prof
    if prof["verdict"] == "slowed" and prof["real_fps"] < MIN_REAL_FPS:
        rec.update(verdict="dropped", reason=f"slowed / low-fps footage: {prof['dup_share']:.0%} duplicate frames, "
                                             f"real ~{prof['real_fps']:.1f} fps (plays choppy)")
        return rec, True, f"DROP  {src.name}: {rec['reason']}"
    skip_crop = any(k and k in src.stem for k in (a.skip_crop or "").split(","))
    bars = None if skip_crop else detect_bars(src, p)
    rec["bars"] = bars
    vf, acts, warns, interp = plan_filters(p, prof, bars, fps, W, H, speeds.get(src.name), a.interp, hdr_ok)
    rec["actions"], rec["warnings"] = acts, warns
    if vf is None:
        rec.update(verdict="dropped", reason=warns[-1])
        return rec, True, f"DROP  {src.name}: {warns[-1]}"
    rec["filters"] = vf
    dest = src.with_name(src.stem + ".__norm.mp4") if a.in_place else out / (out_stem(src) + ".mp4")
    if a.check_only:
        rec["verdict"] = "would conform" if acts else "ok"
    elif a.in_place and not acts:
        rec["verdict"] = "ok (untouched)"                      # in place: only clips that need a fix are re-encoded
    elif not a.in_place and dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime and not a.force:
        rec["verdict"] = old.get(src.name, {}).get("verdict", "ok (up to date)")
    else:
        if a.in_place:                                         # same length as before (a conform can lose a frame)
            vf = vf.replace(",setsar=1,format=yuv420p", ",tpad=stop_mode=clone:stop_duration=0.2,setsar=1,format=yuv420p")
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src), "-vf", vf, "-c:v", "libx264", "-preset", "medium",
               "-crf", str(a.crf), "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-colorspace", "bt709", "-color_range", "tv", "-g", str(g), "-keyint_min", str(g), "-sc_threshold", "0",
               "-x264-params", "open-gop=0", "-threads", str(a.threads), "-movflags", "+faststart"]
        if a.in_place and p["dur"]:
            cmd += ["-t", f"{p['dur']:.3f}"]
        cmd += (["-c:a", "aac", "-b:a", "192k"] if a.keep_audio else ["-an"]) + [str(dest)]
        r = sh(cmd, text=True, errors="replace")
        if r.returncode:
            rec.update(verdict="dropped", reason="ffmpeg failed: " + r.stderr.strip()[-300:])
            if a.in_place and dest.exists():
                dest.unlink()
            return rec, True, f"DROP  {src.name}: ffmpeg failed"
        if a.in_place:
            os.replace(dest, src)
            dest = src
        rec["output"] = str(dest)
        rec["verdict"] = "conformed" if acts else "ok"
        if interp:
            wd = (src.parent if a.in_place else out) / "_warp"
            wd.mkdir(exist_ok=True)
            rec["warp_strip"] = warp_strip(dest, wd / (src.stem + ".jpg"), prof["real_fps"], fps)
            warns.append("interpolated: look at the warp strip; warping or ghosting = replace the clip")
        after = dup_profile(frame_diffs(dest), fps)
        rec["stutter_after"] = after
        if after["verdict"] in ("judder", "slowed"):
            warns.append(f"still {after['dup_share']:.0%} duplicate frames after the conform: replace the clip")
    rec["seconds"] = round(time.time() - t0, 1)
    st = prof["verdict"] + (f"/{prof['period']}" if prof["period"] else "")
    line = (f"{rec['verdict']:14s} {src.name}  {p['w']}x{p['h']} {p['fps']:.2f}fps  stutter {st} dup {prof['dup_share']:.0%}"
            f"  {'; '.join(acts) or '-'}{'  WARN: ' + '; '.join(warns) if warns else ''}")
    return rec, False, line


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--out", help="output folder (required unless --in-place)")
    ap.add_argument("--in-place", action="store_true",
                    help="fix flagged clips where they are (same name, same length); clean clips are left untouched")
    ap.add_argument("--recursive", action="store_true", help="look for clips in sub-folders too")
    ap.add_argument("--skip-crop", default="_rf", help="comma list: clips whose name contains one get no bar crop "
                                                       "(reframed clips have blurred sides by design)")
    ap.add_argument("--jobs", type=int, default=1, help="clips processed at the same time")
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--interp", choices=("mci", "blend"), default="mci")
    ap.add_argument("--speeds", help="JSON file or inline JSON {clip name: speed factor < 1 for a slow-down}")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--keep-audio", action="store_true")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if not a.out and not a.in_place:
        ap.error("give --out DIR, or --in-place")
    if run_low is not None:
        lower_self()                                           # shared level (VSR_PRIORITY, default below normal)
    elif os.name != "nt":
        try:
            os.nice(10)
        except OSError:
            pass
    else:
        try:
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), BELOW_NORMAL)
        except Exception:  # noqa: BLE001
            pass
    W, H = (int(v) for v in a.size.lower().split("x"))
    fps = a.fps
    g = int(round(fps))
    srcs = collect(a.inputs, a.recursive)
    if not a.in_place:
        from collections import Counter
        DUP_STEMS.update(k for k, n in Counter(f.stem for f in srcs).items() if n > 1)
    out = Path(a.out) if a.out else (srcs[0].parent if srcs else Path("."))
    out.mkdir(parents=True, exist_ok=True)
    speeds = {}
    if a.speeds:                                                # a JSON file, or the JSON itself
        speeds = json.loads(a.speeds if a.speeds.lstrip().startswith("{") else Path(a.speeds).read_text(encoding="utf-8"))
    hdr_ok = has_filter("zscale")
    rep_path = out / "normalize_report.json"
    report = json.loads(rep_path.read_text(encoding="utf-8")) if rep_path.exists() else {}
    old = dict(report)
    dropped = 0
    if a.jobs > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(a.jobs) as ex:
            results = list(ex.map(lambda f: (f, process(f, a, W, H, fps, g, out, speeds, hdr_ok, old)), srcs))
    else:
        results = []
        for f in srcs:
            results.append((f, process(f, a, W, H, fps, g, out, speeds, hdr_ok, old)))
            print(results[-1][1][2], flush=True)
    for f, (rec, drop, line) in results:
        report[out_stem(f) + f.suffix if not a.in_place else f.name] = rec
        dropped += drop
        if a.jobs > 1:
            print(line, flush=True)
    rep_path.write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"{len(report)} clips in the report, {dropped} dropped -> {rep_path}")
    sys.exit(1 if dropped else 0)


if __name__ == "__main__":
    main()
