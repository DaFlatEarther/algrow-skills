#!/usr/bin/env python3
"""
qa_gate.py doctor - WHY each black or frozen moment of a render happened, and which parts to render again (gate rows 1, 3).

    python qa_gate.py doctor QA_GATE_DIR_OR_JSON --timeline TIMELINE.json [--parts parts.json] [--root DIR]
                            [--video FINAL.mp4] [--out DIR]

Reads every black / frozen event qa_gate found (flash, black_frame, freeze, freezedetect, short_freeze, frozen),
places it on the part joins and the shot timeline, and gives it ONE cause:
  join      within 0.3 s of a boundary between two render parts: a part failed, came out short, or was encoded with
            other settings than its neighbours -> render both parts again (or re-join them re-encoded)
  ran out   inside a footage shot, past the end of its source window (window shorter than its time on screen, the
            clip froze on its last frame) -> fix the shot in the builder: a longer window, a split shot, or a slow-down
            (>= 0.8x, blended / interpolated below that); then render its part
  in clip   the shot's own source is black / still at that moment (its own black cut, a freeze frame) -> a new window
            (source.py window) or another clip; then render its part. Rendering again alone shows the same frames.
  render    the source plays fine there: frames were lost while rendering (memory, a crashed worker) -> render that part
            again, alone, with fewer workers
  design    not a defect: black with a bright pixel (max luma >= 90: a dark designed card with text or lines), a graphic
            fading in from black in its first 1 s, or a graphic holding still inside its own shot
Prints a table and the parts to render again; writes OUT/doctor.json and OUT/doctor.md. Never loops: a problem still
there after its part was rendered again is not a render problem - fix it by hand (another window or clip).

parts.json: [{"part": 1, "t0": 0.0, "t1": 79.17}, ...] (also "start"/"end"). Timeline: qa_gate's format; footage
shots carry "src", "src_in", "src_out" (or "src_dur") and optionally "speed" (< 1 = slowed). --root resolves relative
"src" paths (default: the timeline's folder). CPU only, low priority.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]          # lib + scripts (qa_gate)
import qa_gate  # noqa: E402

JOIN_TOL = 0.3
FADE_IN = 1.0
DESIGN_YMAX = 90
BLACK_CHECKS = {"flash", "black_frame"}
FROZEN_CHECKS = {"freeze", "freezedetect", "short_freeze", "frozen"}


def _t(h):
    if isinstance(h, (int, float)):
        return float(h)
    if isinstance(h, dict):
        for k in ("t", "t0", "start"):
            if isinstance(h.get(k), (int, float)):
                return float(h[k])
    return None


def ymax(video, t):
    """the brightest pixel of the DARKEST frame in [t-0.07, t+0.13] (a hit time can be a frame off): ~16 for a lost
    frame, >= 90 for a dark designed card with text or lines"""
    p = qa_gate.run(["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-ss", f"{max(0.0, t - 0.07):.3f}", "-t", "0.2", "-i", str(video),
                     "-an", "-vf", "signalstats,metadata=print", "-f", "null", "-"],
                    capture_output=True, text=True, errors="replace")
    avg = [float(x) for x in re.findall(r"YAVG=(\d+(?:\.\d+)?)", p.stderr)]
    mx = [float(x) for x in re.findall(r"YMAX=(\d+(?:\.\d+)?)", p.stderr)]
    if not avg or len(avg) != len(mx):
        return None
    return mx[min(range(len(avg)), key=lambda i: avg[i])]


def black_stretches(video):
    """the doctor's own pass: every black stretch >= 0.05 s of the film (the scanners report one- or two-frame flashes;
    a source's own black cut of 3+ frames is found here)"""
    p = qa_gate.run(["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-i", str(video), "-an", "-vf", "blackdetect=d=0.05:pix_th=0.10",
                     "-f", "null", "-"], capture_output=True, text=True, errors="replace")
    return [float(m) for m in re.findall(r"black_start:(\d+(?:\.\d+)?)", p.stderr)]


def src_state(path, at, kind, span=0.4):
    """is the source itself black / still around `at` (file seconds)? -> "in clip" | "clean" | None"""
    if not path or not Path(path).is_file():
        return None
    vf = "blackdetect=d=0.03:pix_th=0.10" if kind == "black" else "freezedetect=n=0.003:d=0.25"
    p = qa_gate.run(["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-ss", f"{max(0.0, at - 0.15):.3f}", "-t", f"{span:.3f}",
                     "-i", str(path), "-an", "-vf", vf, "-f", "null", "-"], capture_output=True, text=True, errors="replace")
    return "in clip" if ("black_start" if kind == "black" else "freeze_start") in p.stderr else "clean"


def load_parts(path):
    if not path:
        return []
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    d = d.get("parts", d) if isinstance(d, dict) else d
    out = []
    for i, p in enumerate(d):
        a = float(p.get("t0", p.get("start", 0.0)))
        b = float(p.get("t1", p.get("end", a + float(p.get("dur", 0)))))
        out.append({"k": p.get("part", i + 1), "t0": a, "t1": b})
    return sorted(out, key=lambda p: p["t0"])


def diagnose(gate, shots, parts, video, root):
    events = []
    for r in gate.get("checks", []):
        name = r.get("check")
        kind = "black" if name in BLACK_CHECKS else ("frozen" if name in FROZEN_CHECKS else None)
        if not kind:
            continue
        for h in r.get("hits", []):
            t = _t(h)
            if t is not None:
                events.append((t, kind, name))
    if video and Path(str(video)).is_file():
        events += [(t, "black", "blackdetect") for t in black_stretches(video)]
    merged = []
    for t, kind, name in sorted(events):                        # one event per 0.3 s and kind (scanners overlap)
        if merged and merged[-1]["kind"] == kind and t - merged[-1]["t"] < 0.3:
            merged[-1]["found_by"].add(name)
            continue
        merged.append({"t": t, "kind": kind, "found_by": {name}})
    joins = [(p["t0"], parts[i - 1]["k"], p["k"]) for i, p in enumerate(parts) if i]
    out = []
    for ev in merged:
        t, kind = ev["t"], ev["kind"]
        part = next((p["k"] for p in parts if p["t0"] - 0.01 <= t < p["t1"]), None)
        sh = next((s for s in shots if s["start"] - 0.02 <= t < s["end"]), None)
        rec = {"t": round(t, 3), "time": qa_gate.fmt_t(t), "kind": kind, "found_by": sorted(ev["found_by"]),
               "part": part, "shot": sh.get("id") if sh else None, "fix_parts": []}
        j = next((x for x in joins if abs(t - x[0]) <= JOIN_TOL), None)
        footage = bool(sh and sh.get("src"))
        if j:
            rec.update(cause="join", why=f"at the join of parts {j[1]} and {j[2]}", fix_parts=[j[1], j[2]])
        elif sh and not footage and kind == "black" and t - sh["start"] < FADE_IN:
            rec.update(cause="design", why="a graphic fading in from black at its start")
        elif sh and not footage and kind == "frozen":
            rec.update(cause="design", why="a graphic holding still inside its own shot")
        elif kind == "black" and (ymax(video, t) or 0) >= DESIGN_YMAX:
            rec.update(cause="design", why="a dark frame with text or lines (max luma >= 90): a designed card")
        elif footage:
            speed = float(sh.get("speed", 1.0) or 1.0)
            into = (t - sh["start"]) * speed
            win = None
            if "src_in" in sh and "src_out" in sh:
                win = float(sh["src_out"]) - float(sh["src_in"])
            elif "src_dur" in sh:
                win = float(sh["src_dur"])
            src = Path(str(sh["src"]))
            src = src if src.is_absolute() else Path(root) / src
            at = float(sh.get("src_in", 0.0)) + into
            fdur = qa_gate.probe(src)[1] if src.is_file() else None
            if (win is not None and into > win - 0.05) or (fdur is not None and at > fdur - 0.05):
                rec.update(cause="ran out", why=f"shot {sh.get('id')}: {into:.2f} s into a {win if win is not None else fdur:.2f} s "
                                                f"window - the clip ran out and held its last frame", fix_parts=[part],
                           fix="a longer window, a split shot or a slow-down >= 0.8x (blended below), then this part")
            else:
                st = src_state(src, at, kind)
                if st == "in clip":
                    rec.update(cause="in clip", why=f"shot {sh.get('id')}: the source itself is "
                                                    f"{'black' if kind == 'black' else 'still'} at {at:.2f} s",
                               fix_parts=[part], fix="another window (clean_window.py find) or another clip, then this part")
                elif st == "clean":
                    rec.update(cause="render", why=f"shot {sh.get('id')}: its source plays fine at {at:.2f} s - frames lost "
                                                   "while rendering", fix_parts=[part],
                               fix="render this part again alone, with fewer workers")
                else:
                    rec.update(cause="render", why=f"shot {sh.get('id')}: source not found ({src.name}); likely lost frames",
                               fix_parts=[part])
        else:
            rec.update(cause="render", why="no footage shot here: frames lost while rendering", fix_parts=[part],
                       fix="render this part again alone, with fewer workers")
        rec["fix_parts"] = sorted({p for p in rec["fix_parts"] if p is not None})
        out.append(rec)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gate", help="qa_gate output folder or its qa_gate.json")
    ap.add_argument("--timeline", required=True)
    ap.add_argument("--parts")
    ap.add_argument("--root")
    ap.add_argument("--video")
    ap.add_argument("--out")
    a = ap.parse_args()
    qa_gate.lower_priority()
    gp = Path(a.gate)
    gp = gp / "qa_gate.json" if gp.is_dir() else gp
    gate = json.loads(gp.read_text(encoding="utf-8"))
    video = a.video or gate.get("video")
    shots, _ = qa_gate.load_timeline(a.timeline)
    parts = load_parts(a.parts)
    root = a.root or str(Path(a.timeline).resolve().parent)
    recs = diagnose(gate, shots, parts, video, root)
    out = Path(a.out) if a.out else gp.parent
    out.mkdir(parents=True, exist_ok=True)
    real = [r for r in recs if r["cause"] != "design"]
    rerender = sorted({p for r in real for p in r["fix_parts"]})
    builder = [r for r in real if r["cause"] in ("ran out", "in clip")]
    lines = [f"# Render doctor: {Path(str(video)).name}", "",
             f"{len(recs)} black / frozen moment(s): " + ", ".join(
                 f"{c} {sum(1 for r in recs if r['cause'] == c)}" for c in ("join", "ran out", "in clip", "render", "design")), "",
             "| time | kind | cause | part | shot | why | fix |", "|---|---|---|---|---|---|---|"]
    for r in recs:
        lines.append(f"| {r['time']} | {r['kind']} | {r['cause']} | {r['part']} | {r['shot']} | {r['why']} | {r.get('fix', '')} |")
    lines += ["", f"Fix in the builder first: {', '.join(str(r['shot']) for r in builder) or 'nothing'}",
              f"Then render these parts again: {', '.join(map(str, rerender)) or 'none'}",
              "Run qa_gate.py again on the new film. A moment that survives a re-render is not a render problem: fix it by hand."]
    (out / "doctor.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "doctor.json").write_text(json.dumps({"video": video, "events": recs, "rerender_parts": rerender,
                                                 "builder_fixes": [r["shot"] for r in builder]}, indent=1), encoding="utf-8")
    print("\n".join(lines))
    sys.exit(1 if real else 0)


if __name__ == "__main__":
    main()
