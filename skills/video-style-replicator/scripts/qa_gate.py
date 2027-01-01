#!/usr/bin/env python3
"""
qa_gate.py - the ONE post-render command of the delivery gate (references/editing-qa.md).

    python qa_gate.py FINAL.mp4 --project DIR [--timeline TIMELINE.json] [--out DIR]
                      [--designed designed.json] [--skip frame_scan,audio] [--jobs 4]
                      [--vignette-free PRE_LOOK.mp4] [--voice VO.wav --music MUSIC_DUCKED.wav [--sfx SFX.wav]]
                      [--priority idle|below|normal]

It runs every automatic check of the RENDERED film, at below-normal priority (VSR_PRIORITY; Windows efficiency-mode throttling off),
CPU only: ffmpeg + numpy, no browser, no GPU. The existing scanners are called as they are, never copied:

  qa_gate.py render-scan   flash, shape, gpu-filter (source check of --project), frozen > 6 s (warning)       gate 1, 4
  qa_gate.py loop-scan     loops / repeats and short freezes inside a shot (skipped when the script is absent)  gate 3
                   (re-checked here: a loop stays a blocker only as a real replay, >= 1 s back in a moving shot,
                   specific and >= 5 frames long; a freeze only when moving footage stops dead (not a fade, an
                   eased settle or a small moving part) and holds to the cut or is replayed after the pause; loops
                   and freezes in timeline cards are design; the rest are listed as loop_dismissed /
                   freeze_dismissed, look only)
  qa_gate.py frame-scan    flashes, flat slabs, freezedetect, grade pops, micro-shots, short freezes, edge bands gate 1-4, 6, 12
                   (its edge bands block only where the own pass confirms one; the rest: edge_band_unconfirmed, look)
                   (pure Python, the slowest: about 1 s per second of film; it runs in parallel)
  qa_gate.py cut-strips    sheets of frames -2..+3 around every cut, for the by-eye pass (a sheet count, not a check)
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
                   music_level measured from stems (--voice + --music after ducking, the mix's --stems): EBU
                              R128 short-term loudness of the music while the voice speaks, per 10 s block;
                              blocks when < 15 dB under (target 18-22); music_drift > 3 dB from the median and
                              music_quiet > 28 dB under are look. sfx_level (--sfx): an effect louder than
                              the voice >= 0.3 s while it speaks blocks; sfx_near_voice (within 4 dB) look.
                              Without stems: "NOT MEASURED", plus music_level_est from the mix (look)    gate 24
  qa_gate.py motion-scan   move_judder: per shot, frame-to-frame zoom / x / y from tracked features: OUR move held in a
                   regular pattern (on twos) or in steps while the footage plays, and the content frozen
                   under a camera move before the cut (frozen_end); blocking on footage shots with a
                   timeline, look without; move_judder_card, move_hitch_minor and speed_step are look.
                   Holds where the content repeats (the source's 24/25 fps in 30) are the source's cadence:
                   never a defect, a hidden source_cadence row (JSON only)                          gate 11
  qa_gate.py halo-scan     halo: a colour cast or key-colour fringe in the ring round an insert on its entrance
                   frames (timeline devices / inserts, or detected pop-ins); blocking with a timeline        gate 20
                   stutter    per footage shot: a regular duplicate-frame pattern (24/25 fps in 30) or
                              >= 30 % near-duplicates (normalize_clips.dup_profile): the source's cadence,
                              never a blocker; JSON detail only, not in the table                       gate 11
  --timeline       title_readability  check title and closing copy at phone size on the encoded film   gate 8
                   read_time, card_build, source_window, source_repeat, linger, device_repeat,
                   entrance_variety (only the checks whose fields the timeline carries)              gate 3, 8, 9, 15,
                                                                                                      16, 19, 21
                   unplanned_cut  a clear shot change (calm frames on both sides) inside a footage shot, not
                              within 1.5 frames of a planned cut (shot starts + "cuts"), that leaves < 0.75 s
                              of a picture before or after it (segment_s): a stray piece of another source
                              scene. Designed transitions (0.7 s), "fx" times and "montage": true shots are
                              excused. Look rows: cut_in_shot (both pieces >= 0.75 s: a split missing from
                              the timeline or the source's own edit), cut_timing (a planned cut 2 frames off),
                              cut_in_card (a hard change inside a card / device shot)                    gate 2
                   stray_frame two clear changes < 2.5 frames apart                                     gate 2
                   lead_in    first 0.6 s of each footage shot flat: an empty frame, a fade, a title (source.py lead-in; look)    gate 14
                   reframe    the subject off the middle 60 % on a footage shot's first, middle or last
                              frame (reframe.py; look)                                            gate 10
  Without --timeline the project's timeline.json (the builder's as-built timeline) is used when it exists. With no
  timeline at all, unplanned_cut, lead_in and reframe are skipped, short_shot lists every segment < 1 s between two
  clear cuts (look at each: a stray piece of another shot is a blocker) and the verdict is never a delivery pass.
  After a FAIL with black or frozen hits: qa_gate.py doctor says why, and which parts to render again.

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
   "designed": "why",          (a shot that is short on purpose, 3+ words; short_shot blocks the others under the
                                reference's minimum hold: 0.6 s, or 40 % of its median shot when that is shorter)
   "device": "phone", "look": "grey-bg",
   "entrance": "slide_l",
   "texts": [{"text": "MAY 2019", "start": 41.3, "end": 43.0, "kind": "title | headline | label | card | list | place"}],
   "builds": [41.5, 42.0, 42.6],                                     (entrance times of a card's items)
   "speed": 1.0,               (< 1 = the clip is slowed; render_doctor uses it)
   "fx": [42.0],               (film times of planned jumps inside the shot: punch-in, flash; or "move": {"events":
                                [{"t": s from the shot start}]})
   "montage": false}           (a deliberate montage beat: its inner cuts are planned)
Top level also: "cuts": [film times of planned cuts that are not shot starts], "fx": [film times],
"style": "path/to/style.json" (the device rates per minute: device_repeat then also caps each device at 1.5x the
reference's rate, so a counter does not land on every number).
"""
import sys as _sys  # noqa: E402
import math  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))   # helper modules live in scripts/lib
import frontdoor  # noqa: E402  (shared CPU priority + sub-commands)
if __name__ == "__main__":
    frontdoor.start("qa_gate.py", frontdoor.QA, "FINAL.mp4 --project DIR --timeline T.json   (the post-render gate)")
import argparse
import json
import os
import re
import statistics
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np

import priority  # noqa: E402  (scripts/lib: the shared CPU priority)
import sources  # noqa: E402  (scripts/lib: the original video of a clip)

HERE = Path(__file__).resolve().parent
LIB = HERE / "lib"
sys.path.insert(0, str(HERE))
OVL = 0.067                       # the builder's overlap at hard cuts


# ------------------------------------------------------------------------------------------------------- utilities
# A lib scanner (frame_scan, loop_scan, render_scan, cut_strips) starts its own ffmpeg. Run bare, that ffmpeg inherits
# the below-normal class but not the "efficiency mode off" switch, and Windows 11 then throttles it: measured 2026-12-21,
# a below-normal process ran a CPU loop 22x slower than unthrottled (29.8 s vs 1.35 s) with the CPU at 23 % load, and
# the scans of a 10-min film crawled for minutes at ~0 CPU. So each scanner starts through priority.apply(), which
# lowers and unthrottles it and every child it starts; the script then runs as __main__ with its own arguments.
_BOOT = ("import sys, runpy; sys.path.insert(0, sys.argv[1]); import priority; priority.apply(); "
         "s = sys.argv[2]; sys.argv = sys.argv[2:]; "
         "runpy.run_path(s, run_name='__main__')")
PY_LIB = [sys.executable, "-c", _BOOT, str(LIB)]


def lower_priority(level=None):
    """the shared level (priority.py): below normal by default, efficiency-mode throttling off, children follow.
    priority.apply lowers the children but not this process on Windows (its SetPriorityClass call passes the
    pseudo-handle as a 32-bit int and fails silently): it is set here again with the right types. A process left at
    normal starves its own below-normal scanners (measured: 12 section scans stalled for minutes)."""
    lv = priority.apply(level)
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.WinDLL("kernel32")
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            k32.SetPriorityClass.argtypes = (wintypes.HANDLE, wintypes.DWORD)
            k32.SetPriorityClass(k32.GetCurrentProcess(), priority.LEVELS[lv][0])
        except Exception:                                       # noqa: BLE001
            pass
    return lv


def quiet_ocr_threads(n=2):
    """RapidOCR's onnxruntime sessions take every core and spin while they wait: several engines at once burn the CPU
    the scans need. Each new session here: n threads, no spinning (the same results)."""
    try:
        import onnxruntime as ort
        import rapidocr_onnxruntime.utils as ru
        base = ort.SessionOptions

        def opts():
            so = base()
            so.intra_op_num_threads = n
            so.inter_op_num_threads = 1
            so.add_session_config_entry("session.intra_op.allow_spinning", "0")
            return so
        ru.SessionOptions = opts
        from ocr_compat import _two_threads
        _two_threads()
    except Exception:                                           # noqa: BLE001  (rapidocr 2.x / 3.x: left as it is)
        pass


def _worker_init():
    lower_priority()


def run(cmd, **kw):
    """a child at the shared level (priority.apply patches subprocess for every child, unthrottled)"""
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
    cmd = [*PY_LIB, str(LIB / "render_scan.py"), str(video), "--out", str(d)]
    if project:
        cmd += ["--project", str(project)]
    p = run(cmd, capture_output=True, text=True)
    (out / "render_scan.log").write_text(p.stdout + p.stderr, encoding="utf-8")
    return render_rows(json.loads((d / "render_scan.json").read_text(encoding="utf-8")))


def render_rows(j):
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
    p = run([*PY_LIB, str(LIB / "loop_scan.py"), str(video)], capture_output=True, text=True)
    (out / "loop_scan.json").write_text(p.stdout, encoding="utf-8")
    return loop_rows(parse_json_out(p.stdout))


def loop_rows(j):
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
    cmd = [*PY_LIB, str(LIB / "frame_scan.py"), str(video)]
    if designed_file:
        cmd += ["--designed", str(designed_file)]
    p = run(cmd, capture_output=True, text=True)
    (out / "frame_scan.json").write_text(p.stdout, encoding="utf-8")
    return frame_rows(parse_json_out(p.stdout))


def frame_rows(j):
    """gate rows from frame_scan's JSON (one run, or the sections merged)"""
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
    p = run([*PY_LIB, str(LIB / "cut_strips.py"), str(video), str(d)], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr.strip()[-400:])
    m = re.search(r"(\d+) frames (\d+) cuts", p.stdout)
    sheets = sorted(str(x) for x in d.glob("cuts_*.jpg"))
    return [dict(check="cut_sheets", gate="by eye", source="cut_strips", count=len(sheets), blocker=False,
                 hits=[], note=f"{m.group(2) if m else '?'} cuts on {len(sheets)} sheets in {d}")]


# ------------------------------------------------------------- speed: the film in sections, scanned in parallel
# The whole-film scanners (frame_scan, loop_scan, render_scan) run on SECTIONS of the film at once: stream-copied
# pieces (no re-encode: the decoded frames are bit-identical) that start on a keyframe, each with a core (the shots it
# reports) and context around it (PAD_BEFORE / PAD_AFTER s), so every detector sees the same frames around a hit as in
# one whole-film run. A hit is kept by the one section whose core holds it. Cores start on shot starts (the timeline's,
# else keyframes, which x264 puts on cuts). motion_scan and halo_scan take a time range natively; lead_in, reframe and
# the title OCR run per shot / per line in parallel.
PAD_BEFORE = 12.0                 # s of context before a core: grade pops (2 s after a cut), loop jump-backs (2 shots)
PAD_AFTER = 4.0                   # s after: freezedetect needs 2.5 s past a freeze start
MIN_SECTION = 20.0                # s: shorter cores cost more in start-up than they save


def default_jobs():
    """$VSR_JOBS when set (a busy PC: VSR_JOBS=4 keeps at most 4 decoders), else 3/4 of the CPU threads, max 12"""
    env = os.environ.get("VSR_JOBS", "").strip()
    if env.isdigit() and int(env) > 0:
        return int(env)
    return max(2, min(12, (os.cpu_count() or 4) * 3 // 4))


def keyframes(video):
    """keyframe times from the packet index (no decode)"""
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags",
               "-of", "csv=p=0", str(video)], capture_output=True, text=True).stdout
    ks = []
    for line in out.splitlines():
        p = line.split(",")
        if len(p) >= 2 and "K" in p[1]:
            try:
                ks.append(float(p[0]))
            except ValueError:
                pass
    return sorted(ks) or [0.0]


def plan_sections(spans, starts, n, fps, min_len=MIN_SECTION):
    """cores [(a, b)] covering the spans, about total / n long each, cut on the given shot starts"""
    total = sum(b - a for a, b in spans)
    target = max(min_len, total / max(1, n))
    starts = sorted(starts)
    out = []
    for a, b in spans:
        cur = a
        while b - cur > 1.5 * target:
            want = cur + target
            cands = [s for s in starts if cur + 0.5 * target <= s <= cur + 1.5 * target]
            cut = min(cands, key=lambda s: abs(s - want)) if cands else round(want * fps) / fps
            out.append((cur, cut))
            cur = cut
        out.append((cur, b))
    return out


def make_sections(video, cores, dur, fps, kfs, folder):
    """one stream-copied .mkv per core, from the keyframe at or before core start - PAD_BEFORE to core end + PAD_AFTER.
    Matroska has no edit list, so the piece decodes from that keyframe: frame k of the piece = film frame
    round(off * fps) + k, off = the keyframe's time."""
    folder.mkdir(parents=True, exist_ok=True)
    secs = []
    for i, (a, b) in enumerate(cores):
        off = max([k for k in kfs if k <= max(0.0, a - PAD_BEFORE) + 1e-4] or [0.0])
        end = min(dur + 1.0, b + PAD_AFTER)
        f = folder / f"sec{i:02d}.mkv"
        # seek half a frame past the keyframe: the demuxer lands on that keyframe, never the one before
        run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{off + 0.5 / fps:.6f}", "-i", str(video),
             "-t", f"{end - off:.6f}", "-map", "0:v:0", "-c", "copy", "-avoid_negative_ts", "make_zero", str(f)],
            capture_output=True, check=True)
        secs.append({"i": i, "core": (a, b), "file": f, "off": off})
    return secs


def _t_of(x):
    return x["t"] if isinstance(x, dict) else x


def _in_core(t, core):
    return isinstance(t, (int, float)) and core[0] - 1e-6 <= t < core[1] - 1e-6


def sec_frame_scan(sec, designed_file):
    cmd = [*PY_LIB, str(LIB / "frame_scan.py"), str(sec["file"]), "--offset", f"{sec['off']:.6f}"]
    if designed_file:
        cmd += ["--designed", str(designed_file)]
    return parse_json_out(run(cmd, capture_output=True, text=True).stdout)


def sec_loop_scan(sec):
    p = run([*PY_LIB, str(LIB / "loop_scan.py"), str(sec["file"]), "--offset", f"{sec['off']:.6f}"],
            capture_output=True, text=True)
    return parse_json_out(p.stdout)


def sec_render_scan(sec, out, project):
    d = out / "render_scan" / f"s{sec['i']:02d}"
    cmd = [*PY_LIB, str(LIB / "render_scan.py"), str(sec["file"]), "--out", str(d)]
    if project:
        cmd += ["--project", str(project)]
    p = run(cmd, capture_output=True, text=True)
    j = json.loads((d / "render_scan.json").read_text(encoding="utf-8"))
    j["_log"] = p.stdout + p.stderr
    return j


def merge_frame_scan(parts, fps=30.0):
    """[(section, frame_scan JSON)] -> one JSON in film time (each hit from the section whose core holds it)"""
    m, other = {"frames": 0, "sections": len(parts)}, 0
    blk = {k for k, v in FRAME_SCAN_KEYS.items() if v[2]}
    for sec, j in parts:
        known = 0
        for key, val in j.items():
            if not isinstance(val, list):
                continue
            known += len(val) if key in blk else 0
            m.setdefault(key, []).extend(x for x in val if _in_core(_t_of(x), sec["core"]))
        other += max(0, int(j.get("blocking", known)) - known)
        m["frames"] += int(round((sec["core"][1] - sec["core"][0]) * fps))
    m["other_blocking"] = other
    for key, val in m.items():
        if isinstance(val, list):
            val.sort(key=lambda x: _t_of(x))
    m["blocking"] = sum(len(v) for k, v in m.items() if k in blk and isinstance(v, list)) + other
    return m


def merge_loop_scan(parts):
    m = {"loops": [], "freezes": [], "sections": len(parts)}
    for sec, j in parts:
        m["loops"] += [x for x in j.get("loops", []) if _in_core(x["t"], sec["core"])]
        m["freezes"] += [x for x in j.get("freezes", []) if _in_core(_t_of(x), sec["core"])]
    m["loops"].sort(key=lambda x: x["t"])
    m["freezes"].sort(key=_t_of)
    m["blocking"] = len(m["loops"]) + len(m["freezes"])
    return m


def merge_render_scan(parts):
    """render_scan reports section time: shifted by the section's offset. A frozen stretch (> 6 s) is kept by the
    section whose core holds its END (a run is only reported once it ends; the next section sees its start in its
    context); its start is marked when it began before that section's piece."""
    m = {"flash": [], "shape": [], "frozen": [], "gpu_filter": [], "sections": len(parts)}
    for sec, j in parts:
        o = sec["off"]
        for k in ("flash", "shape"):
            for x in j.get(k, []):
                x = dict(x, t=round(x["t"] + o, 3))
                if _in_core(x["t"], sec["core"]):
                    m[k].append(x)
        for x in j.get("frozen", []):
            x = dict(x, t0=round(x["t0"] + o, 2), t1=round(x["t1"] + o, 2))
            if _in_core(x["t1"], sec["core"]):
                if x["t0"] <= o + 0.05 and o > 0:
                    x["t0_note"] = "began before this section's piece: earlier"
                m["frozen"].append(x)
        m["gpu_filter"] += j.get("gpu_filter", [])
        m.setdefault("video", j.get("video"))
    for k in ("flash", "shape"):
        m[k].sort(key=lambda x: x["t"])
    m["frozen"].sort(key=lambda x: x["t0"])
    gb = [g for g in m["gpu_filter"] if g.get("sev") == "blocker"]
    m["blockers"] = {"flash": len(m["flash"]), "shape": len(m["shape"]), "gpu-filter": len(gb)}
    m["warnings"] = {"frozen": len(m["frozen"]), "filter-to-check": len(m["gpu_filter"]) - len(gb)}
    return m


def _motion_sec(video, timeline, t0, t1, out):
    """a process-pool worker: motion_scan over [t0, t1) (its shots lie wholly inside: cores start on shot starts)"""
    lower_priority()
    import motion_scan
    return motion_scan.scan(video, timeline, t0, t1, out=out, sheets=True)


def _halo_sec(video, timeline, t0, t1, out):
    lower_priority()
    import halo_scan
    return halo_scan.scan(video, timeline, t0=t0, t1=t1, out=out)


SLOTS = None      # main(): a semaphore of --jobs slots; every decoding task (scanner subprocess, pool worker) holds one


def held(fn):
    """fn run while it holds one of the --jobs slots (so at most --jobs decoders run at once, whatever the mix)"""
    def run(*a, **k):
        if SLOTS is None:
            return fn(*a, **k)
        with SLOTS:
            return fn(*a, **k)
    return run


def pool_submit(pool, fn, *a):
    """pool.submit once a slot is free (taken here, given back when the worker's task ends)"""
    if SLOTS is None:
        return pool.submit(fn, *a)
    SLOTS.acquire()
    try:
        f = pool.submit(fn, *a)
    except BaseException:
        SLOTS.release()
        raise
    f.add_done_callback(lambda _f: SLOTS.release())
    return f


def motion_parallel(video, timeline, secs, out, pool, dur):
    import motion_scan
    futs = [(s, pool_submit(pool, _motion_sec, str(video), timeline, s["core"][0],
                            None if s["core"][1] >= dur - 1e-3 else s["core"][1],
                            str(out / "motion_scan" / f"s{s['i']:02d}"))) for s in secs]
    hits, with_tl = [], bool(timeline)
    for s, f in futs:
        h, with_tl = f.result()
        hits += h
    hits.sort(key=lambda h: h["t"])
    (out / "motion_scan").mkdir(parents=True, exist_ok=True)
    (out / "motion_scan" / "motion_scan.json").write_text(json.dumps(
        {"video": str(video), "sections": len(secs), "timeline": with_tl, "hits": hits,
         "sheets": "per section: motion_scan/sNN/motion_*.png"}, indent=1), encoding="utf-8")
    return motion_scan.gate_rows(hits, with_tl)


def halo_parallel(video, timeline, secs, out, pool, dur):
    import halo_scan
    if not timeline:                       # events found in the film itself: one pass (pop-ins need the frames before)
        return halo_rows(video, timeline, out)
    futs = [pool_submit(pool, _halo_sec, str(video), timeline, s["core"][0],
                        None if s["core"][1] >= dur - 1e-3 else s["core"][1], str(out / "halo_scan" / f"s{s['i']:02d}"))
            for s in secs]
    hits, n, notes = [], 0, {}
    for f in futs:
        h, k, nt = f.result()
        hits += h
        n += k
        for a_, b_ in nt.items():
            notes[a_] = notes.get(a_, 0) + b_
    hits.sort(key=lambda h: h["t"])
    (out / "halo_scan").mkdir(parents=True, exist_ok=True)
    (out / "halo_scan" / "halo_scan.json").write_text(json.dumps(
        {"video": str(video), "entrances": n, "hits": hits, "not_flagged": notes,
         "pictures": "per section: halo_scan/sNN/halo_*.png"}, indent=1, default=str), encoding="utf-8")
    return halo_scan.gate_rows(hits, n, notes, bool(timeline))


# ------------------------------------------------------------------------------------- own pass: edges + micro-shots
def _decode_gray(video, W=640, H=360, f0=0, n=None, fps=30.0, hw=None):
    """grey frames [f0, f0 + n) of the video (all when n is None). The seek is frame-exact (input -ss half a frame
    before f0, decoded from the keyframe before it); hw="cuda" decodes on the GPU (NVDEC): bit-identical frames, the
    CPU only scales"""
    seek = ["-ss", f"{(f0 - 0.5) / fps:.6f}"] if f0 > 0 else []
    cnt = ["-frames:v", str(int(n))] if n is not None else []
    hwa = ["-hwaccel", hw] if hw else []
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error"] + hwa + seek + ["-i", str(video)] + cnt +
                         ["-an", "-vf", f"scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE)
    n = W * H
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(H, W).astype(np.float32)
    p.stdout.close()
    p.wait()


def _own_feats(video, f0, n, fps, hw, want_bands, want_main=True):
    """the own pass's per-frame data of frames [f0, f0 + n): every value depends on its frame alone, so the film can
    be cut into ranges decoded in parallel and joined, bit-identical to one decode. (A worker of the process pool.)"""
    lower_priority()
    smalls, lum, contrast, flat_share, bands = [], [], [], [], []
    for f in _decode_gray(video, f0=f0, n=n, fps=fps, hw=hw):
        if want_main:
            smalls.append(f.reshape(36, 10, 64, 10).mean(axis=(1, 3)))
            lum.append(float(f.mean()))
            contrast.append(float(f[72:288, 96:544].std()))
        if want_bands:
            flat_share.append(float((f.std(axis=1) < 3).mean()))
            bands.append(frame_bands(f))
    return {"smalls": np.stack(smalls) if smalls else np.zeros((0, 36, 64), np.float32), "lum": lum,
            "contrast": contrast, "flat_share": flat_share,
            "bands": np.asarray(bands, np.int32).reshape(-1, 4, 3)}


def own_features(video, fps, nframes, pool, jobs, hw=None, bands_video=None):
    """the own pass's per-frame data, decoded in `jobs` frame ranges in parallel (pool: a process pool, or None for
    one decode in this process)"""
    def ranges(N):
        k = max(1, min(jobs, N // 300 or 1))
        cuts = [round(i * N / k) for i in range(k + 1)]
        return [(a, (b - a) if i < k - 1 else None) for i, (a, b) in enumerate(zip(cuts, cuts[1:]))]
    def gather(path, want_bands, want_main):
        parts = ranges(nframes) if pool is not None and nframes else [(0, None)]
        if len(parts) == 1:
            res = [held(_own_feats)(path, 0, None, fps, hw, want_bands, want_main)]
        else:
            res = [f.result() for f in [pool_submit(pool, _own_feats, str(path), a, n, fps, hw, want_bands, want_main)
                                        for a, n in parts]]
        out = {k: [] for k in ("lum", "contrast", "flat_share")}
        for r in res:
            for k in out:
                out[k] += r[k]
        out["smalls"] = [x for r in res for x in r["smalls"]]
        out["bands"] = [tuple(tuple(int(v) for v in e) for e in fr) for r in res for fr in r["bands"]]
        return out
    d = gather(video, not bands_video, True)
    if bands_video:
        b = gather(bands_video, True, False)
        d["bands"], d["flat_share"] = b["bands"], b["flat_share"]
    return d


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


def foreign(sm, md, c1, c2):
    """frames c1..c2-1 are a picture of neither side: calm on both sides (a whip, a slide, a time lapse changes on every frame) and no
    mix of the two (a short dissolve). By eye on a finished film 29 of 29 stray pieces without these two tests were dissolves, whips and time lapses"""
    if c1 < 5 or c2 + 5 > len(sm) or max(np.max(md[c1 - 3:c1]), np.max(md[c2 + 1:c2 + 4])) > 14:
        return False
    A, C = sm[c1 - 1], sm[c2]
    span = C - A
    size = float((span * span).sum())
    for k in range(c1, c2):
        d = min(np.abs(sm[k] - A).mean(), np.abs(sm[k] - C).mean())
        u = float(((sm[k] - A) * span).sum()) / size if size else 0.0
        if d > 14 and not (0 < u < 1 and np.abs(sm[k] - A - u * span).mean() < .45 * d):
            return True
    return False


GROW = 20                          # rows (60 px at 1080p): a margin that goes on past this within half a second is the picture
                                   # shrinking on purpose (into a screen, a player, a card); a drift stays a few pixels wide


def own_pass(video, fps, designed, bands_video=None, feats=None):
    """one decode at 640x360 grey: shot changes, micro-shots, edge bands, and the per-frame data of the plan checks
    (luma, centre contrast, difference to the previous frame). bands_video: a vignette-free render of the same film
    (same frames) to read the edge bands from instead. feats: that per-frame data already decoded (own_features:
    in parallel frame ranges)"""
    if feats is None:
        feats = own_features(video, fps, None, None, 1, None, bands_video)
    smalls, lum, contrast = feats["smalls"], feats["lum"], feats["contrast"]
    bands, flat_share = list(feats["bands"]), list(feats["flat_share"])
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
        if before < 0.5 * md[c1] and after < 0.5 * md[c2] and foreign(smalls, md, c1, c2):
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
                    far = max((seg[x][e][2] or seg[x][e][0]) for x in range(i, min(L, i + int(fps / 2) + 1)))
                    (static if far >= GROW else hits).append({"t": round((s0 + i - run_ + 1) / fps, 2), "edge": edges[e], "kind": "shrinks" if far >= GROW else "appears",
                                                              "px_1080": round(max(far, seg[i][e][0]) * 3), "shot_s": round(L / fps, 2)})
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


FREEZE_FADE = 0.005        # change left once each frame is normalised (mean 0, std 1), per unit of raw change: a fade
                           # or a brightness ramp leaves ~0.001, moving footage 0.02-0.04 (test film)
FREEZE_SETTLE = 0.3        # the last 3 frames before the hold move < 0.3x the 12 before: the motion eased out
FREEZE_LOCAL = 0.2         # < 20 % of the 64x36 cells changed over the 8 frames before the hold: a counter, a page flip


def freeze_why(k, data, fps):
    """None when a freeze is the defect a viewer sees (footage stopping dead mid-motion, held to the cut, or paused then
    replayed); else why it is dismissed. Tuned by eye on a test film: 4 of 4 real freezes (a clip that ran out, 0.3-1 s
    before the cut) kept; 5 of 5 false ones (cards fading in, a calendar page that lands, a number counter that stops)
    dismissed, and the false calendar hold of another version too."""
    # (md, smalls: the own pass's 64x36 grey frames; k: the frame loop_scan reported)
    sm, md, N, cuts = data["smalls"], data["md"], data["N"], set(data["cuts"])
    j = min(max(2, k), N - 2)
    while j > 14 and md[j] < 0.25:                         # the last moving frame
        j -= 1
    if j <= 14:
        return None
    z = lambda x: (x - x.mean()) / (x.std() + 1e-3)
    raw = float(np.median(md[j - 8:j + 1]))
    nd = float(np.median([np.abs(z(sm[i]) - z(sm[i - 1])).mean() for i in range(j - 8, j + 1)]))
    if raw > 0 and nd / raw < FREEZE_FADE:
        return "a fade / brightness change that stops (design)"
    last, prev = float(np.median(md[j - 2:j + 1])), float(np.median(md[j - 14:j - 2]))
    tail = md[j - 3:j + 1]
    eased = all(tail[i + 1] <= 1.05 * tail[i] for i in range(3)) and tail[3] < 0.4 * tail[0]
    if (prev > 0 and last < FREEZE_SETTLE * prev) or eased:
        return "the motion eases out before the hold (a settle, not a clip running out)"
    if float((np.abs(sm[j] - sm[j - 8]) > 4).mean()) < FREEZE_LOCAL:
        return "only a small part of the picture moved (a counter, a page, a cursor): design"
    e = j + 1
    while e < N - 1 and md[e] < 0.6:                       # the end of the hold
        e += 1
    def ncc(x, y):
        x = x - x.mean(); y = y - y.mean()
        return float((x * y).sum() / np.sqrt((x * x).sum() * (y * y).sum() + 1e-6))
    # held to the cut, or to a transition (a cut within 0.7 s, or a dissolve: 0.7 s later the picture is another one)
    if e >= N - 2 or any(e - 1 <= c <= e + 20 for c in cuts) or ncc(sm[min(N - 1, e + 20)], sm[j + 1]) < 0.5:
        return None
    s0 = max([c for c in cuts if c <= j] or [0])
    for q in range(e, min(N, e + 15)):                    # paused, then the same footage again
        if any(_small_diff(sm[q], sm[p]) < 2.0 for p in range(s0, max(s0, j - 9))):
            return None
    return "the picture pauses, then goes on with new motion (the source's own pause)"


def confirm_bands(rows):
    """frame_scan's edge bands (any dark band at an edge) stay blockers only where the own pass (a band that appears
    mid-shot and widens from the edge, or letterbox bars) saw one within 0.3 s; the rest go to a look row. On a test
    film the own pass caught all 5 real bands; frame_scan's unconfirmed bands were dark game UI and dark set edges
    (6 of 6 false by eye)."""
    own = [r for r in rows if r["check"] in ("edge_band", "edge_band_static") and r.get("source") == "qa_gate"]
    ts = [h["t"] if isinstance(h, dict) else h for r in own for h in r["hits"] if not (isinstance(h, dict) and h.get("kind") == "shrinks")]
    out = []
    for r in rows:
        if r["check"] == "edge_band" and r.get("source") == "frame_scan" and r["count"]:
            t_of = lambda h: h["t"] if isinstance(h, dict) else h
            keep = [h for h in r["hits"] if any(abs(t_of(h) - t) <= 0.3 for t in ts)]
            rest = [h for h in r["hits"] if h not in keep]
            out.append(dict(r, count=len(keep), hits=keep))
            if rest:
                out.append(dict(check="edge_band_unconfirmed", gate=r["gate"], source="frame_scan", count=len(rest),
                                blocker=False, hits=rest, note="a dark edge the own band pass did not confirm: look"))
            continue
        out.append(r)
    return out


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
        if r["check"] == "short_freeze" and r["count"]:        # the same questions as for a long freeze
            why = [(h, "inside a card / graphic shot of the timeline" if in_card(_t_of(h)) else freeze_why(int(round(_t_of(h) * fps)), data, fps)) for h in r["hits"]]
            keep = [h for h, w in why if not w]
            out.append(dict(r, count=len(keep), hits=keep))
            if len(keep) < len(why):
                out.append(dict(check="short_freeze_dismissed", gate=r["gate"], source="qa_gate", count=len(why) - len(keep), blocker=False,
                                hits=[{"t": _t_of(h), "why": w} for h, w in why if w], note="a graphic that settles, a game's own stop: look"))
            continue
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
            if r["check"] == "freeze":
                why = freeze_why(k, data, fps)
                if why:
                    drop.append({"t": t, "why": why})
                else:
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


def card_bars(rows, shots):
    """bars above and below a scene without footage (a title card, a page) are its layout: look. On footage they stay blockers"""
    card = [(c["start"], c["end"]) for c in scenes_of(shots) if not c.get("src") and c.get("device") and c["device"] not in PLAIN]
    out = []
    for r in rows:
        own = [h for h in r["hits"] if h.get("kind") == "bars" and any(a - .05 <= h["t"] < b for a, b in card)] if r["check"] == "edge_band" and r.get("source") == "qa_gate" else []
        out.append(dict(r, count=r["count"] - len(own), hits=[h for h in r["hits"] if h not in own]) if own else r)
        if own:
            out.append(dict(check="edge_band_card", gate=r["gate"], source=r["source"], count=len(own), blocker=False, hits=own, note="the bars of a card's own layout: look"))
    return out


def own_colour(rows):
    """a "fringe" whose ring hardly changes colour (a cast under 4 levels, less than a twelfth of the ring in key colour would give) is the
    insert's own green or blue, a game or a lawn: look"""
    out = []
    for r in rows:
        weak = [h for h in r["hits"] if h.get("kind") == "fringe" and h.get("cast", 9) < 4] if r["check"] == "halo" and r["blocker"] else []
        out.append(dict(r, count=r["count"] - len(weak), hits=[h for h in r["hits"] if h not in weak]) if weak else r)
        if weak:
            out.append(dict(check="halo_own_colour", gate=r["gate"], source=r["source"], count=len(weak), blocker=False, hits=weak,
                            note="the insert itself is green or blue and its edge adds no colour: look"))
    return out


DESIGNED_EXCUSE = {("grade_pop", "frame_scan"), ("creep_jitter", "motion_scan")}


def excuse_designed(rows, designed, fx):
    """a grade pop or a creep-jitter inside a designed transition (from 0.1 s before its start to DESIGNED_SPAN after:
    a whip's brightness jump and its ease-out) is that transition, the way micro-shots and unplanned cuts are already
    excused there: moved to a look row <check>_designed. On clip 2 both blockers of this kind (17.87 s, 17.97 s) sat in
    the designed whip at 17.77 s and were dismissed by eye."""
    out = []
    for r in rows:
        if (r["check"], r.get("source")) not in DESIGNED_EXCUSE or not r["count"]:
            out.append(r)
            continue
        inside = lambda t: isinstance(t, (int, float)) and (any(-0.1 <= t - d <= DESIGNED_SPAN for d in designed)
                                                            or any(-0.05 <= t - f <= 0.2 for f in fx))
        keep = [h for h in r["hits"] if not inside(_t_of(h))]
        moved = [h for h in r["hits"] if inside(_t_of(h))]
        out.append(dict(r, count=len(keep), hits=keep, blocker=r["blocker"] and bool(keep) if r["check"] == "creep_jitter"
                        else r["blocker"]))
        if moved:
            out.append(dict(check=r["check"] + "_designed", gate=r["gate"], source=r["source"], count=len(moved),
                            blocker=False, hits=moved, note="inside a designed transition (whip, flash): look"))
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
        for e in moments(mv.get("events")) + moments(s.get("events")):
            out.append(s["start"] + e)
    return out


def moments(ev):
    """the seconds of "events" in every form a scene may write them: [{"t": 1.2}], {"rise": 1.2}, {"rise": {"t": 1.2}}, [1.2], [["rise", 1.2]]"""
    out = []
    for e in ev.values() if isinstance(ev, dict) else ev if isinstance(ev, (list, tuple)) else [ev]:
        e = e.get("t") if isinstance(e, dict) else next((x for x in e if isinstance(x, (int, float))), None) if isinstance(e, (list, tuple)) else e
        if isinstance(e, (int, float)) and not isinstance(e, bool):
            out.append(float(e))
    return out


SHORT_SHOT = 1.0      # s: without a timeline, segments shorter than this between two cuts are listed (look)
STRAY_MAX = 0.75      # s: an unplanned cut in a footage shot leaving less than this of a picture is a stray piece
                      # (8 of 8 by-eye strays measured 0.2-0.67 s; a 0.8 s field shot was borderline, left to look;
                      # planned splits sit >= 1.4 s from the shot's ends)
CUT_TIMING = 2.5 / 30  # s: an unplanned cut this close to a planned cut is the planned cut, a frame or two off


def cut_plan_checks(data, fps, shots, meta, designed):
    """single black frames (always); with a timeline, every shot change of the render compared with the planned cuts:
    unplanned_cut = a change not within 1.5 frames of a planned cut (a cut inside the source window, a jump);
    stray_frame = two changes < 2.5 frames apart (a frame of another scene). Designed transitions, planned fx and shots
    marked "montage": true are excused."""
    lum, N = data["lum"], data["N"]
    blk = [round(k / fps, 3) for k in range(1, N - 1) if lum[k] < 20 and lum[k - 1] > 35 and lum[k + 1] > 35]
    rows = [dict(check="black_frame", gate="1", source="qa_gate", count=len(blk), blocker=True, hits=blk)]
    md, cuts = data["md"], data["cuts"]
    calm = lambda k, r=0.35: (k >= 4 and k + 5 <= N and float(np.median(md[k - 4:k])) < r * md[k]
                              and float(np.median(md[k + 1:k + 5])) < r * md[k])
    if not shots:
        # without a plan every short segment is a candidate: < SHORT_SHOT s between two clear cuts (a source's own
        # cut taken into the window leaves its first or last fraction of a second on screen). Look only: a fast
        # montage is legitimate, only the timeline can tell.
        clear = [k for k in cuts if calm(k, 0.5)]
        short = [{"t": round(a_ / fps, 3), "to": round(b_ / fps, 3), "segment_s": round((b_ - a_) / fps, 2)}
                 for a_, b_ in zip(clear, clear[1:]) if 2.5 <= b_ - a_ < SHORT_SHOT * fps
                 and not any(-0.1 <= a_ / fps - d <= DESIGNED_SPAN for d in designed)]
        rows.append(dict(check="short_shot", gate="2", source="qa_gate", count=len(short), blocker=False, hits=short,
                         note="NO TIMELINE: segments < 1 s between two cuts; look at each (a stray piece of another "
                              "shot blocks); with --timeline an unplanned cut blocks on its own"))
        return rows
    tol = 1.5 / fps
    planned = sorted({s["start"] for s in shots[1:]} | {float(x) for x in meta.get("cuts", [])})
    fx = fx_times(shots, meta)
    montage = [(s["start"], s["end"]) for s in shots if s.get("montage") or len(str(s.get("one_shot") or "").split()) >= 3]      # one_shot: somebody looked, it is one take that jumps (a machine, a flash)
    # only clear changes count: the frames around a change are calm (an explosion, a flash or fast action that changes
    # every frame is not a cut). A stray pair (c1, c2 <= 2 frames apart) is calm before c1 and after c2.
    # (tuned by eye on a test film: a source's own colour flash under a moving camera measured 0.41-0.45, real cuts
    # 0.02-0.33)
    calm_b = lambda k, r=0.35: k >= 4 and float(np.median(md[k - 4:k])) < r * md[k]
    calm_a = lambda k, r=0.35: k + 5 <= N and float(np.median(md[k + 1:k + 5])) < r * md[k]
    times = [k / fps for k in cuts if calm_b(k) and calm_a(k)]
    # a hard cut between two pictures of similar layout and tone keeps a correlation of 0.5-0.7 (a stray couple
    # under a white title measured 0.51): with very calm frames on both sides it is a cut too
    sm = data.get("smalls")
    if sm is not None:
        def _ncc(x, y):
            x = x - x.mean(); y = y - y.mean()
            return float((x * y).sum() / np.sqrt((x * x).sum() * (y * y).sum() + 1e-6))
        times = sorted(set(times) | {k / fps for k in range(4, N - 5) if md[k] > 22 and calm_b(k, 0.2) and calm_a(k, 0.2)
                                     and k not in cuts and _ncc(sm[k], sm[k - 1]) < 0.7})
    pairs = [(a / fps, b / fps) for a, b in zip(cuts, cuts[1:]) if b - a < 2.5 and calm_b(a, 0.5) and calm_a(b, 0.5)]

    def excused(t):
        return (any(-0.1 <= t - d <= DESIGNED_SPAN for d in designed) or any(-0.05 <= t - f <= 0.2 for f in fx)
                or any(a + tol < t < b - tol for a, b in montage))

    def shot_of(t):
        return next((s for s in shots if s["start"] - 1e-3 <= t < s["end"]), {})

    def shot_at(t):
        return shot_of(t).get("id")

    def dip(t):
        """the planned cut opens or closes in black: the piece is black and one side of it fades"""
        k = int(round(t * fps))
        a_ = b_ = next((j for j in (k - 1, k, k + 1) if 0 <= j < N and lum[j] < 6), None)
        if a_ is None:
            return False
        while a_ > 0 and lum[a_ - 1] < 6:
            a_ -= 1
        while b_ < N - 1 and lum[b_ + 1] < 6:
            b_ += 1
        if not any(a_ / fps - STRAY_MAX / 2 <= p <= (b_ + 1) / fps + STRAY_MAX / 2 for p in planned):
            return False
        for side in (lum[max(0, a_ - 12):a_ + 1], lum[b_:b_ + 13][::-1]):      # towards the black: at least 2 steps on the way
            if max(side) > 20 and sum(6 <= v < .85 * max(side) for v in side) >= 2:
                return True
        return False

    import bisect
    unpl, timing, inshot, incard = [], [], [], []
    for t in times:
        i = bisect.bisect_left(planned, t)
        near = min((abs(t - planned[j]) for j in (i - 1, i) if 0 <= j < len(planned)), default=9e9)
        if near > tol and not excused(t):
            # the piece it leaves: to the nearest other change (planned or seen), before or after
            seg = min((abs(x - t) for x in planned + times if abs(x - t) > CUT_TIMING), default=9e9)
            seg = min(seg, near)
            h = {"t": round(t, 3), "shot": shot_at(t), "nearest_planned_s": round(near, 3), "segment_s": round(seg, 2)}
            sh = shot_of(t)
            if sh and not sh.get("src"):
                incard.append(h)                       # a card / device animating: its own design
            elif near <= CUT_TIMING:
                timing.append(h)                       # the planned cut, 1-2 frames off
            elif seg < STRAY_MAX and dip(t):
                incard.append(dict(h, what="a dip to black at a planned cut"))
            elif seg < STRAY_MAX:
                unpl.append(dict(h, what="stray piece of another shot"))
            else:
                inshot.append(h)                       # both pieces >= 0.75 s: a split or the source's own edit
    stray = [{"t": round(a, 3), "to": round(b, 3), "frames": int(round((b - a) * fps)), "shot": shot_at(b)}
             for a, b in pairs if not excused(a) and not excused(b) and (sm is None or foreign(sm, md, int(round(a * fps)), int(round(b * fps))))]
    rows.append(dict(check="unplanned_cut", gate="2", source="qa_gate", count=len(unpl), blocker=True, hits=unpl,
                     note=f"{len(times)} shot changes in the render, {len(planned)} planned cuts; blocks a cut that "
                          f"leaves < {STRAY_MAX} s of another picture inside a footage shot"))
    if inshot:
        rows.append(dict(check="cut_in_shot", gate="2", source="qa_gate", count=len(inshot), blocker=False, hits=inshot,
                         note="an unplanned cut with >= 0.75 s on both sides (a split missing from the timeline, or "
                              "the source's own edit): look"))
    if timing:
        rows.append(dict(check="cut_timing", gate="2", source="qa_gate", count=len(timing), blocker=False, hits=timing,
                         note="a planned cut landing 2 frames early / late: look"))
    if incard:
        rows.append(dict(check="cut_in_card", gate="2", source="qa_gate", count=len(incard), blocker=False, hits=incard,
                         note="a hard change inside a card / device shot (its animation): look"))
    rows.append(dict(check="stray_frame", gate="2", source="qa_gate", count=len(stray), blocker=True, hits=stray))
    return rows


# --------------------------------------------------------------------------------------- stutter (row 11), lead-ins
def stutter_check(data, fps, shots, video=None):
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
    # repeated source frames (24/25 fps footage in the 30 fps film) are the source's cadence: viewers did not see
    # them, at any speed. Never a blocker, not in the table: JSON detail only
    return [dict(check="stutter", gate="11", source="qa_gate", count=len(hits), blocker=False, hidden=True, hits=hits,
                 note="the source's own frame rate (repeated source frames): not a defect, JSON detail only")]


def motion_rows(video, timeline, out):
    """row 11: smoothness of moves per shot (motion_scan.py: judder / on twos / stepped / hitch, speed steps)"""
    import motion_scan
    hits, with_tl = motion_scan.scan(video, timeline, out=out / "motion_scan", sheets=True)
    return motion_scan.gate_rows(hits, with_tl)


def halo_rows(video, timeline, out):
    """row 20: coloured halo / fringe round inserts on their entrance frames (halo_scan.py)"""
    import halo_scan
    hits, n, notes = halo_scan.scan(video, timeline, out=out / "halo_scan")
    return halo_scan.gate_rows(hits, n, notes, bool(timeline))


def lead_in_check(video, shots, jobs=1):
    """the first 0.6 s of every footage shot: flat openings (dark / still noted), for the reviewer (look, not blocking).
    One short seek + decode per shot: `jobs` shots at once"""
    import lead_in
    todo = [s for s in shots if s.get("src") and s["dur"] >= 0.8]
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as ex:
        res = list(ex.map(lambda s: lead_in.open_check(video, s["start"] + 0.02), todo))
    hits = [{"t": round(s["start"], 2), "shot": s.get("id"), "why": r["why"], "luma": r["luma"],
             "contrast": r["contrast"], "motion": r["motion"]} for s, r in zip(todo, res) if r["weak"]]
    return [dict(check="lead_in", gate="14", source="qa_gate", count=len(hits), blocker=False, hits=hits)]


def reframe_rows(video, shots, jobs=1):
    """reframe_check.render_records, `jobs` shots at once (the same records, in film order)"""
    import reframe_check
    todo = [s for s in shots if s.get("src") and s["dur"] >= 0.5]
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as ex:
        res = list(ex.map(lambda s: reframe_check.check_shot(video, s["start"], s["dur"], None, s.get("id")), todo))
    hits = [{"t": round(s["start"], 2), "shot": s.get("id"), "flags": r["flags"]} for s, r in zip(todo, res) if r["flags"]]
    return [dict(check="reframe", gate="10", source="reframe_check", count=len(hits), blocker=False, hits=hits)]


OCR_ONLY = {"uncertain OCR", "expected title not readable as written"}


def title_rows(video, shots, out, jobs=1, strict=False):
    """title_readability.check with the OCR spread over `jobs` threads: see title_scan and title_rows_from"""
    res = title_scan(video, shots, out, jobs)
    return title_rows_from(*res, strict=strict) if res else []


def title_rows_from(nlines, hits, report, strict=False, own=()):
    """A miss that is ONLY the OCR's (it could not read the title as written, or is unsure: on clips 1-2, 4 of 4 such
    hits were stylised titles that read cleanly by eye at phone size) is a look row, title_ocr_only, with its
    phone-size still; a title too close to the edge, too small or low in contrast, or held too short stays a blocker.
    A low contrast, or a cut at the frame edge, in one sample of three is a line still coming in or going out: look. own = the scenes whose device is the channel's
    (style.json): their small print (the title of a video page, a post's date) has the channel's own size: look.
    strict (--strict): every fault blocks, as before."""
    import title_readability as tr
    noun = "line" if nlines == 1 else "lines"
    note = f"{nlines} {noun} at {tr.WIDTH}px wide. Review {report}"
    soft = [] if strict else [h for h in hits if "kind" in h and h.get("image") and set(h["kind"].split(", ")) <= OCR_ONLY]
    def passing(h):
        k = set(str(h.get("kind")).split(", ")) - OCR_ONLY
        once = lambda what: k == {what} and 1 == sum(what in str(g.get("kind")) for g in hits if g.get("shot") == h.get("shot") and g.get("text") == h.get("text"))
        return bool(h.get("image")) and (once("low local contrast") or once(tr.CLIPPED) or (k == {"small text"} and h.get("shot") in own))
    going = [] if strict else [h for h in hits if h not in soft and passing(h)]
    rows = [dict(check="title_readability", gate="8", source="render", count=len(hits) - len(soft) - len(going), blocker=True,
                 hits=[h for h in hits if h not in soft and h not in going], note=note)]
    if going:
        rows.append(dict(check="title_passing", gate="8", source="render", count=len(going), blocker=False, hits=going,
                         note="low contrast or a cut line in one sample of three (it comes or goes), or small print of a channel's device: look"))
    if soft:
        rows.append(dict(check="title_ocr_only", gate="8", source="render", count=len(soft), blocker=False, hits=soft,
                         note="the OCR alone could not read these titles as written at phone size: LOOK at each "
                              "still in title_readability/ (unreadable to the eye = a blocker; fix it)"))
    return rows


def title_scan(video, shots, out, jobs=1, only=None, words=()):
    """title_readability.check's work with the OCR spread over `jobs` threads (each its own decoder and OCR engine;
    the OCR runtime releases the GIL): the same plan, frames, matching and report.json. only: shot ids to read (the
    plan is still made over every shot, so the film's last shot stays the last). -> (lines, hits, report) or None"""
    import title_readability as tr
    quiet_ocr_threads()
    whole = scenes_of(shots)                                    # a text may stand over several clips of one scene
    lines, hits = tr.plan(whole, (lambda x, a, b: said_until(x, words, a, b)) if words else None)
    if only is not None:
        only = set(only) | {c.get("id") for c in whole if set(c["rows"]) & set(only)}
        lines = [x for x in lines if x["shot"] in only]
        hits = [x for x in hits if x.get("shot") in only]
    if not lines and not hits:
        return None
    folder = Path(out) / "title_readability"
    folder.mkdir(parents=True, exist_ok=True)
    records = []
    if lines:
        k = max(1, min(jobs, (len(lines) + 3) // 4))
        idx = [list(range(round(i * len(lines) / k), round((i + 1) * len(lines) / k))) for i in range(k)]
        def work(ix):
            recs = list(tr.read_frames(video, [lines[i] for i in ix], folder))
            for r in recs:
                r["lines"] = [ix[i] for i in r["lines"]]
            return recs
        with ThreadPoolExecutor(max_workers=k) as ex:
            by_frame = {}
            for recs in ex.map(work, [x for x in idx if x]):
                for r in recs:
                    if r["frame"] in by_frame:              # the same frame sampled for lines of two chunks
                        by_frame[r["frame"]]["lines"] = sorted(set(by_frame[r["frame"]]["lines"]) | set(r["lines"]))
                    else:
                        by_frame[r["frame"]] = r
        records = [by_frame[f] for f in sorted(by_frame)]
        for record in records:
            matches = record["matches"] = {}
            for i in record["lines"]:
                line = lines[i]
                span = tr.match(line["text"], record["boxes"])
                matches[str(i)] = span
                faults = {msg for j in span for msg in record["boxes"][j]["faults"]}
                if not span:
                    faults.add(tr.CLIPPED if tr.clipped(line["text"], record["boxes"]) else "expected title not readable as written")
                if faults:
                    hits.append(dict(t=record["t"], shot=line["shot"], text=line["text"],
                                     kind=", ".join(sorted(faults)), image=record["image"]))
    report = folder / "report.json"
    report.write_text(json.dumps(dict(video=str(video), width=tr.WIDTH, lines=lines, samples=records,
                                      hits=hits, passed=not hits, only_shots=sorted(only) if only is not None else None),
                                 ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return len(lines), hits, report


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


_LOUD = {}                        # path -> future of _loudness_series: the stems are read in parallel


def loudness_series(path):
    f = _LOUD.get(str(path))
    return f.result() if f is not None else _loudness_series(path)


def _loudness_series(path):
    """EBU R128 momentary (400 ms) and short-term (3 s) loudness every 0.1 s, and the integrated loudness, via
    ffmpeg's ebur128 filter (K-weighted, gated): (t, M, S, I)"""
    p = run(["ffmpeg", "-nostdin", "-hide_banner", "-v", "verbose", "-i", str(path), "-map", "a:0", "-af", "ebur128",
             "-f", "null", "-"], capture_output=True, text=True)
    # silent stretches print "-inf": keep them (as -120) so every stem has one value per 0.1 s and the series align
    def _f(x):
        try:
            v = float(x)
        except ValueError:
            return -120.0
        return v if np.isfinite(v) else -120.0
    rows = [(float(m.group(1)), _f(m.group(2)), _f(m.group(3))) for m in
            re.finditer(r"t:\s*([\d.]+)\s+TARGET:.*?M:\s*(\S+)\s+S:\s*(\S+)", p.stderr)]
    integ = [float(x) for x in re.findall(r"I:\s*(-?[\d.]+) LUFS", p.stderr)]
    if not rows:
        raise RuntimeError(f"no loudness read from {Path(path).name}")
    a = np.array(rows)
    return a[:, 0], a[:, 1], a[:, 2], (integ[-1] if integ else float(np.median(a[:, 2])))


MUSIC_MAX = -15.0                 # dB: music short-term loudness must sit >= 15 dB under the voice while it speaks
MUSIC_TARGET = (-22.0, -18.0)     # the aim (editing-qa.md row 24)
MUSIC_QUIET = -28.0               # below: the bed is barely heard (look)
SFX_OVER = 0.0                    # dB: an effect louder than the voice while it speaks (blocker)
SFX_NEAR = -4.0                   # dB: an effect within 4 dB of the voice while it speaks (look)


def music_check(video, voice=None, music=None, chapters=None, block=10.0, sfx=None):
    """music under the voice (row 24) and effects under the voice.
    With stems (--voice, --music = the music AFTER ducking, optional --sfx), it is MEASURED: EBU R128 short-term
    loudness (3 s, K-weighted) of the music minus that of the voice at every 0.1 s where the voice speaks (voice
    momentary and short-term loudness both >= its integrated loudness - 8 LU), median per 10 s block.
      music_level (blocker): the film's median gap above -15 dB, or a block above -15 dB (music not >= 15 dB under the
                             voice); the note gives the median against the target -18..-22.
      music_drift (look):    a block > 3 dB away from the film's median; music_quiet (look): median under -28 dB.
      sfx_level:             an effect's momentary loudness above the voice's while it speaks (blocker, >= 0.3 s),
                             or within 4 dB of it (look).
    Without stems nothing is measured: music_level says NOT MEASURED (look) and music_level_est is an estimate from
    the mix (the bed in the voice's pauses minus the speech peaks, ~5 dB higher than the real gap; drift only)."""
    rows = []
    if voice and music:
        tv, Mv, Sv, Iv = loudness_series(voice)
        tm, Mm, Sm, Im = loudness_series(music)
        n = min(len(tv), len(tm))
        tv, Mv, Sv, Sm = tv[:n], Mv[:n], Sv[:n], Sm[:n]
        act = (Mv >= Iv - 8) & (Sv >= Iv - 8)
        if float(Sm.max()) > -69:                                # where the music is stopped on purpose there is no level to compare
            act &= Sm > -60
        gap = Sm - Sv
        per = int(round(block / 0.1))
        bin_ = np.floor(tv / block).astype(int)
        blocks = []
        for bi in np.unique(bin_):
            sel = (bin_ == bi) & act
            if sel.sum() < 0.25 * per:
                continue
            blocks.append((float(bi * block), float(np.median(gap[sel]))))
        if not blocks:
            rows.append(dict(check="music_level", gate="24", source="qa_gate", count=0, blocker=True, hits=[],
                             status="no speech", note="stems: no 10 s block with speech"))
        elif float(Sm.max()) <= -69:                             # the stem of a film without music is silence
            rows.append(dict(check="music_level", gate="24", source="qa_gate", count=0, blocker=True, hits=[], status="no music", note="the music stem is silent: a film without music"))
        else:
            med = float(np.median([g for _, g in blocks]))
            loud = [{"t": round(t, 1), "to": round(t + block, 1), "music_minus_voice_db": round(g, 1)}
                    for t, g in blocks if g > MUSIC_MAX]
            if med > MUSIC_MAX:
                loud.insert(0, {"t": None, "kind": f"film median: music {-med:.1f} dB under the voice (need >= 15)"})
            rows.append(dict(check="music_level", gate="24", source="qa_gate", count=len(loud), blocker=True, hits=loud,
                             status="measured", note=f"MEASURED from stems: music {-med:.1f} dB under the voice "
                             f"(median of {len(blocks)} blocks; target {-MUSIC_TARGET[1]:.0f}-{-MUSIC_TARGET[0]:.0f}, "
                             f">= {-MUSIC_MAX:.0f} required); voice {Iv:.1f} LUFS, music {Im:.1f} LUFS integrated"))
            drift = [{"t": round(t, 1), "to": round(t + block, 1), "music_minus_voice_db": round(g, 1),
                      "drift_db": round(g - med, 1)} for t, g in blocks if abs(g - med) > 3.0]
            rows.append(dict(check="music_drift", gate="24", source="qa_gate", count=len(drift), blocker=False, hits=drift))
            if med < MUSIC_QUIET:
                rows.append(dict(check="music_quiet", gate="24", source="qa_gate", count=1, blocker=False,
                                 hits=[{"t": None, "kind": f"music {-med:.1f} dB under the voice: barely heard"}]))
        if sfx:
            ts, Ms, Ss, Is = loudness_series(sfx)
            k = min(len(ts), len(Mv))
            d = Ms[:k] - Mv[:k]
            sp = (Mv[:k] >= Iv - 8)
            hits_b, hits_l = [], []
            for lvl, out in ((SFX_OVER, hits_b), (SFX_NEAR, hits_l)):
                on = sp & (d > lvl) & (Ms[:k] > -60)
                i = 0
                while i < k:
                    if on[i]:
                        j = i
                        while j < k and on[j]:
                            j += 1
                        if j - i >= 3:                                   # >= 0.3 s
                            out.append({"t": round(float(ts[i]), 1), "to": round(float(ts[j - 1]), 1),
                                        "sfx_minus_voice_db": round(float(d[i:j].max()), 1)})
                        i = j
                    else:
                        i += 1
            near = [h for h in hits_l if not any(b["t"] <= h["t"] <= b["to"] or h["t"] <= b["t"] <= h["to"] for b in hits_b)]
            rows.append(dict(check="sfx_level", gate="24", source="qa_gate", count=len(hits_b), blocker=True, hits=hits_b,
                             status="measured", note=f"MEASURED from stems: effects louder than the voice while it speaks "
                                                     f"(momentary, >= 0.3 s); sfx {Is:.1f} LUFS integrated"))
            rows.append(dict(check="sfx_near_voice", gate="24", source="qa_gate", count=len(near), blocker=False, hits=near))
        else:
            rows.append(dict(check="sfx_level", gate="24", source="qa_gate", count=0, blocker=False, hits=[],
                             status="not measured", note="NOT MEASURED: pass --sfx (the effects bus alone) to measure it"))
        return rows
    # ---- no stems: nothing is measured; an estimate from the mix, look only
    rows.append(dict(check="music_level", gate="24", source="qa_gate", count=0, blocker=False, hits=[],
                     status="not measured", note="NOT MEASURED: pass --voice and --music (the music after ducking; "
                     "--sfx for the effects) to measure the music-to-voice gap. music_level_est is a guess from the mix"))
    hop = 0.05
    x = _frames_db(_pcm(video), hop=hop)
    per = int(block / hop)
    rels = []
    for b0 in range(0, len(x) - per // 2, per):
        seg = x[b0:b0 + per]
        live = seg[seg > -70]
        if len(live) < 0.5 * per:
            continue
        speech = float(np.percentile(live, 85))
        quiet = seg < speech - 12
        idx, k = [], 0                         # pauses: runs of >= 4 quiet frames (0.2 s), inner frames only
        while k < len(quiet):
            if quiet[k]:
                j = k
                while j < len(quiet) and quiet[j]:
                    j += 1
                if j - k >= 4:
                    idx += list(range(k + 1, j - 1))
                k = j
            else:
                k += 1
        if len(idx) < 8:
            continue
        bed = float(np.median(seg[idx]))
        rels.append((b0 * hop, None if bed < -55 else bed - speech))
    vals = [r for _, r in rels if r is not None]
    if not vals:
        rows.append(dict(check="music_level_est", gate="24", source="qa_gate", count=0, blocker=False, hits=[],
                         note="estimated from the mix: no block with both voice and a bed"))
        return rows
    med = float(np.median(vals))
    hits = []
    for t, r in rels:
        if r is not None and abs(r - med) > 3.0:
            h = {"t": round(t, 1), "to": round(t + block, 1), "est_music_minus_voice_db": round(r, 1),
                 "drift_db": round(r - med, 1)}
            if hits and abs(h["t"] - hits[-1]["to"]) < 1e-6 and (h["drift_db"] > 0) == (hits[-1]["drift_db"] > 0):
                hits[-1]["to"] = h["to"]
                hits[-1]["drift_db"] = max(hits[-1]["drift_db"], h["drift_db"], key=abs)
            else:
                hits.append(h)
    nob = sum(1 for _, r in rels if r is None)
    rows.append(dict(check="music_level_est", gate="24", source="qa_gate", count=len(hits), blocker=False, hits=hits,
                     note=f"ESTIMATE from the mix (not a measurement): bed in the pauses minus speech, median {med:.1f} dB "
                          f"over {len(vals)} blocks" + (f"; {nob} block(s) with no bed in the pauses" if nob else "")))
    return rows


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
PLAIN = {"footage", "photo", "broll", "clip", "none"}         # what a timeline calls a scene without a device
SCENE_OWN = {"id", "start", "end", "dur", "src", "src_in", "src_out", "src_dur", "transition_in"}


def scenes_of(shots):
    """the rows of a timeline put together again into scenes: the book writes one row per clip of a scene, and its device, its texts and its
    length belong to the scene. Rows with the same "shot", or copies of one another apart from their clip"""
    out, last = [], None
    for s in shots:
        key = s["shot"] if s.get("shot") else json.dumps({k: v for k, v in s.items() if k not in SCENE_OWN}, sort_keys=True, default=str) if s.get("reference") else None
        if out and key and key == last and s["start"] - out[-1]["end"] < .05:
            out[-1].update(end=s["end"], dur=s["end"] - out[-1]["start"], rows=out[-1]["rows"] + [s["id"]])
        else:
            out.append(dict(s, rows=[s.get("id")]))
        last = key
    return out


def own_scenes(shots, meta):
    """ids of the scenes built with a device of the channel's own pack (style.json)"""
    try:
        have = {d["id"] for d in json.loads(Path(meta["style"]).read_text(encoding="utf-8")).get("devices", [])}
    except (KeyError, TypeError, OSError, ValueError):
        return set()
    return {i for c in scenes_of(shots) if c.get("device") in have for i in [c.get("id"), *c["rows"]]}


def drawn_shapes(rows, shots, project):
    """a flat dark slab in a scene that a device draws (the bar of a player, a blot of ink) is the device's, as long as nothing in the
    scene's page is on the list of filters that make such slabs (gpu-filter): look. On running footage it stays a blocker"""
    risky = {str(g).split(".html")[0] for r in rows if r["check"] == "gpu-filter" for g in r["hits"]}
    comp = Path(project) / "compositions" if project else None
    mine = [c for c in scenes_of(shots) if c.get("device") and c["device"] not in PLAIN and comp and comp.is_dir()
            and not ({str(c.get("shot") or c.get("id")), *map(str, c["rows"])} & risky)]
    out = []
    for r in rows:
        if r["check"] not in ("shape", "flat_slab") or not r["count"]:
            out.append(r)
            continue
        own = [h for h in r["hits"] if any(c["start"] - .02 <= _t_of(h) < c["end"] for c in mine)]
        out.append(dict(r, count=r["count"] - len(own), hits=[h for h in r["hits"] if h not in own]))
        if own:
            out.append(dict(check=r["check"] + "_drawn", gate=r["gate"], source=r["source"], count=len(own), blocker=False, hits=own,
                            note="drawn by the scene's device, and no filter in its page makes slabs: look"))
    return out


def said_until(text, words, a, b):
    """the end of the last word of a text that the voice says up to or while it stands (None: the voice says something else)"""
    import difflib
    import shotbook
    q = shotbook.norms(text)
    near = [w for w in words if a - 1.5 - .5 * len(q) <= w["start"] <= b + .5]
    same = [m for m in difflib.SequenceMatcher(None, [shotbook.norm(w["word"]) for w in near], q, autojunk=False).get_matching_blocks() if m.size]
    # the screen may shorten the sentence ("designed to play" for "designed to be played"): six words of ten, the last ones among them
    if not q or sum(m.size for m in same) < .6 * len(q) or same[-1].b + same[-1].size < len(q) - max(1, len(q) // 5):
        return None
    return near[same[-1].a + same[-1].size - 1]["end"]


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
    import shotbook
    if any(s.get("texts") for s in shots):                      # texts written in shot seconds: in film seconds from here on
        at = {i: c for c in scenes_of(shots) for i in c["rows"]}
        for s in shots:
            c = at.get(s.get("id"), s)
            s["texts"] = shotbook.film_texts(s.get("texts"), c["start"], c["end"])[0]
            if not s["texts"]:
                s.pop("texts")
    here = Path(path).resolve().parent
    if isinstance(meta.get("words"), str):
        meta["word_clock"] = shotbook.word_clock(here / meta["words"])
    if isinstance(meta.get("style"), str) and not Path(meta["style"]).is_absolute() and (here / meta["style"]).exists():
        meta["style"] = str(here / meta["style"])
    meta["project"] = str(here)
    meta["job"] = next((str(d_) for d_ in (here, here.parent) if (d_ / "ASSETS.md").exists()), None)
    return shots, meta


def read_need(text, kind):
    words = len(str(text).split())
    need = max(0.9, words / 3.0)
    if kind == "place":
        need = max(need, 1.2)
    if kind == "card" and re.search(r"\d", str(text)):
        need = max(need, 3.5)
    return need


def short_shots(shots, meta):
    """finish rule R3: a shot under the reference's own minimum hold (finish_rules.min_hold: 0.6 s, less in a style that
    itself cuts faster) that is not marked as designed (`"designed": "why"` on the shot, or a designed transition_in)"""
    try:
        import finish_rules
        thr = float(meta.get("min_hold") or 0) or finish_rules.min_hold(meta.get("style"))[0]
    except Exception:                                           # noqa: BLE001
        thr = 0.6
    inside = {i for c in scenes_of(shots) if len(c["rows"]) > 1 and c.get("device") and c["device"] not in PLAIN for i in c["rows"]}   # clips inside one device
    hits = [{"t": round(s["start"], 2), "shot": s.get("id"), "on_screen": round(s["dur"], 2), "minimum": thr}
            for s in shots if s.get("id") not in inside and 0 < s["dur"] < thr - 1e-3 and len(str(s.get("designed") or "").split()) < 3
            and str(s.get("transition_in", "cut")).lower() in ("cut", "hard", "none", "")]
    return dict(check="short_shot", gate="R3", source="timeline", count=len(hits), blocker=True, hits=hits)


def on_screen(s, project):
    """how long the clip of this row is really shown: its <video> in the page of the scene; a scene can go on with a photo after it"""
    p = Path(project or ".") / "compositions" / f"{s.get('shot') or s.get('id')}.html"        # h02a and h02b are two clips of the page h02
    try:
        t = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return s["dur"]
    d = [float(m[1]) for v in re.findall(r"<video\b[^>]*>", t) if Path(str(s["src"])).name in v and (m := re.search(r'data-duration="([\d.]+)"', v))]
    return min(s["dur"], max(d)) if d else s["dur"]


def in_words(check, h):
    """a hit as a sentence: what is wrong and what helps. A stop without words is a stop nobody can repair"""
    if not isinstance(h, dict):
        h = {}
    q = f'"{h["text"]}" ' if h.get("text") else ""
    if check in ("read_time", "title_readability") and h.get("need"):
        n = f"{h['words']} words, " if h.get("words") else ""
        return f"{q or 'the text '}stands {h['visible']:.1f} s ({n}{h['need']:.1f} s are needed to read it): fewer words, earlier, or longer"
    if check == "source_window" and h.get("window") is not None:
        return f"the clip has {h['window']:.1f} s for {h['on_screen']:.1f} s on the screen: a longer window, or another clip after it"
    if check == "device_often" and h.get("previous") is not None and h.get("t") is not None:
        return f"the same kind of scene as {float(h['t']) - float(h['previous']):.0f} s before" + (f" ({h['look']})" if h.get("look") else "")
    if check.startswith("creep_jitter"):
        return (f"a slow move trembles: a step of {h.get('median_step', '?')} {h.get('unit', '')} jumps to the pixel grid on live text and drawn shapes. Move a picture of it (a captured page, "
                "an image), or make the move faster, or let it stand")
    fixed = dict(black_frame="one black picture between two bright ones", stray_frame="a picture of another moment stands for one or two frames", flash="the picture flashes",
                 flat_slab="a flat patch of one colour lies over the picture: mostly a CSS filter, blur or blend on this graphics card (references/finish-review.md#gpu-render-trap)",
                 grade_pop="the light or the colour of the whole picture jumps inside a shot", edge_band="a strip along one edge does not belong to the picture",
                 micro_shot="two cuts within 0.15 s of each other", halo=f"a glow or a border in a foreign colour round what comes in here (cast {h.get('cast', '?')})")
    return " ".join(x for x in (q.strip(), str(h.get("detail") or h.get("why") or h.get("what") or h.get("kind") or fixed.get(check, ""))) if x) or json.dumps({k: v for k, v in h.items() if k not in ("t", "shot")}, ensure_ascii=False)


def only_timeline(path):
    """qa_gate.py timeline PROJECT/timeline.json: what can be known before anything is filmed (reading time, clips that are too short, repeats). `run.py look` runs it"""
    shots, meta = load_timeline(path)
    n = 0
    for r in timeline_checks(shots, meta):
        for h in r["hits"]:
            stop = bool(r.get("blocker"))
            n += stop
            print(f"  {'STOP' if stop else 'look'} {r['check']} {h.get('shot') or '-'} {h.get('t') if h.get('t') is not None else '-'} {in_words(r['check'], h)}")
    print(f"{n} to repair")
    return 1 if n else 0


def timeline_checks(shots, meta):
    rows = [short_shots(shots, meta)] if shots else []
    has = lambda k: any(k in s for s in shots)
    whole = scenes_of(shots)                                    # one entry per scene; `shots` has one per clip
    frame = 1.0 / float(meta.get("fps") or 30)
    if has("texts"):
        hits = []
        for s in whole:
            before = None
            for tx in s.get("texts") or []:
                st = float(tx.get("start", s["start"]))
                form = re.sub(r"[\d.,]+", "#", str(tx.get("text", ""))).rstrip("s")
                counter, before = form == before, form          # a counter that goes on: only its number is new, the words were read
                vis = min(float(tx.get("end", s["end"])), s["end"]) - st
                need = .6 if counter else read_need(tx.get("text", ""), tx.get("kind", "label"))
                said = said_until(tx.get("text"), meta.get("word_clock") or [], st, st + vis)
                if said is not None:                            # the voice reads it: it is read when its last word is finished
                    need = min(need, max(.3, said - st))
                if vis + 2 * frame + 1e-3 < .85 * need:                # nobody sees a tenth of a second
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
            shown = on_screen(s, meta.get("project"))
            if s.get("loop") or (ln is not None and ln + frame + 1e-3 < shown):       # less than one picture short: rounding
                hits.append({"t": round(s["start"], 2), "shot": s.get("id"), "window": ln, "on_screen": round(shown, 2),
                             "loop": bool(s.get("loop"))})
        rows.append(dict(check="source_window", gate="3", source="timeline", count=len(hits), blocker=True, hits=hits))
        by = {}
        for s in shots:
            if s.get("src"):                                    # the ORIGINAL video (renamed / derived files: one)
                by.setdefault(sources.from_value(s["src"]) or s["src"], []).append(s)
        hits, often = [], []
        scene = {i: k for k, c in enumerate(whole) for i in c["rows"]}
        for src, uses in by.items():
            for i, a in enumerate(uses):                        # the same window twice (same time base only)
                for b in uses[i + 1:]:
                    if "src_in" in a and "src_in" in b and a.get("src_file") == b.get("src_file"):
                        a1 = float(a.get("src_out", float(a["src_in"]) + a["dur"]))
                        b1 = float(b.get("src_out", float(b["src_in"]) + b["dur"]))
                        if float(a["src_in"]) < b1 and float(b["src_in"]) < a1:
                            hits.append({"t": round(b["start"], 2), "src": Path(str(src)).name, "kind": "window reused",
                                         "first": round(a["start"], 2)})
            if any(u.get("official") for u in uses):
                continue
            uses = [u for k, u in enumerate(uses) if not k or scene.get(u.get("id"), k) != scene.get(uses[k - 1].get("id"), k - 1)]      # one scene, one use
            if len(uses) > 3:
                often.append({"t": round(uses[3]["start"], 2), "src": Path(str(src)).name, "kind": f"used {len(uses)} times"})
            for a, b in zip(uses, uses[1:]):
                if b["start"] - a["start"] < 90:
                    often.append({"t": round(b["start"], 2), "src": Path(str(src)).name, "kind": "< 90 s apart",
                                 "first": round(a["start"], 2)})
        if meta.get("job"):                                     # by address and second, whatever the clips are called (ASSETS.md)
            when, windows, row = {}, {}, {s.get("id"): s for s in shots}
            for c in whole:                                     # the scene's own name: its rows are called name + letter
                name = str(c.get("shot") or (str(c["rows"][0])[:-1] if len(c["rows"]) > 1 else c.get("id")))
                when.setdefault(name, c["start"])
                for s in (row[i] for i in c["rows"]):
                    if s.get("src") and "src_in" in s:
                        windows.setdefault(name, []).append((s["src"], float(s["src_in"]), float(s.get("src_out", float(s["src_in"]) + s["dur"]))))
            import shotbook
            for kind, a, b, gap in sources.repeats(sources.uses(meta["job"], windows)):
                if kind == "unknown" or a["id"] not in when or b["id"] not in when:
                    continue
                a, b = sorted((a, b), key=lambda u: when[u["id"]])
                if kind == "same" and not a["still"] and meta.get("project") and shotbook.alike(meta["project"], windows, [a["id"], b["id"]]) == []:
                    kind = "unlike"                                # the rows say one picture, the clips say two: a wrong row, or another crop
                h = {"t": round(when[b["id"]], 2), "src": a["key"], "shot": b["id"], "first_shot": a["id"], "first": round(when[a["id"]], 2),
                     "kind": {"same": "the same picture", "unlike": "the same seconds by ASSETS.md, but the clips do not look alike"}.get(kind) or f"the same video, {gap:.0f} s apart"}
                (hits if kind == "same" else often).append(h)
        rows.append(dict(check="source_repeat", gate="15", source="timeline", count=len(hits), blocker=True, hits=hits))
        if often:
            rows.append(dict(check="source_often", gate="15", source="timeline", count=len(often), blocker=False, hits=often,
                             note="one video in several scenes: other moments of it are fine, look that no picture comes twice"))
    if has("line_end"):
        hits = []
        last_end = max(x["end"] for x in shots)
        # the film's own ending (fade to black + black, finish_film) is not a linger: the last shot is measured to it
        outro = last_end - float(meta.get("fade") or 0) - float(meta.get("black") or 0)
        for s in shots:
            if "line_end" in s and not s.get("same_topic_next"):
                end = min(s["end"], outro) if s["end"] >= last_end - 1e-3 else s["end"]
                over = end - float(s["line_end"])
                if over > 1.0:
                    hits.append({"t": round(s["start"], 2), "shot": s.get("id"), "lingers_s": round(over, 2)})
        rows.append(dict(check="linger", gate="16", source="timeline", count=len(hits), blocker=True, hits=hits))
    if has("device"):
        named = lambda c: c.get("device") if c.get("device") not in PLAIN else None
        used = [c for c in whole if named(c)]
        # twice in a row is a fault in any style; how often a device may come is the channel's own share of it, for the eye
        hits = [{"t": round(b["start"], 2), "device": b["device"], "previous": round(a["start"], 2),
                 "kind": "same device twice in a row: put another device or footage between"}
                for a, b in zip(whole, whole[1:]) if named(a) and named(a) == named(b)]
        rates, many = {}, []
        if meta.get("style"):
            try:
                sj = json.load(open(meta["style"], encoding="utf8"))
                rates = {d["id"]: float(d["per_min"]) for d in sj.get("devices", []) if d.get("per_min")}
            except Exception:
                rates = {}
        film_min, total = max((x["end"] for x in shots), default=0) / 60, sum(rates.values())
        for dev, rate in rates.items():
            n = sum(1 for c in used if c["device"] == dev)
            cap = max(1, math.ceil(1.5 * max(rate * film_min, rate / total * len(used))))
            if n > cap:
                many.append({"t": None, "device": dev, "uses": n, "cap": cap,
                             "kind": f"{n} uses, the reference's share of it gives about {cap}: keep the strongest "
                                     f"trigger moments, give the others footage or another device"})
        if not rates:
            last = {}
            for c in used:
                key = (c["device"], c.get("look"))
                if key in last and c["start"] - last[key] < 90:
                    many.append({"t": round(c["start"], 2), "device": c["device"], "look": c.get("look"), "previous": round(last[key], 2)})
                last[key] = c["start"]
        rows.append(dict(check="device_repeat", gate="19", source="timeline", count=len(hits), blocker=True, hits=hits))
        if many:
            rows.append(dict(check="device_often", gate="19", source="timeline", count=len(many), blocker=False, hits=many,
                             note="more often than the reference uses it" if rates else "the same device and look within 90 s (no style.json to compare with): look"))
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


# ------------------------------------------------------------------ speed: per-shot cache (a re-check scans only fixes)
# After a fix only the changed shots are scanned again. Each shot's frames are fingerprinted from the own pass (32x18
# grey per frame): a shot whose frames match the last run (every cell within FP_TOL levels: re-encoding and grain move
# a cell by about 1) and whose timeline entry is unchanged reuses that run's hits, moved to its new start; it is scanned
# again when it or a neighbour changed (the cut between them changed). Audio, the timeline checks, the own pass, the
# plan checks and the cut sheets always run on the whole film. The cache lives in OUT/cache; --no-cache ignores it.
CACHE_VERSION = 1
FP_TOL = 6.0
TIME_KEYS = ("t", "matches", "t0", "t1", "cut", "shot_start", "shot_end", "to")
CACHED = ("frame", "loop", "render", "motion", "halo", "lead", "reframe", "title")


def cache_key(designed, w, h, fps):
    """what every cached hit depends on besides the shot itself: the scanners' code and the designed transitions"""
    import hashlib
    hs = hashlib.sha1()
    for f in ["frame_scan.py", "loop_scan.py", "render_scan.py", "motion_scan.py", "halo_scan.py", "lead_in.py",
              "reframe_check.py", "title_readability.py"]:
        p = LIB / f
        hs.update(p.read_bytes() if p.exists() else b"-")
    hs.update(Path(__file__).read_bytes())
    hs.update(json.dumps([sorted(round(float(x), 3) for x in designed), w, h, round(fps, 3), CACHE_VERSION]).encode())
    return hs.hexdigest()


def shot_key(s):
    """a shot's timeline entry with its times made relative to its start (a shot that only moved keeps its key)"""
    import hashlib
    a = s["start"]
    rel = lambda v: round(float(v) - a, 3) if isinstance(v, (int, float)) else v
    e = {k: v for k, v in s.items() if k not in ("start", "end", "dur")}
    if isinstance(e.get("texts"), list):
        e["texts"] = [dict(x, **{k: rel(x[k]) for k in ("start", "end") if k in x}) if isinstance(x, dict) else x
                      for x in e["texts"]]
    for k in ("fx", "builds"):
        if isinstance(e.get(k), list):
            e[k] = [rel(x) for x in e[k]]
    if "line_end" in e:
        e["line_end"] = rel(e["line_end"])
    return hashlib.sha1(json.dumps(e, sort_keys=True, default=str).encode()).hexdigest()


def fingerprints(smalls, shots, fps):
    """{shot id: (first frame, uint8 (n, 18, 32))} from the own pass's 64x36 grey frames"""
    out, N = {}, len(smalls)
    for s in shots:
        f0, f1 = int(round(s["start"] * fps)), min(N, int(round(s["end"] * fps)))
        if f1 > f0:
            a = np.asarray(smalls[f0:f1], np.float32).reshape(f1 - f0, 18, 2, 32, 2).mean(axis=(2, 4))
            out[s.get("id")] = (f0, np.clip(np.rint(a), 0, 255).astype(np.uint8))
    return out


def load_cache(d, key):
    try:
        meta = json.loads((d / "shots.json").read_text(encoding="utf-8"))
        if meta.get("key") != key:
            return None
        z = np.load(d / "fp.npz", allow_pickle=False)
        meta["fp"] = {k: z[k] for k in z.files}
        return meta
    except Exception:                                           # noqa: BLE001  (no cache, or an unreadable one)
        return None


def cache_plan(shots, fps_now, cache):
    """-> (ids to scan, {id: start delta} to reuse)"""
    ent = cache.get("shots", {})
    ids = [s.get("id") for s in shots]
    same = []
    for s in shots:
        sid, e = s.get("id"), ent.get(str(s.get("id")))
        fp_old, fp_new = cache["fp"].get(str(sid)), fps_now.get(sid)
        ok = (e is not None and fp_old is not None and fp_new is not None and e.get("key") == shot_key(s)
              and fp_old.shape == fp_new[1].shape
              and float(np.abs(fp_old.astype(np.int16) - fp_new[1].astype(np.int16)).max()) <= FP_TOL)
        same.append(ok)
    scan = set()
    for i, ok in enumerate(same):
        if not ok:
            scan |= {ids[j] for j in (i - 1, i, i + 1) if 0 <= j < len(ids)}
    reuse = {s.get("id"): round(s["start"] - ent[str(s.get("id"))]["start"], 4)
             for s in shots if s.get("id") not in scan}
    return scan, reuse


def _shift(h, d):
    if isinstance(h, (int, float)):
        return round(h + d, 3)
    if not isinstance(h, dict):
        return h
    h = dict(h)
    for k in TIME_KEYS:
        if isinstance(h.get(k), (int, float)):
            h[k] = round(h[k] + d, 3)
    if isinstance(h.get("hold_times"), list):
        h["hold_times"] = [round(x + d, 3) for x in h["hold_times"]]
    return h


def by_shot(items, shots, when=_t_of):
    """{shot id: [items]} by the time each item happened (when(item))"""
    import bisect
    starts = [s["start"] for s in shots]
    out = {}
    for x in items:
        t = when(x)
        if not isinstance(t, (int, float)):
            continue
        i = bisect.bisect_right(starts, t + 1e-6) - 1
        if 0 <= i < len(shots) and t < shots[i]["end"] + 1e-6:
            out.setdefault(shots[i].get("id"), []).append(x)
    return out


def save_cache(d, key, shots, fps_now, results, old, reuse):
    """results: {kind: {shot id: payload}} of the shots scanned now; reused shots keep their old payload"""
    d.mkdir(parents=True, exist_ok=True)
    ent = {}
    for s in shots:
        sid = s.get("id")
        if sid in reuse and old:
            e = dict(old["shots"][str(sid)])
            e["start"] = s["start"]
            e["hits"] = {k: _shift_payload(v, reuse[sid]) for k, v in e["hits"].items()}
        else:
            e = {"start": s["start"], "hits": {k: results.get(k, {}).get(sid, _empty(k))
                                               for k in CACHED}}
        e["key"] = shot_key(s)
        ent[str(sid)] = e
    (d / "shots.json").write_text(json.dumps({"key": key, "shots": ent}, default=str), encoding="utf-8")
    np.savez_compressed(d / "fp.npz", **{str(k): v[1] for k, v in fps_now.items()})


def _empty(kind):
    return {} if kind in ("frame", "loop", "render") else []


def _shift_payload(v, d):
    if isinstance(v, dict):
        return {k: _shift_payload(x, d) for k, x in v.items()}
    if isinstance(v, list):
        return [_shift(x, d) for x in v]
    return v


def cached_payloads(old, reuse, kind):
    """{shot id: payload moved to the shot's new start} for the reused shots"""
    return {sid: _shift_payload(old["shots"][str(sid)]["hits"].get(kind, _empty(kind)), d)
            for sid, d in reuse.items()}


def pick_hwdec(choice):
    if choice == "none":
        return None
    if choice == "cuda":
        return "cuda"
    import shutil
    if not shutil.which("nvidia-smi"):
        return None
    try:
        return "cuda" if "cuda" in run(["ffmpeg", "-hide_banner", "-hwaccels"], capture_output=True, text=True).stdout else None
    except Exception:                                           # noqa: BLE001
        return None


# ------------------------------------------------------------------------------------------------------- main
def main():
    if sys.argv[1:2] == ["timeline"] and len(sys.argv) == 3:
        sys.exit(only_timeline(sys.argv[2]))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--project", required=True, help="the HyperFrames project folder (source check of render_scan)")
    ap.add_argument("--timeline", help="the film's timeline JSON (see the docstring)")
    ap.add_argument("--out", help="output folder (default: <video dir>/qa_gate)")
    ap.add_argument("--designed", help="JSON list of film times of designed transitions (whips, flashes)")
    ap.add_argument("--skip", default="", help="comma list: render_scan, loop_scan, frame_scan, cut_strips, own, audio, "
                                               "plan, stutter, lead_in, reframe, music, motion, halo")
    ap.add_argument("--jobs", type=int, default=0, help="parallel workers (default: 3/4 of the CPU threads, max 12)")
    ap.add_argument("--sections", type=int, default=0, help="film sections scanned in parallel (default: --jobs; 1 = "
                    "every scanner over the whole film in one pass, the old way)")
    ap.add_argument("--hwdec", choices=("auto", "cuda", "none"), default="auto", help="decode of the own pass on the "
                    "GPU (NVDEC; bit-identical frames): auto = when ffmpeg has cuda and an NVIDIA GPU is present")
    ap.add_argument("--strict", action="store_true", help="the old blocker rules: OCR-only title misses and grade pops / "
                    "creep-jitter inside designed transitions block too")
    ap.add_argument("--no-cache", action="store_true", help="scan every shot again (default: shots whose frames match "
                    "the last run in OUT/cache, and whose neighbours match too, reuse their results)")
    ap.add_argument("--priority", choices=("idle", "below", "normal"), help="CPU class of every scan (default below "
                    "normal, or $VSR_PRIORITY); efficiency-mode throttling is always off, so below normal keeps the "
                    "PC usable and still progresses")
    ap.add_argument("--vignette-free", help="the same film rendered before the post vignette / grain: edge bands are "
                                             "read from it (a vignette darkens the edges)")
    ap.add_argument("--voice", help="voice stem (the film's voice-over alone) for the exact music-to-voice check")
    ap.add_argument("--music", help="music stem AFTER ducking, same timing as the film")
    ap.add_argument("--sfx", help="sound-effects bus alone, same timing as the film (effects under the voice)")
    a = ap.parse_args()

    video, project = Path(a.video), Path(a.project)
    if not video.is_file():
        sys.exit(f"no such video: {video}")
    if not project.is_dir():
        print(f"no such project folder: {project}", file=sys.stderr)
        sys.exit(2)
    lower_priority(a.priority)
    out = Path(a.out) if a.out else video.parent / "qa_gate"
    out.mkdir(parents=True, exist_ok=True)
    skip = {x.strip() for x in a.skip.split(",") if x.strip()}
    fps, dur, w, h, has_audio = probe(video)
    t_start = time.time()

    if not a.timeline and (project / "timeline.json").is_file():   # the builder's as-built timeline
        a.timeline = str(project / "timeline.json")
        print(f"qa_gate: no --timeline given, using the project's {a.timeline}", flush=True)
    shots, meta = load_timeline(a.timeline) if a.timeline else ([], {})
    if shots:
        meta["project"] = str(project)
        meta["job"] = meta.get("job") or next((str(d) for d in (project.resolve().parent, project) if (d / "ASSETS.md").exists()), None)
    designed = [float(x) for x in json.loads(Path(a.designed).read_text())] if a.designed else []
    designed += [float(x) for x in (meta.get("designed") if isinstance(meta.get("designed"), list) else [])]
    designed += [s["start"] for s in shots if s.get("over") or str(s.get("transition_in", "cut")).lower() not in ("cut", "hard", "none", "")]
    designed_file = None
    if designed:
        designed_file = out / "designed.json"
        designed_file.write_text(json.dumps(sorted(designed)), encoding="utf-8")

    jobs = a.jobs if a.jobs > 0 else default_jobs()
    nsec = a.sections if a.sections > 0 else jobs
    hw = pick_hwdec(a.hwdec)
    want = lambda k: k not in skip
    if want("loop_scan") and not (LIB / "loop_scan.py").exists():
        skip.add("loop_scan (script absent)")
    has_src = any(s.get("src") for s in shots)
    for k, ok, why in (("audio", has_audio, "no audio track"), ("music", has_audio, "no audio track"),
                       ("lead_in", has_src, "needs a timeline with footage shots"),
                       ("reframe", has_src, "needs a timeline with footage shots")):
        if want(k) and not ok:
            skip.add(f"{k} ({why})")
    if not shots and "plan" not in skip:
        skip.add("unplanned_cut / stray_frame (need --timeline; short_shot lists the candidates without it)")
    if a.vignette_free and not Path(a.vignette_free).is_file():
        sys.exit(f"no such file: {a.vignette_free}")
    run_ = lambda k: k in tasks_on and want(k)
    tasks_on = {"render_scan", "loop_scan", "frame_scan", "cut_strips", "motion", "halo"}
    if has_audio:
        tasks_on |= {"audio", "music"}
    if has_src:
        tasks_on |= {"lead_in", "reframe"}
    if shots or meta:
        tasks_on.add("title")
    sectioned = nsec > 1 and dur >= 2 * MIN_SECTION
    nframes = int(round(dur * fps))

    T, T_LOCK = {}, __import__("threading").Lock()

    def tm(name, fn, *args, **kw):
        """run fn and record when it started and ended (qa_gate.json "timing": wall from the first start to the last
        end of every piece of a check, and the summed busy time of its pieces)"""
        s = time.time()
        try:
            return fn(*args, **kw)
        finally:
            e = time.time()
            with T_LOCK:
                r = T.setdefault(name, [s, e, 0.0])
                r[0], r[1], r[2] = min(r[0], s), max(r[1], e), r[2] + e - s

    rows, errors, own_cuts, data = [], {}, None, None
    key = cache_key(designed, w, h, fps) if (sectioned and shots and not a.no_cache) else None
    old = load_cache(out / "cache", key) if key else None
    print(f"qa_gate: {video.name}  {w}x{h}  {fps:g} fps  {dur:.1f} s   running: "
          f"{', '.join(sorted(k for k in tasks_on if want(k))) or '-'}{' + own pass' if want('own') else ''}   "
          f"({jobs} jobs, {nsec if sectioned else 1} section(s), decode {'GPU ' + hw if hw else 'CPU'}"
          f"{', cache ' + ('found' if old else 'empty') if key else ''})", flush=True)

    global SLOTS
    SLOTS = __import__("threading").BoundedSemaphore(jobs)  # at most `jobs` decoders at once, all checks together
    pool = ProcessPoolExecutor(max_workers=jobs, initializer=_worker_init) if sectioned else None
    io = ThreadPoolExecutor(max_workers=jobs)                  # the scanner subprocesses
    side = ThreadPoolExecutor(max_workers=24)                  # the coordinators (they wait on io / pool)
    inner = max(2, jobs // 2)                                  # threads of the per-shot / per-line checks
    futs, feats_f = {}, None
    try:
        # the stems' loudness, read at once (music_check reads them one after the other)
        if want("music") and has_audio and a.voice and a.music:
            for p_ in (a.voice, a.music, a.sfx):
                if p_:
                    _LOUD[str(p_)] = side.submit(tm, "loudness " + Path(p_).stem, held(_loudness_series), p_)
        if want("own"):
            feats_f = side.submit(tm, "own_decode", own_features, video, fps, nframes, pool, jobs, hw, a.vignette_free)
        # which shots to scan: all, or (with a cache from the last run) the changed ones and their neighbours
        scan_ids, reuse, fps_now = None, {}, None
        if old and feats_f is not None:                       # the fingerprints decide what to scan: wait for them
            try:
                fps_now = fingerprints(feats_f.result()["smalls"], shots, fps)
            except Exception:                                   # noqa: BLE001  (the own pass reports its own crash)
                fps_now = None
            if fps_now:
                scan_ids, reuse = cache_plan(shots, fps_now, old)
        todo = shots if scan_ids is None else [s for s in shots if s.get("id") in scan_ids]
        if sectioned:
            if scan_ids is None:
                spans = [(0.0, dur)]
            else:                                               # runs of shots to scan
                spans = []
                for s in todo:
                    if spans and abs(spans[-1][1] - s["start"]) < 1e-3:
                        spans[-1] = (spans[-1][0], s["end"])
                    else:
                        spans.append((s["start"], s["end"]))
                if spans and abs(spans[-1][1] - shots[-1]["end"]) < 1e-3:
                    spans[-1] = (spans[-1][0], dur)
            kfs = keyframes(video)
            starts = [s["start"] for s in shots] if shots else kfs
            cores = plan_sections(spans, starts, nsec, fps) if spans else []
            secs = []
            if cores and (run_("frame_scan") or run_("loop_scan") or run_("render_scan")):
                secs = tm("cut_sections", make_sections, video, cores, dur, fps, kfs, out / "_sections")
            elif run_("render_scan"):                           # nothing to scan: the project's source check alone
                secs_src = tm("cut_sections", make_sections, video, [(0.0, min(dur, 1.0))], dur, fps, kfs,
                              out / "_sections")
                futs["render_src"] = io.submit(tm, "render_scan", held(sec_render_scan), secs_src[0], out, project)
            for s in secs:                                      # the longest first: frame_scan is pure Python
                if run_("frame_scan"):
                    futs[("frame", s["i"])] = io.submit(tm, "frame_scan", held(sec_frame_scan), s, designed_file)
            if run_("motion") and cores:
                msecs = [{"i": i, "core": c} for i, c in enumerate(cores)]
                futs["motion"] = side.submit(tm, "motion", motion_parallel, video, a.timeline, msecs, out, pool, dur)
            for s in secs:
                if run_("loop_scan"):
                    futs[("loop", s["i"])] = io.submit(tm, "loop_scan", held(sec_loop_scan), s)
                if run_("render_scan"):
                    futs[("render", s["i"])] = io.submit(tm, "render_scan", held(sec_render_scan), s, out,
                                                         project if s["i"] == 0 else None)
            if run_("halo") and cores:
                hsecs = [{"i": i, "core": c} for i, c in enumerate(cores)]
                futs["halo"] = side.submit(tm, "halo", halo_parallel, video, a.timeline, hsecs, out, pool, dur)
        else:
            if run_("render_scan"):
                futs["render_whole"] = io.submit(tm, "render_scan", held(scan_render), video, out, project)
            if run_("loop_scan"):
                futs["loop_whole"] = io.submit(tm, "loop_scan", held(scan_loops), video, out)
            if run_("frame_scan"):
                futs["frame_whole"] = io.submit(tm, "frame_scan", held(scan_frames), video, out, designed_file)
            if run_("motion"):
                futs["motion"] = side.submit(tm, "motion", held(motion_rows), video, a.timeline, out)
            if run_("halo"):
                futs["halo"] = side.submit(tm, "halo", held(halo_rows), video, a.timeline, out)
        if run_("cut_strips"):
            futs["cut_strips"] = side.submit(tm, "cut_strips", held(scan_strips), video, out)
        if run_("audio"):
            futs["audio"] = side.submit(tm, "audio", held(audio_pass), video, dur, meta.get("chapters"))
        if run_("music"):
            futs["music"] = side.submit(tm, "music", music_check, video, a.voice, a.music, meta.get("chapters"), sfx=a.sfx)
        if run_("lead_in") and any(s.get("src") for s in todo):
            futs["lead_in"] = side.submit(tm, "lead_in", held(lead_in_check), video, todo, inner)
        if run_("reframe") and any(s.get("src") for s in todo):
            futs["reframe"] = side.submit(tm, "reframe", held(reframe_rows), video, todo, inner)
        if run_("title"):
            futs["title"] = side.submit(tm, "title_readability", held(title_scan), video, shots, out, inner,
                                        None if scan_ids is None else scan_ids, meta.get("word_clock") or ())

        # the own pass (its decode ran in parallel above)
        if want("own"):
            try:
                feats = feats_f.result()
                if key and fps_now is None:
                    fps_now = fingerprints(feats["smalls"], shots, fps)
                r, data = tm("own_pass", own_pass, video, fps, designed, a.vignette_free, feats)
                del feats
                rows += r
                own_cuts = len(data["cuts"])
                if "plan" not in skip:
                    rows += tm("cut_plan", cut_plan_checks, data, fps, shots, meta, designed)
                if "stutter" not in skip:
                    rows += stutter_check(data, fps, shots, video)
            except Exception as e:                              # noqa: BLE001
                errors["own"] = repr(e)
                data = None

        def get(name):
            try:
                return futs[name].result()
            except Exception as e:                              # noqa: BLE001
                errors[name if isinstance(name, str) else f"{name[0]}_scan s{name[1]:02d}"] = repr(e)
                return None

        results = {k: {} for k in CACHED}                       # per shot, for the cache
        cached = (lambda kind: cached_payloads(old, reuse, kind)) if reuse else (lambda kind: {})
        # whole-film scanners, sectioned: merged, plus the reused shots' hits
        if sectioned:
            if run_("frame_scan"):
                parts = [(s, j) for s in secs if (j := get(("frame", s["i"]))) is not None]
                m = merge_frame_scan(parts, fps)
                for sid, pay in cached("frame").items():
                    for k_, v_ in pay.items():
                        m.setdefault(k_, []).extend(v_)
                for k_, v_ in m.items():
                    if isinstance(v_, list):
                        v_.sort(key=_t_of)
                        for sid, xs in by_shot(v_, todo).items():
                            results["frame"].setdefault(sid, {})[k_] = xs
                for k_ in FRAME_SCAN_KEYS:
                    m.setdefault(k_, [])
                blk = {k_ for k_, v_ in FRAME_SCAN_KEYS.items() if v_[2]}
                m["blocking"] = sum(len(v_) for k_, v_ in m.items() if k_ in blk and isinstance(v_, list)) + \
                    m.get("other_blocking", 0)
                (out / "frame_scan.json").write_text(json.dumps(m, indent=0, default=str), encoding="utf-8")
                rows += frame_rows(m)
            if run_("loop_scan"):
                m = merge_loop_scan([(s, j) for s in secs if (j := get(("loop", s["i"]))) is not None])
                for sid, pay in cached("loop").items():
                    m["loops"] += pay.get("loops", [])
                    m["freezes"] += pay.get("freezes", [])
                m["loops"].sort(key=_t_of)
                m["freezes"].sort(key=_t_of)
                for k_ in ("loops", "freezes"):
                    for sid, xs in by_shot(m[k_], todo).items():
                        results["loop"].setdefault(sid, {})[k_] = xs
                (out / "loop_scan.json").write_text(json.dumps(m, indent=0), encoding="utf-8")
                rows += loop_rows(m)
            if run_("render_scan"):
                parts = [(s, j) for s in secs if (j := get(("render", s["i"]))) is not None]
                if "render_src" in futs and (j := get("render_src")) is not None:
                    parts.append(({"core": (0, 0), "off": 0.0}, {"gpu_filter": j.get("gpu_filter", [])}))
                m = merge_render_scan(parts)
                for sid, pay in cached("render").items():
                    for k_ in ("flash", "shape", "frozen"):
                        m[k_] += pay.get(k_, [])
                for k_, when in (("flash", _t_of), ("shape", _t_of), ("frozen", lambda x: x["t1"])):
                    m[k_].sort(key=when)
                    for sid, xs in by_shot(m[k_], todo, when).items():
                        results["render"].setdefault(sid, {})[k_] = xs
                gb = [g for g in m["gpu_filter"] if g.get("sev") == "blocker"]
                m["blockers"] = {"flash": len(m["flash"]), "shape": len(m["shape"]), "gpu-filter": len(gb)}
                m["warnings"] = {"frozen": len(m["frozen"]), "filter-to-check": len(m["gpu_filter"]) - len(gb)}
                (out / "render_scan").mkdir(parents=True, exist_ok=True)
                (out / "render_scan" / "render_scan.json").write_text(json.dumps(m, indent=1, default=str), encoding="utf-8")
                rows += render_rows(m)
        else:
            for name in ("render_whole", "loop_whole", "frame_whole"):
                if name in futs and (r := get(name)) is not None:
                    rows += r
        # motion and halo: sectioned, their rows are made again from the raw hits of the merged JSON plus the
        # reused shots' hits
        for name, kind in (("motion", "motion"), ("halo", "halo")):
            if name in futs:
                r = get(name)
                if r is None:
                    continue
            elif run_(name) and sectioned and reuse:            # nothing to scan: the reused hits alone
                r = []
            else:
                continue
            if sectioned and (a.timeline or kind == "motion"):
                js = out / f"{name}_scan" / f"{name}_scan.json"
                raw = json.loads(js.read_text(encoding="utf-8")) if name in futs and js.exists() else {}
                hits_now = raw.get("hits", [])
                for sid, xs in by_shot(hits_now, todo, lambda x: x.get("shot_start", x.get("t"))).items():
                    results[kind][sid] = xs
                allh = sorted(hits_now + [h for pay in cached(kind).values() for h in pay], key=lambda x: x["t"])
                if kind == "motion":
                    import motion_scan
                    r = motion_scan.gate_rows(allh, bool(a.timeline))
                else:
                    import halo_scan
                    notes = dict(raw.get("not_flagged", {}))
                    if reuse:
                        notes["shots reused from the last run"] = len(reuse)
                    r = halo_scan.gate_rows(allh, len(halo_scan.events_from_timeline(a.timeline)), notes, True)
            rows += r
        for name, kind in (("lead_in", "lead"), ("reframe", "reframe")):
            r = get(name) if name in futs else ([dict(check=name, gate="14" if name == "lead_in" else "10",
                                                      source="qa_gate" if name == "lead_in" else "reframe_check",
                                                      count=0, blocker=False, hits=[])] if run_(name) and reuse else None)
            if r is None:
                continue
            for sid, xs in by_shot(r[0]["hits"], todo).items():
                results[kind][sid] = xs
            extra = [h for pay in cached(kind).values() for h in pay]
            if extra:
                r[0]["hits"] = sorted(r[0]["hits"] + extra, key=lambda x: x["t"])
                r[0]["count"] = len(r[0]["hits"])
            rows += r
        if run_("title"):
            res = get("title") if "title" in futs else None
            n_l, t_hits, rep = res if res else (0, [], out / "title_readability" / "report.json")
            for sid, xs in by_shot(t_hits, todo).items():
                results["title"][sid] = xs
            extra = [h for pay in cached("title").values() for h in pay]
            if res or extra or reuse:
                if extra or (reuse and not res):
                    import title_readability as tr_
                    n_l = len(tr_.plan(scenes_of(shots))[0])
                if n_l or t_hits or extra:
                    rows += title_rows_from(n_l, sorted(t_hits + extra, key=lambda x: x["t"]), rep, strict=a.strict, own=own_scenes(shots, meta))
        for name in ("cut_strips", "audio", "music"):
            if name in futs and (r := get(name)) is not None:
                rows += r
        if key and fps_now and not errors:
            try:
                save_cache(out / "cache", key, shots, fps_now, results, old, reuse)
            except Exception as e:                              # noqa: BLE001  (a run without a cache still counts)
                print(f"qa_gate: cache not written ({e!r})", flush=True)
    finally:
        io.shutdown(wait=True)
        side.shutdown(wait=True)
        if pool:
            pool.shutdown(wait=True)
    if "own" not in skip and "own" not in errors:
        rows = confirm_bands(rows)
    if data is not None:
        rows = filter_repeats(rows, data, fps, shots, designed)
        del data
    if shots or meta:
        rows += timeline_checks(shots, meta)
    rows = drawn_shapes(own_colour(card_bars(rows, shots)), shots, project)
    if not a.strict:
        rows = excuse_designed(rows, designed, fx_times(shots, meta))
    if sectioned:
        import shutil
        shutil.rmtree(out / "_sections", ignore_errors=True)
    scan_note = (f"{len(todo)} of {len(shots)} shots scanned, {len(reuse)} reused from the last run (OUT/cache)"
                 if reuse else None)

    blockers = sum(r["count"] for r in rows if r["blocker"])
    for name, e in errors.items():
        rows.append(dict(check="CRASHED", gate="", source=name, count=1, blocker=True, hits=[], note=e))
    verdict = "FAIL" if blockers or errors else ("PASS" if not skip else "PASS (incomplete)")
    if not shots and not blockers and not errors:
        verdict = "NOT A DELIVERY PASS (no timeline)"   # cuts inside shots unchecked: a stray piece of another shot passes

    print(f"\n{'check':18s} {'gate':6s} {'source':12s} {'count':>6s}  status")
    print("-" * 56)
    for r in rows:
        if r.get("hidden"):
            continue
        st = ("BLOCK" if r["count"] else "ok") if r["blocker"] else ("look" if r["count"] else "-")
        if r.get("status") in ("not measured", "no speech"):
            st = r["status"].upper()
        print(f"{r['check']:18s} {r['gate']:6s} {r['source']:12s} {r['count']:6d}  {st}")
    print("-" * 56)
    for r in rows:
        if r.get("hidden"):
            continue
        if (r["blocker"] or r["check"] == "short_shot") and r["count"] and r["hits"]:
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
    if scan_note:
        print(f"  cache: {scan_note}")
    timing = {k: {"wall_s": round(v[1] - v[0], 1), "busy_s": round(v[2], 1), "from_s": round(v[0] - t_start, 1)}
              for k, v in sorted(T.items(), key=lambda kv: kv[1][0])}
    if timing:
        print("  time per check (wall from start; busy = summed over its parallel pieces): " +
              ", ".join(f"{k} {v['wall_s']:.0f} s" for k, v in sorted(timing.items(), key=lambda kv: -kv[1]["wall_s"])[:10]))
    print(f"\n{verdict}: {blockers} blocker hit(s){', ' + str(len(errors)) + ' crashed check(s)' if errors else ''}"
          f"   ({time.time() - t_start:.0f} s)   -> {out / 'qa_gate.json'}")
    print("Then the by-eye pass of references/editing-qa.md (cut sheets, shot sheet, device sheet, part starts, a listen).")

    (out / "qa_gate.json").write_text(json.dumps({
        "video": str(video), "fps": fps, "duration": dur, "verdict": verdict, "complete": not skip and not errors,
        "blockers": blockers, "skipped": sorted(skip), "errors": errors, "own_pass_cuts": own_cuts,
        "timeline": a.timeline, "jobs": jobs, "sections": nsec if sectioned else 1, "hwdec": hw or "cpu",
        "strict": a.strict, "cache": scan_note, "wall_s": round(time.time() - t_start, 1), "timing": timing,
        "not_measured": [r["check"] for r in rows if r.get("status") == "not measured"], "checks": rows}, indent=1, default=str), encoding="utf-8")
    sys.exit(1 if blockers or errors else 0)


if __name__ == "__main__":
    main()
