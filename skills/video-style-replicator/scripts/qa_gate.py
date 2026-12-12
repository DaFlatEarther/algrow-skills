#!/usr/bin/env python3
"""
qa_gate.py - the ONE post-render command of the delivery gate (references/editing-qa.md).

    python qa_gate.py FINAL.mp4 --project DIR [--timeline TIMELINE.json] [--out DIR]
                      [--designed designed.json] [--skip frame_scan,audio] [--jobs 4]
                      [--vignette-free PRE_LOOK.mp4] [--voice VO.wav --music MUSIC_DUCKED.wav]

It runs every automatic check of the RENDERED film, at low priority (BELOW_NORMAL on Windows, nice 10 elsewhere),
CPU only: ffmpeg + numpy, no browser, no GPU. The existing scanners are called as they are, never copied:

  render_scan.py   flash, shape, gpu-filter (source check of --project), frozen > 6 s (warning)       gate 1, 4
  loop_scan.py     loops / repeats and short freezes inside a shot (skipped when the script is absent)  gate 3
                   (re-checked here: a loop stays a blocker only as a real replay, >= 1 s back in a moving shot,
                   specific and >= 5 frames long; loops and freezes in timeline cards are design; the rest are
                   listed as loop_dismissed / freeze_dismissed, look only)
  frame_scan.py    flashes, flat slabs, freezedetect, grade pops, micro-shots, short freezes, edge bands gate 1-4, 6, 12
                   (pure Python, the slowest: about 1 s per second of film; it runs in parallel)
  cut_strips.py    sheets of frames -2..+3 around every cut, for the by-eye pass (a sheet count, not a check)
  own passes       edge_band  a near-uniform dark band (each row std < 3, luma < 30, >= 9 px at 1080p) at a frame
                              edge that APPEARS mid-shot, widening from the edge (<= 6 px a frame), and holds
                              3 frames (a move drifting off the picture onto the page behind), or letterbox / pillarbox bars (both opposite edges near-black) over
                              most of a shot. A post vignette is textured, never a band; --vignette-free reads
                              the bands from the pre-look render instead. A single-edge band that holds from
                              the shot's first frame is listed as edge_band_static (look, not blocking)   gate 12
                   micro_shot two shot changes < 0.15 s apart (a stray frame of another scene)         gate 2
                   black_frame one frame darker than luma 20 between two frames brighter than 35        gate 1
                   voice_level loudness of the voiced parts per section (30 s windows, or the timeline's
                              "chapters"): every section within +-2 LU of the film's median              gate 23
                   music_level the music-to-voice gap per 10 s block; drift > 3 dB from the film's median.
                              Exact and blocking with stems (--voice + --music after ducking; the median
                              must sit -16..-25 dB, target -18..-22); estimated from the mix (the bed in the
                              voice's pauses) and "look" without them                                   gate 24
                   stutter    per footage shot: a regular duplicate-frame pattern (24/25 fps in 30) or
                              >= 30 % near-duplicates while moving (normalize_clips.dup_profile)         gate 11
  --timeline       read_time, card_build, source_window, source_repeat, linger, device_repeat,
                   entrance_variety (only the checks whose fields the timeline carries)              gate 3, 8, 9, 15,
                                                                                                      16, 19, 21
                   unplanned_cut  a clear shot change (calm frames on both sides) not within 1.5 frames of a
                              planned cut (shot starts + "cuts"); designed transitions (0.7 s), "fx" times
                              and shots with "montage": true are excused                                gate 2
                   stray_frame two clear changes < 2.5 frames apart                                     gate 2
                   lead_in    first 0.6 s of each footage shot flat: an empty frame, a fade, a title (lead_in.py; look)    gate 14
                   reframe    the subject off the middle 60 % on a footage shot's first, middle or last
                              frame (reframe_check.py; look)                                            gate 10
  Without a timeline, stray frames are covered by micro_shot; unplanned_cut, lead_in and reframe are skipped.
  After a FAIL with black or frozen hits: render_doctor.py says why, and which parts to render again.

Prints one table of counts, writes OUT/qa_gate.json (every hit with its time) next to each scanner's own output, and
exits 1 on any blocker or on a check that crashed, 0 when clean, 2 on bad input. A run with --skip is never a
delivery pass: the JSON says "complete": false.

Timeline JSON (all fields optional except start and dur / end, film seconds). A list of shots, or {"shots": [...]}
(also "scenes" / "clips"), plus optional top-level "chapters": [{"start", "end"}], "entrances": [{"t", "type"}]
and "designed": [film times of designed transitions]:
  {"id": "s014", "start": 41.2, "dur": 2.3,
   "src": "lib/trailer.mp4", "src_in": 12.0, "src_out": 15.0,       (or "src_dur": the source window's length)
   "official": false,          (official footage may recur, always another moment)
   "loop": false,              (the builder looped the clip: always a blocker)
   "line_end": 43.1,           (the spoken phrase over this shot ends here)
   "same_topic_next": false,   (the next line is about the same thing: the shot may run on)
   "transition_in": "cut",     (anything but cut / hard is a designed transition: micro-shot hits there are excused)
   "device": "phone", "look": "grey-bg",
   "entrance": "slide_l",
   "texts": [{"text": "MAY 2019", "start": 41.3, "end": 43.0, "kind": "label | card | list | place"}],
   "builds": [41.5, 42.0, 42.6],                                     (entrance times of a card's items)
   "speed": 1.0,               (< 1 = the clip is slowed; render_doctor uses it)
   "fx": [42.0],               (film times of planned jumps inside the shot: punch-in, flash; or "move": {"events":
                                [{"t": s from the shot start}]})
   "montage": false}           (a deliberate montage beat: its inner cuts are planned)
Top level also: "cuts": [film times of planned cuts that are not shot starts], "fx": [film times].
"""
import argparse
import json
import os
import re
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
BELOW_NORMAL = 0x00004000
OVL = 0.067                       # the builder's overlap at hard cuts


# ------------------------------------------------------------------------------------------------------- utilities
def lower_priority():
    try:
        if os.name == "nt":
            import ctypes
            k = ctypes.windll.kernel32
            k.SetPriorityClass(k.GetCurrentProcess(), BELOW_NORMAL)
        else:
            os.nice(10)
    except Exception:
        pass


def run(cmd, **kw):
    """a child at low priority (children of a BELOW_NORMAL process inherit it on Windows; nice is inherited on POSIX)"""
    if os.name == "nt":
        kw.setdefault("creationflags", BELOW_NORMAL)
    return subprocess.run(cmd, stdin=subprocess.DEVNULL, **kw)


def probe(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,r_frame_rate,width,height:format=duration",
               "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    num, den = v["r_frame_rate"].split("/")
    has_audio = any(s["codec_type"] == "audio" for s in j["streams"])
    return float(num) / float(den), float(j["format"]["duration"]), int(v["width"]), int(v["height"]), has_audio


def merge_times(ts, gap):
    out = []
    for t in sorted(ts):
        if not out or t - out[-1] > gap:
            out.append(t)
    return out


def fmt_t(t):
    m = int(t // 60)
    return f"{m}:{t - 60 * m:05.2f}"


def parse_json_out(text):
    i = text.find("{")
    if i < 0:
        raise ValueError("no JSON in the output")
    return json.loads(text[i:])


# --------------------------------------------------------------------------------------------- external scanners
def scan_render(video, out, project):
    d = out / "render_scan"
    cmd = [sys.executable, str(HERE / "render_scan.py"), str(video), "--out", str(d)]
    if project:
        cmd += ["--project", str(project)]
    p = run(cmd, capture_output=True, text=True)
    (out / "render_scan.log").write_text(p.stdout + p.stderr, encoding="utf-8")
    j = json.loads((d / "render_scan.json").read_text(encoding="utf-8"))
    rows = []
    hits = {"flash": [x["t"] for x in j.get("flash", [])], "shape": [x["t"] for x in j.get("shape", [])],
            "gpu-filter": [f"{Path(g['file']).name}:{g['line']}" for g in j.get("gpu_filter", []) if g.get("sev") == "blocker"],
            "frozen": [x["t0"] for x in j.get("frozen", [])],
            "filter-to-check": [f"{Path(g['file']).name}:{g['line']}" for g in j.get("gpu_filter", []) if g.get("sev") != "blocker"]}
    gate = {"flash": "1", "shape": "4", "gpu-filter": "4", "frozen": "3", "filter-to-check": "4"}
    for k, n in j.get("blockers", {}).items():
        rows.append(dict(check=k, gate=gate.get(k, ""), source="render_scan", count=int(n), blocker=True, hits=hits.get(k, [])))
    for k, n in j.get("warnings", {}).items():
        rows.append(dict(check=k, gate=gate.get(k, ""), source="render_scan", count=int(n), blocker=False, hits=hits.get(k, [])))
    return rows


def scan_loops(video, out):
    p = run([sys.executable, str(HERE / "loop_scan.py"), str(video)], capture_output=True, text=True)
    (out / "loop_scan.json").write_text(p.stdout, encoding="utf-8")
    j = parse_json_out(p.stdout)
    return [dict(check="loop", gate="3", source="loop_scan", count=len(j.get("loops", [])), blocker=True,
                 hits=[{"t": x["t"], "matches": x.get("matches")} for x in j.get("loops", [])]),
            dict(check="freeze", gate="3", source="loop_scan", count=len(j.get("freezes", [])), blocker=True,
                 hits=list(j.get("freezes", [])))]


FRAME_SCAN_KEYS = {               # key -> (check name, gate row, blocker)
    "flashes": ("flash", "1", True), "blobs": ("flat_slab", "4", True), "freezes": ("freezedetect", "3", True),
    "grade_pops": ("grade_pop", "6", True), "micro_shots": ("micro_shot", "2", True),
    "short_freezes": ("short_freeze", "3", True), "edge_bands": ("edge_band", "12", True),
    "box_candidates": ("box_candidate", "5", False), "flat_to_look_at": ("flat_to_look_at", "4", False)}


def scan_frames(video, out, designed_file):
    cmd = [sys.executable, str(HERE / "frame_scan.py"), str(video)]
    if designed_file:
        cmd += ["--designed", str(designed_file)]
    p = run(cmd, capture_output=True, text=True)
    (out / "frame_scan.json").write_text(p.stdout, encoding="utf-8")
    j = parse_json_out(p.stdout)
    rows, known = [], 0
    for key, val in j.items():
        if not isinstance(val, list):
            continue
        name, gate, blk = FRAME_SCAN_KEYS.get(key, (key, "", False))
        ts = [x["t"] if isinstance(x, dict) else x for x in val]
        if blk:
            known += len(val)
        row = dict(check=name, gate=gate, source="frame_scan", count=len(val), blocker=blk, hits=ts)
        if ts and all(isinstance(t, (int, float)) for t in ts):     # one event per 0.3 s (a stray frame fires 3 times)
            ev = merge_times(ts, 0.3)
            if len(ev) < len(ts):
                row.update(count=len(ev), hits=ev, note=f"{len(ts)} raw hits merged into {len(ev)} events")
        rows.append(row)
    other = int(j.get("blocking", known)) - known       # a blocker frame_scan added that this table does not know yet
    if other > 0:
        rows.append(dict(check="other", gate="", source="frame_scan", count=other, blocker=True, hits=[]))
    return rows


def scan_strips(video, out):
    d = out / "cut_strips"
    p = run([sys.executable, str(HERE / "cut_strips.py"), str(video), str(d)], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr.strip()[-400:])
    m = re.search(r"(\d+) frames (\d+) cuts", p.stdout)
    sheets = sorted(str(x) for x in d.glob("cuts_*.jpg"))
    return [dict(check="cut_sheets", gate="by eye", source="cut_strips", count=len(sheets), blocker=False,
                 hits=[], note=f"{m.group(2) if m else '?'} cuts on {len(sheets)} sheets in {d}")]


# ------------------------------------------------------------------------------------- own pass: edges + micro-shots
def _decode_gray(video, W=640, H=360):
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-i", str(video), "-an", "-vf",
                          f"scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE, creationflags=BELOW_NORMAL if os.name == "nt" else 0)
    n = W * H
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(H, W).astype(np.float32)
    p.wait()


CAP_H, CAP_W = 30, 40              # a single-edge band thicker than this (8 % / 6 % of the frame) is a layout, not a drift
BAR_H, BAR_W = 90, 160             # letterbox / pillarbox bars: up to 25 % of the frame per side
MIN_BAND = 3                       # rows at 360p (= 9 px at 1080p). On a test film every 6 px hit was a false alarm
BAND_MAX_LUMA = 30                 # a drift shows the black page behind the layer: every real band of the test film
                                   # read luma ~11; a white UI bar read 156 (a page with another background: raise it)
BAND_JUMP = 2                      # rows (6 px at 1080p) a drift band may widen in one frame: on the test films every
                                   # real band grew 1-2 rows a frame, the false ones popped in 3-11 rows at once
BAND_HOLD = 0.1                    # s (3 frames at 30 fps) the grown band must hold; 0.2 s lost a real band at a cut


def frame_bands(f):
    """per edge (top, bottom, left, right): (drift band rows, bar rows). A band = rows from the edge that are each
    near-uniform (row std < 3) over >= MIN_BAND rows, followed by textured picture with a luma step > 10. A post
    vignette is dark but textured along the edge (std > 3): it is never a band. Bars must also be near-black (< 20)."""
    out = []
    for lines, cap, bcap in ((f[:BAR_H + 6], CAP_H, BAR_H), (f[::-1][:BAR_H + 6], CAP_H, BAR_H),
                             (f[:, :BAR_W + 6].T, CAP_W, BAR_W), (f[:, ::-1][:, :BAR_W + 6].T, CAP_W, BAR_W)):
        sd, mu = lines.std(axis=1), lines.mean(axis=1)
        t = 0
        while t < bcap and sd[t] < 3.0:
            t += 1
        edge = t >= MIN_BAND and sd[t:t + 4].min() > 6 and abs(mu[:t].mean() - mu[t:t + 4].mean()) > 10
        dark = edge and mu[:t].mean() < BAND_MAX_LUMA
        raw = t if t and t < cap and mu[:t].mean() < BAND_MAX_LUMA else 0     # any thickness, for the growth test
        out.append((t if dark and t < cap else 0, t if edge and mu[:t].mean() < 20 else 0, raw))
    return out


def own_pass(video, fps, designed, bands_video=None):
    """one decode at 640x360 grey: shot changes, micro-shots, edge bands, and the per-frame data of the plan checks
    (luma, centre contrast, difference to the previous frame). bands_video: a vignette-free render of the same film
    (same frames) to read the edge bands from instead."""
    smalls, lum, contrast, bands, flat_share = [], [], [], [], []
    for f in _decode_gray(video):
        smalls.append(f.reshape(36, 10, 64, 10).mean(axis=(1, 3)))
        lum.append(float(f.mean()))
        contrast.append(float(f[72:288, 96:544].std()))
        rs = f.std(axis=1)
        flat_share.append(float((rs < 3).mean()))
        if not bands_video:
            bands.append(frame_bands(f))
    if bands_video:
        flat_share = []
        for f in _decode_gray(bands_video):
            bands.append(frame_bands(f))
            flat_share.append(float((f.std(axis=1) < 3).mean()))
    N = len(lum)
    if N < 3:
        raise RuntimeError("could not decode the video")
    if len(bands) < N:                                          # a shorter vignette-free file: no band data past its end
        bands += [[(0, 0, 0)] * 4] * (N - len(bands))
        flat_share += [1.0] * (N - len(flat_share))
    def ncc(x, y):
        x = x - x.mean(); y = y - y.mean()
        return float((x * y).sum() / np.sqrt((x * x).sum() * (y * y).sum() + 1e-6))
    md = np.r_[0, [np.abs(smalls[k] - smalls[k - 1]).mean() for k in range(1, N)]]
    # a shot change: a big frame difference AND a new picture (low correlation), so a light change on the same
    # picture (a flash of light, a grade step) is not a cut
    cuts = [k for k in range(1, N) if md[k] > 22 and ncc(smalls[k], smalls[k - 1]) < 0.5]
    # micro-shots: two changes < 0.15 s apart between two steady stretches (a stray frame of another scene).
    # Footage that changes on every frame (an explosion, a fast whip) is not steady around the change: skipped.
    lim = int(round(0.15 * fps))
    micro = []
    for c1, c2 in zip(cuts, cuts[1:]):
        if c2 - c1 >= lim or c1 < 5 or c2 + 5 > N:
            continue
        if max(lum[k] for k in range(c1, c2)) < 15:     # a black gap: the flash check counts it
            continue
        before, after = float(np.median(md[c1 - 4:c1])), float(np.median(md[c2 + 1:c2 + 5]))
        if before < 0.5 * md[c1] and after < 0.5 * md[c2]:
            t = c1 / fps
            if not any(abs(t - d) < 0.3 for d in designed):
                micro.append(round(t, 3))
    micro = merge_times(micro, 0.3)
    # edge bands per shot. Blocking: a band that APPEARS mid-shot (grows >= 2 rows past the shot's first frames: a move
    # off the picture), or letterbox / pillarbox bars (both opposite edges, near-black, similar thickness) over most of
    # the shot. A single-edge band that holds from the shot's first frame never changes, so it is design or a static
    # layout: listed to look at, not blocking.
    edges = ("top", "bottom", "left", "right")
    hits, static = [], []
    starts = [0] + cuts + [N]
    for s0, s1 in zip(starts[:-1], starts[1:]):
        if s1 - s0 < 6:
            continue
        seg = bands[s0:s1]
        textured = [flat_share[k] < 0.3 for k in range(s0, s1)]
        L = len(seg)
        barred = set()
        for a_, b_, name in ((0, 1, "top/bottom"), (2, 3, "left/right")):
            on = [textured[i] and seg[i][a_][1] and seg[i][b_][1] and
                  abs(seg[i][a_][1] - seg[i][b_][1]) <= 0.5 * max(seg[i][a_][1], seg[i][b_][1]) for i in range(L)]
            if sum(on) >= 0.5 * L and sum(on) >= 0.3 * fps:
                hits.append({"t": round(s0 / fps, 2), "edge": name, "kind": "bars",
                             "px_1080": round(max(max(s[a_][1], s[b_][1]) for s in seg) * 3), "shot_s": round(L / fps, 2)})
                barred |= {a_, b_}
        for e in range(4):
            if e in barred:
                continue
            on = [seg[i][e][0] > 0 and textured[i] for i in range(L)]
            first = seg[0][e][0] or seg[1][e][0]
            # a dark uniform margin already at the shot's first frames is the source's or the layout's own (a drift
            # starts from a full picture); it can only be listed as static
            run_, found, popped = 0, False, bool(seg[0][e][2] and seg[1][e][2])
            for i in range(2, L):
                if popped:                                  # a popped-in or inherited margin: ignored until it is gone
                    popped = seg[i][e][2] > 0
                    continue
                grown = on[i] and seg[i][e][0] >= first + 2
                run_ = run_ + 1 if grown else 0
                if run_ == max(3, int(round(BAND_HOLD * fps))):
                    # a drift WIDENS from the edge a little each frame; a margin that pops in (or steps out) by
                    # more than BAND_JUMP rows at once is the source's own dark margin
                    j = i - run_ + 1
                    while j > 0 and seg[j - 1][e][2] > 0:
                        j -= 1
                    widths = [0] + [seg[x][e][2] or seg[x][e][0] for x in range(j, i + 1)]
                    if max(b_ - a_ for a_, b_ in zip(widths, widths[1:])) > BAND_JUMP:
                        run_, popped = 0, True
                        continue
                    hits.append({"t": round((s0 + i - run_ + 1) / fps, 2), "edge": edges[e], "kind": "appears",
                                 "px_1080": round(seg[i][e][0] * 3), "shot_s": round(L / fps, 2)})
                    found = True
                    break
            if not found and sum(on) >= 0.5 * L and sum(on) >= 0.3 * fps:
                static.append({"t": round(s0 / fps, 2), "edge": edges[e], "kind": "static",
                               "px_1080": round(max(s[e][0] for s in seg) * 3), "shot_s": round(L / fps, 2)})
    data = {"cuts": cuts, "lum": lum, "contrast": contrast, "md": md, "N": N, "smalls": smalls}
    return [dict(check="micro_shot", gate="2", source="qa_gate", count=len(micro), blocker=True, hits=micro),
            dict(check="edge_band", gate="12", source="qa_gate", count=len(hits), blocker=True, hits=hits),
            dict(check="edge_band_static", gate="12", source="qa_gate", count=len(static), blocker=False, hits=static)], data


# ---------------------------------------------------------------- loops and freezes: keep only what a viewer sees
REPLAY_GAP = 1.0                   # s between a frame and its match: a real replay comes back after a while
REPLAY_RUN = 5                     # consecutive matching frames (diff < 2 on the 64x36 grid): the replay goes on
REPLAY_MOTION = 0.4                # median frame difference of the second before: the shot really moves (a looped
                                   # aerial read 0.74-0.81; held cards, an idle app screen and stills 0.12-0.24)
REPLAY_SPECIFIC = 2.0              # the match is this many times closer than the frames 3 either side of it


def _small_diff(a, b):
    return float(np.abs(a - b).mean())


def filter_repeats(rows, data, fps, shots, designed):
    """loop_scan's loops and freezes, checked again with the own pass's frames. On a test film, 18 of 18 loops and
    1 of 1 freeze were false (held cards and stills matching themselves, rain on a window, an idle app screen, a
    designed calendar card); the 7 of them re-run here were all dismissed, and a looped aerial clip (the control)
    stayed a blocker. A loop stays a blocker only when it is a real replay: the match comes >= 1 s later, in a
    shot that moves, is specific (much closer than the neighbouring frames) and runs >= 5 frames. With a timeline,
    loops and freezes inside a shot with no "src" (a card, a graphic) are design. The rest go to look-only rows."""
    sm, md, N = data["smalls"], data["md"], data["N"]
    card = [(s["start"], s["end"]) for s in shots if not s.get("src")]
    in_card = lambda t: any(a <= t < b for a, b in card)
    out = []
    for r in rows:
        if r.get("source") != "loop_scan" or r["check"] not in ("loop", "freeze") or not r["count"]:
            out.append(r)
            continue
        keep, drop = [], []
        for h in r["hits"]:
            t = h["t"] if isinstance(h, dict) else float(h)
            if in_card(t):
                drop.append({"t": t, "why": "inside a card / graphic shot of the timeline"})
                continue
            k = int(round(t * fps))
            before = md[max(1, k - int(fps)):k]
            moving = len(before) and float(np.median(before)) >= REPLAY_MOTION
            if r["check"] == "freeze":                  # footage that stops: a blocker (cards were excused above)
                keep.append(h)
                continue
            m = h.get("matches") if isinstance(h, dict) else None
            why = None
            if m is None or t - m < REPLAY_GAP:
                why = "match < 1 s back: motion, not a replay"
            elif not moving:
                why = "a still or slow shot matching itself"
            else:
                j = int(round(m * fps))
                if k + REPLAY_RUN >= N or j < 3:
                    why = "at the film's edge"
                else:
                    j = min(range(j - 1, j + 2), key=lambda x: _small_diff(sm[k], sm[x]))   # 1-frame alignment
                    d0 = _small_diff(sm[k], sm[j])
                    nb = min(_small_diff(sm[k], sm[j - 3]), _small_diff(sm[k], sm[min(N - 1, j + 3)]))
                    run_ = 0
                    while run_ < REPLAY_RUN and k + run_ < N and _small_diff(sm[k + run_], sm[j + run_]) < 2.0:
                        run_ += 1
                    if nb < REPLAY_SPECIFIC * max(d0, 0.5):
                        why = "not specific: the frames around the match look the same (periodic or slow picture)"
                    elif run_ < REPLAY_RUN:
                        why = f"the match holds {run_} frame(s), not a replay"
            if why:
                drop.append({"t": t, "why": why})
            else:
                keep.append(h)
        out.append(dict(r, count=len(keep), hits=keep))
        if drop:
            out.append(dict(check=r["check"] + "_dismissed", gate=r["gate"], source="qa_gate", count=len(drop),
                            blocker=False, hits=drop, note="loop_scan hits that failed the replay test (look only)"))
    return out


# ------------------------------------------------------------------------- plan checks: cuts the timeline did not plan
DESIGNED_SPAN = 0.7                # s after a designed transition's start where its own picture changes are excused


def fx_times(shots, meta):
    """film times of planned picture jumps inside shots (punch-ins, flashes, impacts): excused from the cut checks.
    Top-level "fx": [t], a shot's "fx": [t] (film s), or its camera record's "events": [{"t"}] (s from the shot start)."""
    out = [float(x) for x in meta.get("fx", [])]
    for s in shots:
        out += [float(x) for x in s.get("fx") or []]
        mv = s.get("move") if isinstance(s.get("move"), dict) else {}
        for e in (mv.get("events") or []) + (s.get("events") or []):
            if isinstance(e, dict) and isinstance(e.get("t"), (int, float)):
                out.append(s["start"] + float(e["t"]))
    return out


def cut_plan_checks(data, fps, shots, meta, designed):
    """single black frames (always); with a timeline, every shot change of the render compared with the planned cuts:
    unplanned_cut = a change not within 1.5 frames of a planned cut (a cut inside the source window, a jump);
    stray_frame = two changes < 2.5 frames apart (a frame of another scene). Designed transitions, planned fx and shots
    marked "montage": true are excused."""
    lum, N = data["lum"], data["N"]
    blk = [round(k / fps, 3) for k in range(1, N - 1) if lum[k] < 20 and lum[k - 1] > 35 and lum[k + 1] > 35]
    rows = [dict(check="black_frame", gate="1", source="qa_gate", count=len(blk), blocker=True, hits=blk)]
    if not shots:
        return rows
    tol = 1.5 / fps
    planned = sorted({s["start"] for s in shots[1:]} | {float(x) for x in meta.get("cuts", [])})
    fx = fx_times(shots, meta)
    montage = [(s["start"], s["end"]) for s in shots if s.get("montage")]
    md, N = data["md"], data["N"]
    cuts = data["cuts"]
    # only clear changes count: the frames around a change are calm (an explosion, a flash or fast action that changes
    # every frame is not a cut). A stray pair (c1, c2 <= 2 frames apart) is calm before c1 and after c2.
    # (tuned by eye on a test film: a source's own colour flash under a moving camera measured 0.41-0.45, real cuts
    # 0.02-0.33)
    calm_b = lambda k, r=0.35: k >= 4 and float(np.median(md[k - 4:k])) < r * md[k]
    calm_a = lambda k, r=0.35: k + 5 <= N and float(np.median(md[k + 1:k + 5])) < r * md[k]
    times = [k / fps for k in cuts if calm_b(k) and calm_a(k)]
    pairs = [(a / fps, b / fps) for a, b in zip(cuts, cuts[1:]) if b - a < 2.5 and calm_b(a, 0.5) and calm_a(b, 0.5)]

    def excused(t):
        return (any(-0.1 <= t - d <= DESIGNED_SPAN for d in designed) or any(-0.05 <= t - f <= 0.2 for f in fx)
                or any(a + tol < t < b - tol for a, b in montage))

    def shot_at(t):
        return next((s.get("id") for s in shots if s["start"] - 1e-3 <= t < s["end"]), None)

    import bisect
    unpl = []
    for t in times:
        i = bisect.bisect_left(planned, t)
        near = min((abs(t - planned[j]) for j in (i - 1, i) if 0 <= j < len(planned)), default=9e9)
        if near > tol and not excused(t):
            unpl.append({"t": round(t, 3), "shot": shot_at(t), "nearest_planned_s": round(near, 3)})
    stray = [{"t": round(a, 3), "to": round(b, 3), "frames": int(round((b - a) * fps)), "shot": shot_at(b)}
             for a, b in pairs if not excused(a) and not excused(b)]
    rows.append(dict(check="unplanned_cut", gate="2", source="qa_gate", count=len(unpl), blocker=True, hits=unpl,
                     note=f"{len(times)} shot changes in the render, {len(planned)} planned cuts"))
    rows.append(dict(check="stray_frame", gate="2", source="qa_gate", count=len(stray), blocker=True, hits=stray))
    return rows


# --------------------------------------------------------------------------------------- stutter (row 11), lead-ins
def stutter_check(data, fps, shots):
    """per footage shot (timeline shots with "src"; without a timeline, every stretch between shot changes >= 1.5 s):
    a regular duplicate-frame pattern (24/25 fps footage in the 30 fps film) or >= 30 % near-duplicates while moving.
    Measured relative to the neighbouring frames, so a camera move over a repeated frame still shows as a dip."""
    import normalize_clips as nc
    md = np.asarray(data["md"], np.float32)
    if shots:
        spans = [(s["start"], s["end"], s.get("id")) for s in shots if s.get("src")]
    else:
        b = [0] + list(data["cuts"]) + [data["N"]]
        spans = [(x / fps, y / fps, None) for x, y in zip(b, b[1:])]
    hits = []
    for a, b, sid in spans:
        k0, k1 = int(a * fps) + 3, int(b * fps) - 2              # off the cut frames and the overlap
        if k1 - k0 < int(1.5 * fps):
            continue
        prof = nc.dup_profile(md[k0:k1], fps, relative=True)
        if prof["verdict"] in ("judder", "slowed"):
            hits.append({"t": round(a, 2), "shot": sid, "kind": prof["verdict"], "dup_share": prof["dup_share"],
                         "period": prof["period"]})
    return [dict(check="stutter", gate="11", source="qa_gate", count=len(hits), blocker=bool(shots), hits=hits,
                 note=None if shots else "no timeline: every stretch between shot changes, graphics included (look only)")]


def lead_in_check(video, shots):
    """the first 0.6 s of every footage shot: flat openings (dark / still noted), for the reviewer (look, not blocking)"""
    import lead_in
    hits = []
    for s in shots:
        if not s.get("src") or s["dur"] < 0.8:
            continue
        r = lead_in.open_check(video, s["start"] + 0.02)
        if r["weak"]:
            hits.append({"t": round(s["start"], 2), "shot": s.get("id"), "why": r["why"], "luma": r["luma"],
                         "contrast": r["contrast"], "motion": r["motion"]})
    return [dict(check="lead_in", gate="14", source="qa_gate", count=len(hits), blocker=False, hits=hits)]


def reframe_rows(video, shots):
    import reframe_check
    hits = reframe_check.render_records(video, shots)
    return [dict(check="reframe", gate="10", source="reframe_check", count=len(hits), blocker=False, hits=hits)]


# ------------------------------------------------------------------------------- music under the voice (row 24)
def _pcm(path, sr=16000):
    p = run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", "a:0", "-ac", "1", "-ar", str(sr),
             "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(p.stdout, np.float32)


def _frames_db(x, sr=16000, hop=0.05):
    n = int(sr * hop)
    k = len(x) // n
    if k == 0:
        return np.zeros(0)
    r = np.sqrt((x[: k * n].reshape(k, n) ** 2).mean(axis=1) + 1e-12)
    return 20 * np.log10(r + 1e-9)


def music_check(video, voice=None, music=None, chapters=None, block=10.0):
    """music-to-voice gap over time. With stems (--voice, --music: the music AFTER ducking) it is measured exactly:
    music level during speech minus voice level, per 10 s block; the film's median must sit -25..-16 dB (target
    -18..-22) and no block may drift > 3 dB from it. Without stems it is ESTIMATED from the mix: the bed level in the
    voice's pauses minus the voice level, per block (the bed may rise ~5 dB in pauses, so this reads ~5 dB higher);
    only the drift is judged (> 3 dB from the film's median), and the row is "look", not blocking."""
    hop = 0.05
    if voice and music:
        v, m = _frames_db(_pcm(voice), hop=hop), _frames_db(_pcm(music), hop=hop)
        n = min(len(v), len(m))
        v, m = v[:n], m[:n]
        act = v > max(-45.0, float(np.percentile(v[v > -70], 50)) - 12 if (v > -70).any() else -45.0)
        mode, blocker = "stems", True
    else:
        x = _frames_db(_pcm(video), hop=hop)
        v = m = x
        act = None
        mode, blocker = "estimated from the mix", False
    per = int(block / hop)
    rels = []
    for b0 in range(0, len(v) - per // 2, per):
        sl = slice(b0, b0 + per)
        if mode == "stems":
            a_ = act[sl]
            if a_.sum() < 0.25 * per:
                continue
            vv = 10 * np.log10(np.mean(10 ** (v[sl][a_] / 10)))
            mm = 10 * np.log10(np.mean(10 ** (m[sl][a_] / 10)))
            rels.append((b0 * hop, float(mm - vv), None))
        else:
            seg = x[sl]
            live = seg[seg > -70]
            if len(live) < 0.5 * per:
                continue
            speech = float(np.percentile(live, 85))
            quiet = seg < speech - 12
            # pauses: runs of >= 4 quiet frames (0.2 s), inner frames only (no decay tails)
            idx, runs, k = [], 0, 0
            while k < len(quiet):
                if quiet[k]:
                    j = k
                    while j < len(quiet) and quiet[j]:
                        j += 1
                    if j - k >= 4:
                        idx += list(range(k + 1, j - 1))
                        runs += 1
                    k = j
                else:
                    k += 1
            if len(idx) < 8:
                continue
            bed = float(np.median(seg[idx]))
            if bed < -55:
                rels.append((b0 * hop, None, "no bed in the pauses"))
                continue
            rels.append((b0 * hop, bed - speech, None))
    vals = [r for _, r, _ in rels if r is not None]
    if not vals:
        return [dict(check="music_level", gate="24", source="qa_gate", count=0, blocker=False, hits=[],
                     note=f"{mode}: no block with both voice and music")]
    med = float(np.median(vals))
    hits = []
    for t, r, why in rels:
        if r is not None and abs(r - med) > 3.0:
            hits.append({"t": round(t, 1), "to": round(t + block, 1), "music_minus_voice_db": round(r, 1),
                         "film_median_db": round(med, 1), "drift_db": round(r - med, 1)})
    merged = []
    for h in hits:                                              # neighbouring blocks with the same sign: one stretch
        if merged and abs(h["t"] - merged[-1]["to"]) < 1e-6 and (h["drift_db"] > 0) == (merged[-1]["drift_db"] > 0):
            merged[-1]["to"] = h["to"]
            merged[-1]["drift_db"] = max(merged[-1]["drift_db"], h["drift_db"], key=abs)
        else:
            merged.append(dict(h))
    if mode == "stems" and not (-25.0 <= med <= -16.0):
        merged.append({"t": None, "kind": f"music sits {med:.1f} dB under the voice (target -18..-22)"})
    nob = sum(1 for _, r, w in rels if w)
    return [dict(check="music_level", gate="24", source="qa_gate", count=len(merged), blocker=blocker, hits=merged,
                 note=f"{mode}: music minus voice, film median {med:.1f} dB over {len(vals)} blocks of {block:g} s"
                      + (f"; {nob} block(s) with no bed in the pauses" if nob else ""))]


# ---------------------------------------------------------------------------------------------- own pass: loudness
def audio_pass(video, dur, chapters):
    p = run(["ffmpeg", "-nostdin", "-hide_banner", "-v", "verbose", "-i", str(video), "-map", "a:0", "-af", "ebur128",
             "-f", "null", "-"], capture_output=True, text=True)
    pts = [(float(m.group(1)), float(m.group(2))) for m in
           re.finditer(r"t:\s*([\d.]+)\s+TARGET:.*?S:\s*(-?[\d.]+)", p.stderr)]
    integ = [float(x) for x in re.findall(r"I:\s*(-?[\d.]+) LUFS", p.stderr)]
    if not pts:
        raise RuntimeError("no loudness read (no audio track?)")
    I = integ[-1] if integ else statistics.median(s for _, s in pts)
    voiced = [(t, s) for t, s in pts if s > max(I - 8, -40)]
    if not voiced:
        return [dict(check="voice_level", gate="23", source="qa_gate", count=0, blocker=True, hits=[], note="no voiced audio")]
    film = statistics.median(s for _, s in voiced)
    secs = [(c["start"], c["end"]) for c in chapters] if chapters else \
        [(t0, min(dur, t0 + 30.0)) for t0 in np.arange(0, dur, 30.0)]
    hits = []
    for a, b in secs:
        v = [s for t, s in voiced if a <= t < b]
        if len(v) < 100:                                        # under 10 s of voice: not judged
            continue
        m = statistics.median(v)
        if abs(m - film) > 2.0:
            hits.append({"t": round(float(a), 1), "to": round(float(b), 1), "lufs_s": round(m, 1),
                         "film": round(film, 1), "diff_lu": round(m - film, 1)})
    return [dict(check="voice_level", gate="23", source="qa_gate", count=len(hits), blocker=True, hits=hits,
                 note=f"integrated {I:.1f} LUFS, voiced median {film:.1f} LUFS (short-term), "
                      f"{'chapters' if chapters else '30 s sections'}")]


# --------------------------------------------------------------------------------------------- timeline checks
def load_timeline(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    meta = d if isinstance(d, dict) else {}
    items = d if isinstance(d, list) else next((d[k] for k in ("shots", "scenes", "clips") if isinstance(d.get(k), list)), [])
    shots = []
    for it in items:
        if not isinstance(it, dict) or "start" not in it:
            continue
        s = dict(it)
        s["start"] = float(s["start"])
        s["end"] = float(s["end"]) if "end" in s else s["start"] + float(s.get("dur", 0))
        s["dur"] = s["end"] - s["start"]
        shots.append(s)
    shots.sort(key=lambda s: s["start"])
    return shots, meta


def read_need(text, kind):
    words = len(str(text).split())
    need = max(0.9, words / 3.0)
    if kind == "place":
        need = max(need, 1.2)
    if kind == "card" and re.search(r"\d", str(text)):
        need = max(need, 3.5)
    return need


def timeline_checks(shots, meta):
    rows = []
    has = lambda k: any(k in s for s in shots)
    if has("texts"):
        hits = []
        for s in shots:
            for tx in s.get("texts") or []:
                st = float(tx.get("start", s["start"]))
                vis = min(float(tx.get("end", s["end"])), s["end"]) - st
                need = read_need(tx.get("text", ""), tx.get("kind", "label"))
                if vis + 1e-3 < need:
                    hits.append({"t": round(st, 2), "shot": s.get("id"), "text": str(tx.get("text", ""))[:40],
                                 "visible": round(vis, 2), "need": round(need, 2)})
        rows.append(dict(check="read_time", gate="8", source="timeline", count=len(hits), blocker=True, hits=hits))
    if has("builds"):
        hits = []
        for s in shots:
            b = s.get("builds") or []
            if b and s["end"] < max(b) + 1.0:
                hits.append({"t": round(s["start"], 2), "shot": s.get("id"), "last_item": max(b), "end": round(s["end"], 2)})
        rows.append(dict(check="card_build", gate="9", source="timeline", count=len(hits), blocker=True, hits=hits))
    if has("src"):
        win, hits = [], []
        for s in shots:
            if not s.get("src"):
                continue
            if "src_in" in s and "src_out" in s:
                ln = float(s["src_out"]) - float(s["src_in"])
            elif "src_dur" in s:
                ln = float(s["src_dur"])
            else:
                ln = None
            if s.get("loop") or (ln is not None and ln + 1e-3 < s["dur"]):
                hits.append({"t": round(s["start"], 2), "shot": s.get("id"), "window": ln, "on_screen": round(s["dur"], 2),
                             "loop": bool(s.get("loop"))})
        rows.append(dict(check="source_window", gate="3", source="timeline", count=len(hits), blocker=True, hits=hits))
        by = {}
        for s in shots:
            if s.get("src"):
                by.setdefault(s["src"], []).append(s)
        hits = []
        for src, uses in by.items():
            for i, a in enumerate(uses):                        # the same window twice
                for b in uses[i + 1:]:
                    if "src_in" in a and "src_in" in b:
                        a1 = float(a.get("src_out", float(a["src_in"]) + a["dur"]))
                        b1 = float(b.get("src_out", float(b["src_in"]) + b["dur"]))
                        if float(a["src_in"]) < b1 and float(b["src_in"]) < a1:
                            hits.append({"t": round(b["start"], 2), "src": Path(str(src)).name, "kind": "window reused",
                                         "first": round(a["start"], 2)})
            if any(u.get("official") for u in uses):
                continue
            if len(uses) > 3:
                hits.append({"t": round(uses[3]["start"], 2), "src": Path(str(src)).name, "kind": f"used {len(uses)} times"})
            for a, b in zip(uses, uses[1:]):
                if b["start"] - a["start"] < 90:
                    hits.append({"t": round(b["start"], 2), "src": Path(str(src)).name, "kind": "< 90 s apart",
                                 "first": round(a["start"], 2)})
        rows.append(dict(check="source_repeat", gate="15", source="timeline", count=len(hits), blocker=True, hits=hits))
    if has("line_end"):
        hits = []
        for s in shots:
            if "line_end" in s and not s.get("same_topic_next"):
                over = s["end"] - float(s["line_end"])
                if over > 1.0:
                    hits.append({"t": round(s["start"], 2), "shot": s.get("id"), "lingers_s": round(over, 2)})
        rows.append(dict(check="linger", gate="16", source="timeline", count=len(hits), blocker=True, hits=hits))
    if has("device"):
        last, hits = {}, []
        for s in shots:
            if not s.get("device"):
                continue
            key = (s["device"], s.get("look"))
            if key in last and s["start"] - last[key] < 90:
                hits.append({"t": round(s["start"], 2), "device": s["device"], "look": s.get("look"),
                             "previous": round(last[key], 2)})
            last[key] = s["start"]
        rows.append(dict(check="device_repeat", gate="19", source="timeline", count=len(hits), blocker=True, hits=hits))
    ent = [(float(e["t"]), e["type"]) for e in meta.get("entrances", []) if "t" in e and "type" in e] or \
          [(s["start"], s["entrance"]) for s in shots if s.get("entrance")]
    if ent:
        ent.sort()
        hits = [{"t": round(b[0], 2), "type": b[1], "kind": "same entrance twice in a row"}
                for a, b in zip(ent, ent[1:]) if a[1] == b[1]]
        counts = {}
        for _, ty in ent:
            counts[ty] = counts.get(ty, 0) + 1
        for ty, c in counts.items():
            if len(ent) >= 4 and c / len(ent) > 0.25:
                hits.append({"t": None, "type": ty, "kind": f"{c} of {len(ent)} entrances ({100 * c / len(ent):.0f} %)"})
        rows.append(dict(check="entrance_variety", gate="21", source="timeline", count=len(hits), blocker=True, hits=hits))
    return rows


# ------------------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--project", required=True, help="the HyperFrames project folder (source check of render_scan)")
    ap.add_argument("--timeline", help="the film's timeline JSON (see the docstring)")
    ap.add_argument("--out", help="output folder (default: <video dir>/qa_gate)")
    ap.add_argument("--designed", help="JSON list of film times of designed transitions (whips, flashes)")
    ap.add_argument("--skip", default="", help="comma list: render_scan, loop_scan, frame_scan, cut_strips, own, audio, "
                                               "plan, stutter, lead_in, reframe, music")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--vignette-free", help="the same film rendered before the post vignette / grain: edge bands are "
                                             "read from it (a vignette darkens the edges)")
    ap.add_argument("--voice", help="voice stem (the film's voice-over alone) for the exact music-to-voice check")
    ap.add_argument("--music", help="music stem AFTER ducking, same timing as the film")
    a = ap.parse_args()

    video, project = Path(a.video), Path(a.project)
    if not video.is_file():
        sys.exit(f"no such video: {video}")
    if not project.is_dir():
        print(f"no such project folder: {project}", file=sys.stderr)
        sys.exit(2)
    lower_priority()
    out = Path(a.out) if a.out else video.parent / "qa_gate"
    out.mkdir(parents=True, exist_ok=True)
    skip = {x.strip() for x in a.skip.split(",") if x.strip()}
    fps, dur, w, h, has_audio = probe(video)
    t_start = time.time()

    shots, meta = load_timeline(a.timeline) if a.timeline else ([], {})
    designed = [float(x) for x in json.loads(Path(a.designed).read_text())] if a.designed else []
    designed += [float(x) for x in meta.get("designed", [])]
    designed += [s["start"] for s in shots if str(s.get("transition_in", "cut")).lower() not in ("cut", "hard", "none", "")]
    designed_file = None
    if designed:
        designed_file = out / "designed.json"
        designed_file.write_text(json.dumps(sorted(designed)), encoding="utf-8")

    tasks = {}
    if "render_scan" not in skip:
        tasks["render_scan"] = lambda: scan_render(video, out, project)
    if "loop_scan" not in skip and (HERE / "loop_scan.py").exists():
        tasks["loop_scan"] = lambda: scan_loops(video, out)
    elif "loop_scan" not in skip:
        skip.add("loop_scan (script absent)")
    if "frame_scan" not in skip:
        tasks["frame_scan"] = lambda: scan_frames(video, out, designed_file)
    if "cut_strips" not in skip:
        tasks["cut_strips"] = lambda: scan_strips(video, out)
    if "audio" not in skip:
        if has_audio:
            tasks["audio"] = lambda: audio_pass(video, dur, meta.get("chapters"))
        else:
            skip.add("audio (no audio track)")
    if "music" not in skip:
        if has_audio:
            tasks["music"] = lambda: music_check(video, a.voice, a.music, meta.get("chapters"))
        else:
            skip.add("music (no audio track)")
    if "lead_in" not in skip:
        if any(s.get("src") for s in shots):
            tasks["lead_in"] = lambda: lead_in_check(video, shots)
        else:
            skip.add("lead_in (needs a timeline with footage shots)")
    if "reframe" not in skip:
        if any(s.get("src") for s in shots):
            tasks["reframe"] = lambda: reframe_rows(video, shots)
        else:
            skip.add("reframe (needs a timeline with footage shots)")
    if not shots and "plan" not in skip:
        skip.add("unplanned_cut / stray_frame (need --timeline; micro_shot covers stray frames without it)")
    if a.vignette_free and not Path(a.vignette_free).is_file():
        sys.exit(f"no such file: {a.vignette_free}")

    rows, errors, own_cuts, data = [], {}, None, None
    print(f"qa_gate: {video.name}  {w}x{h}  {fps:g} fps  {dur:.1f} s   running: {', '.join(tasks) or '-'}"
          f"{' + own pass' if 'own' not in skip else ''}", flush=True)
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        futs = {name: ex.submit(fn) for name, fn in tasks.items()}
        if "own" not in skip:
            try:
                r, data = own_pass(video, fps, designed, a.vignette_free)
                rows += r
                own_cuts = len(data["cuts"])
                if "plan" not in skip:
                    rows += cut_plan_checks(data, fps, shots, meta, designed)
                if "stutter" not in skip:
                    rows += stutter_check(data, fps, shots)
            except Exception as e:                                  # noqa: BLE001
                errors["own"] = repr(e)
                data = None
        for name, f in futs.items():
            try:
                rows += f.result()
            except Exception as e:                                  # noqa: BLE001
                errors[name] = repr(e)
    if data is not None:
        rows = filter_repeats(rows, data, fps, shots, designed)
        del data
    if shots or meta:
        rows += timeline_checks(shots, meta)

    blockers = sum(r["count"] for r in rows if r["blocker"])
    for name, e in errors.items():
        rows.append(dict(check="CRASHED", gate="", source=name, count=1, blocker=True, hits=[], note=e))
    verdict = "FAIL" if blockers or errors else ("PASS" if not skip else "PASS (incomplete)")

    print(f"\n{'check':18s} {'gate':6s} {'source':12s} {'count':>6s}  status")
    print("-" * 56)
    for r in rows:
        st = ("BLOCK" if r["count"] else "ok") if r["blocker"] else ("look" if r["count"] else "-")
        print(f"{r['check']:18s} {r['gate']:6s} {r['source']:12s} {r['count']:6d}  {st}")
    print("-" * 56)
    for r in rows:
        if r["blocker"] and r["count"] and r["hits"]:
            ts = [fmt_t(x) if isinstance(x, (int, float)) else
                  (fmt_t(x["t"]) if isinstance(x, dict) and isinstance(x.get("t"), (int, float)) else
                   (f"{x.get('type', '')} {x.get('kind', '')}".strip() if isinstance(x, dict) else str(x)))
                  for x in r["hits"][:12]]
            more = f" (+{len(r['hits']) - 12})" if len(r["hits"]) > 12 else ""
            print(f"  {r['check']} [{r['source']}]: {', '.join(ts)}{more}")
        if r.get("note"):
            print(f"  note {r['check']}: {r['note']}")
    for s in sorted(skip):
        print(f"  skipped: {s}")
    print(f"\n{verdict}: {blockers} blocker hit(s){', ' + str(len(errors)) + ' crashed check(s)' if errors else ''}"
          f"   ({time.time() - t_start:.0f} s)   -> {out / 'qa_gate.json'}")
    print("Then the by-eye pass of references/editing-qa.md (cut sheets, shot sheet, device sheet, part starts, a listen).")

    (out / "qa_gate.json").write_text(json.dumps({
        "video": str(video), "fps": fps, "duration": dur, "verdict": verdict, "complete": not skip and not errors,
        "blockers": blockers, "skipped": sorted(skip), "errors": errors, "own_pass_cuts": own_cuts,
        "timeline": a.timeline, "checks": rows}, indent=1, default=str), encoding="utf-8")
    sys.exit(1 if blockers or errors else 0)


if __name__ == "__main__":
    main()
