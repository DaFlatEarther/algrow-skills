#!/usr/bin/env python3
"""
Compare a draft's analysis with the reference's (a single analysis.json or merged.json).

    python compare.py REFERENCE.json DRAFT.json [--json report.json]
    python compare.py REFERENCE.json STILLS_DIR [--timeline TIMELINE] [--json report.json]
    python compare.py REFERENCE.json --stills STILLS_DIR --timeline TIMELINE [--json report.json]
    ... [--camera REF/camera/camera_moves.json DRAFT/camera/camera_moves.json]   (analyze.py camera records: move mix,
        speeds, easing, shake amplitude / frequency, punch-ins, whips, focus pulls and how they sit on triggers)
    ... [--lighting REF/look/look.json DRAFT/look/look.json]   (analyze.py look lighting: key direction, key-to-fill
        ratio, falloff, light pool, shadow hardness, colour temperature, bloom, black and white levels)

Pace: when both sides carry a pace block (analyze.py / analyze.py merge, from analyze.py changes; a --timeline draft
gets one from its shots), cuts per minute are scored per segment type: the draft's documentary stretches against
the reference's documentary stretches, its montage beats against the reference's montage beats.

Without a rendered draft: the look (brightness, saturation, contrast, warmth, detail) is measured on snapshot
stills (PNG / JPG, e.g. `hyperframes snapshot` output; contact sheets are skipped) the same way analyze.py
measures it, and the pacing (cuts per minute, shot lengths, hook pacing) comes from the timeline: a JSON (or
a JS file with one object literal) holding shots / scenes / clips as {start, dur} / {t0, t1} /
{start, end} / [id, start, dur(, pieces)] (pieces = cuts inside the scene + 1), or an EDL with back-to-back
"clips" with "dur". Every reference metric that cannot be measured that way (motion, cadence, camera moves,
seams, audio, speech, faces) is listed as left out, not scored.

Each metric: PASS (within tolerance), CLOSE (within 2x tolerance), OFF. The tolerance is the
reference's own spread when merged.json has one, otherwise a fixed per-metric default.
The words are hints, worst first: they say where to look. Other words or another picture give an OFF on an effect
that is right, so the eye decides, and no kit is kept open by a number (run.py asks for the strip and a verdict).
"""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))   # helper modules live in scripts/lib
if __name__ == "__main__" and _sys.argv[1:2] == ["prove"]:           # an order for the camera of the kit: nothing else is loaded while it waits
    for _s in (_sys.stdout, _sys.stderr):
        _s.reconfigure(encoding="utf-8", errors="replace")
    import proof_desk
    _code = proof_desk.ask(_sys.argv[2:])
    if _code is not None:
        _sys.exit(_code)
import frontdoor  # noqa: E402  (shared CPU priority + sub-commands)
if __name__ == "__main__":
    if _sys.argv[1:2] == ["diff"] and "device" in _sys.argv:
        import atexit
        atexit.register(print, "OFF is a hint, not a fault: look at the strip. Repair once what a viewer would see; the number need not become PASS.")
    frontdoor.COMPARE["prove"] = ("prove", "film effects, lay them under the channel's moments, measure and check them, many at once -> strip.jpg")
    frontdoor.start("compare.py", frontdoor.COMPARE, "REF/analysis.json DRAFT   (reference vs draft, PASS / CLOSE / OFF)")
import argparse
import json
import re
import sys
from pathlib import Path

IMG = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

# metric path, label, default tolerance (relative unless abs=True), absolute?
METRICS = [
    ("cuts_per_min", "cuts per minute", 0.15, False),
    ("shot_len.mean", "average shot length (s)", 0.15, False),
    ("shot_len.median", "median shot length (s)", 0.15, False),
    ("shot_len.p10", "short shots p10 (s)", 0.25, False),
    ("shot_len.p90", "long shots p90 (s)", 0.25, False),
    ("first_30s_cuts_per_min", "hook pacing, first 30 s", 0.2, False),
    ("transitions.seams.bare_share", "share of bare cuts", 0.15, True),
    ("transitions.seams.reframe_share", "share of reframe cuts", 0.1, True),
    ("transitions.black_transitions_per_min", "black transitions per min", 0.5, True),
    ("energy.median", "motion inside shots", 0.25, False),
    ("energy.calm_share", "share of calm seconds", 0.15, True),
    ("energy.first_2s_vs_median", "hook energy, first 2 s", 0.3, False),
    ("energy.peak_at_pct", "where the energy peaks", 0.2, True),
    ("cadence.share.ones", "shots animated on ones", 0.15, True),
    ("cadence.hold_share_mean", "held frames inside shots", 0.1, True),
    ("returns.share", "shots that return to an earlier setup", 0.1, True),
    ("camera_moves.static", "share of static shots", 0.12, True),
    ("camera_moves.zoom_in", "share of zoom-in shots", 0.1, True),
    ("camera_moves.zoom_out", "share of zoom-out shots", 0.08, True),
    ("camera_moves.pan_left", "share of pan-left shots", 0.08, True),
    ("camera_moves.pan_right", "share of pan-right shots", 0.08, True),
    ("look.brightness", "brightness", 0.06, True),
    ("look.saturation", "saturation", 0.06, True),
    ("look.contrast", "contrast", 0.04, True),
    ("look.warmth", "warmth", 0.04, True),
    ("look.edge_density", "detail / text density", 0.03, True),
    ("faces.shots_with_face", "shots with a face", 0.12, True),
    ("audio.integrated_lufs", "loudness (LUFS)", 1.5, True),
    ("audio.loudness_range_lu", "loudness range (LU)", 2.0, True),
    ("audio.silences_per_min", "pauses per minute", 0.3, False),
    ("audio.sfx_spike_on_cuts", "sound hits on cuts", 0.15, True),
    ("speech.wpm_while_speaking", "speaking speed (wpm)", 0.08, False),
]


def get(d, dotted):
    for p in dotted.split("."):
        if not isinstance(d, dict) or p not in d:
            return None
        d = d[p]
    return d if isinstance(d, (int, float)) and not isinstance(d, bool) else None


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def load_timeline(path):
    """[(start, dur, pieces)] from a timeline JSON / JS object / EDL."""
    txt = Path(path).read_text(encoding="utf-8")
    try:
        d = json.loads(txt)
    except json.JSONDecodeError:
        i, j = txt.find("{"), txt.rfind("}")
        if i < 0 or j <= i:
            sys.exit(f"{path}: no JSON object found")
        body = re.sub(r",(\s*[}\]])", r"\1", txt[i:j + 1])          # trailing commas of JS literals
        d = json.loads(body)
    items = None
    if isinstance(d, list):
        items = d
    else:
        for k in ("shots", "scenes", "clips", "cuts", "timeline"):
            if isinstance(d.get(k), list) and d[k]:
                items = d[k]
                break
    if not items:
        sys.exit(f"{path}: no shots / scenes / clips list")
    out, t = [], 0.0
    for it in items:
        st = du = None
        pieces = 1
        if isinstance(it, (list, tuple)):
            nums = [_num(v) for v in it if _num(v) is not None]
            if len(nums) >= 2:
                st, du = nums[0], nums[1]
                if len(nums) >= 3 and float(nums[2]).is_integer() and nums[2] >= 1:
                    pieces = int(nums[2])
        elif isinstance(it, dict):
            st = _num(it.get("start", it.get("t0", it.get("from", it.get("at")))))
            du = _num(it.get("dur", it.get("duration")))
            en = _num(it.get("end", it.get("t1", it.get("to"))))
            if du is None and st is not None and en is not None:
                du = en - st
            pieces = int(_num(it.get("pieces")) or 1)
        if du is None:
            continue
        if st is None:                       # EDL: clips back to back
            st = t
        out.append((st, du, max(1, pieces)))
        t = st + du
    return sorted(out)


def pct(vals, q):
    v = sorted(vals)
    if not v:
        return None
    k = (len(v) - 1) * q / 100
    i = int(k)
    return v[i] + (v[min(i + 1, len(v) - 1)] - v[i]) * (k - i)


def summary_from_timeline(shots):
    """pacing metrics like analyze.py's, from planned shots (scene pieces split evenly)"""
    lens, starts = [], []
    for st, du, n in shots:
        for k in range(n):
            lens.append(du / n)
            starts.append(st + k * du / n)
    total = max(st + du for st, du, _ in shots) - min(st for st, _, _ in shots)
    cuts = len(lens) - 1
    first = [x for x in starts[1:] if x < 30.0]
    lens_s = sorted(lens)
    return {"cuts_per_min": cuts / total * 60 if total > 0 else None,
            "shot_len": {"mean": sum(lens) / len(lens), "median": pct(lens_s, 50),
                         "p10": pct(lens_s, 10), "p90": pct(lens_s, 90)},
            "first_30s_cuts_per_min": len(first) / min(30.0, total) * 60 if total > 0 else None,
            "duration": total, "_starts": starts}


def summary_from_stills(folder):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import cv2
    from style_stats import frame_stats
    files = sorted(f for f in Path(folder).iterdir() if f.suffix.lower() in IMG
                   and not re.search(r"sheet|contact|grid|strip", f.name, re.I))
    if not files:
        sys.exit(f"{folder}: no stills (png/jpg)")
    # one still per thread (cv2 and numpy release the GIL): an end review's ~700 film stills in seconds, same numbers
    import os
    from concurrent.futures import ThreadPoolExecutor

    def one(f):
        im = cv2.imread(str(f))
        return frame_stats(im, with_text=False) if im is not None else None
    with ThreadPoolExecutor(max_workers=max(2, min(12, (os.cpu_count() or 4) * 3 // 4))) as ex:
        recs = [r for r in ex.map(one, files) if r is not None]
    look = {k: sum(r[k] for r in recs) / len(recs)
            for k in ("brightness", "saturation", "contrast", "warmth", "edge_density")}
    return {"look": look}, len(recs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("reference")
    ap.add_argument("draft", nargs="?", help="the draft's analysis.json, or a folder of snapshot stills")
    ap.add_argument("--stills", help="folder of snapshot stills of the draft (instead of a rendered draft)")
    ap.add_argument("--timeline", help="the draft's timeline / EDL JSON (shots with start + dur): pacing")
    ap.add_argument("--json")
    ap.add_argument("--lighting", nargs=2, metavar=("REF_LOOK", "DRAFT_LOOK"),
                    help="also score the lighting: look.json of the reference and of the draft, from look_grade.py")
    ap.add_argument("--camera", nargs=2, metavar=("REF_CAMERA", "DRAFT_CAMERA"),
                    help="also score the camera moves: camera_moves.json (or a camera summary) of the reference "
                         "and of the draft, from camera_moves.py")
    a = ap.parse_args()
    ref = json.loads(Path(a.reference).read_text(encoding="utf-8"))["summary"]
    stills = a.stills or (a.draft if a.draft and Path(a.draft).is_dir() else None)
    left_out = []
    if a.draft and not stills:
        dra = json.loads(Path(a.draft).read_text(encoding="utf-8"))["summary"]
    elif stills or a.timeline:
        dra, n_st = {}, 0
        if stills:
            st_sum, n_st = summary_from_stills(stills)
            dra.update(st_sum)
        if a.timeline:
            dra.update(summary_from_timeline(load_timeline(a.timeline)))
        measured = {k for k, *_ in METRICS if get(dra, k) is not None}
        left_out = [lab for k, lab, *_ in METRICS if k not in measured and get(ref, k) is not None]
        print(f"draft from {'%d stills in %s' % (n_st, stills) if stills else 'no stills'}"
              f"{' + timeline ' + a.timeline if a.timeline else ' (no timeline: pacing left out)'}")
    else:
        sys.exit("give the draft's analysis.json, a stills folder (--stills) and/or --timeline")
    spread = ref.get("spread", {})
    rows = []
    for key, label, tol, absolute in METRICS:
        rv, dv = get(ref, key), get(dra, key)
        if rv is None and dv is None:
            continue
        if key.startswith("camera_moves.") and not left_out:
            rv, dv = rv or 0.0, dv or 0.0
        if left_out and (dv is None):
            continue
        if rv is None or dv is None:
            rows.append((label, rv, dv, "n/a", 0))
            continue
        t = tol if absolute else abs(rv) * tol
        if key in spread and spread[key]["max"] > spread[key]["min"]:
            t = max(t, (spread[key]["max"] - spread[key]["min"]) / 2)
        t = t or 1e-6
        err = abs(dv - rv) / t
        status = "PASS" if err <= 1 else ("CLOSE" if err <= 2 else "OFF")
        rows.append((label, rv, dv, status, err))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import shot_changes as shc
    if not dra.get("pace") and dra.get("_starts") and dra.get("duration"):
        t0_ = min(dra["_starts"])
        dra["pace"] = shc.pace([{"t": x - t0_, "kind": "cut", "change": True} for x in dra["_starts"][1:]], dra["duration"])
    if ref.get("pace") and dra.get("pace"):   # pace per segment type (one detector for every tool: shot_changes.py)
        for r in shc.compare_pace(ref["pace"], dra["pace"]):
            if r["status"] != "n/a":
                rows.append(("pace: " + r["metric"], r["reference"], r["ours"], r["status"], r["err"]))
    if a.lighting:
        import look_grade as lg
        for r in lg.light_rows(lg.load_lighting(a.lighting[0]), lg.load_lighting(a.lighting[1])):
            if r["status"] != "n/a":
                rows.append(("lighting: " + r["metric"], r["reference"], r["ours"], r["status"], r["err"]))
    if a.camera:   # the camera-move records (camera_moves.py): mix, speeds, easing, shakes, punch-ins, whips, triggers
        import camera_moves as cm
        for r in cm.compare_rows(cm.load_summary(a.camera[0]), cm.load_summary(a.camera[1])):
            if r["status"] != "n/a":
                rows.append(("camera: " + r["metric"], r["reference"], r["ours"], r["status"], r["err"]))
    print(f"{'metric':42} {'reference':>10} {'draft':>10}  status")
    for label, rv, dv, st, err in sorted(rows, key=lambda r: -r[4]):
        fmt = lambda v: "-" if v is None else f"{v:.3f}"
        hint = ""
        if st in ("OFF", "CLOSE") and rv is not None and dv is not None:
            hint = "  (raise)" if dv < rv else "  (lower)"
        print(f"{label:42} {fmt(rv):>10} {fmt(dv):>10}  {st}{hint}")
    n = {s: sum(1 for r in rows if r[3] == s) for s in ("PASS", "CLOSE", "OFF")}
    print(f"\nPASS {n['PASS']}  CLOSE {n['CLOSE']}  OFF {n['OFF']}")
    if left_out:
        print("Left out (not measurable from stills + timeline; check them on a render): " + ", ".join(left_out))
        print("Stills are a handful of chosen frames: the look numbers are rougher than a render's.")
    print("Numbers only cover measurable things: also compare contact sheets and device strips side by side.")
    if a.json:
        rep_rows = [{"metric": r[0], "reference": r[1], "draft": r[2], "status": r[3]} for r in rows]
        rep_rows += [{"metric": lab, "reference": None, "draft": None, "status": "left out"} for lab in left_out]
        Path(a.json).write_text(json.dumps(rep_rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
