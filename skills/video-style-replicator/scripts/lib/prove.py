#!/usr/bin/env python3
"""
Prove rebuilt devices against their moments in the reference: render, score, and check for lost motion, in one command.

    python compare.py prove style                      # every device whose proof is missing or out of date
    python compare.py prove style --only D07,D12       # these ones
    python compare.py prove style --frames-only        # only the reference frames; needs just the moments (do this first)

Run it from the job folder. What it needs is written once per device, in style.json:

    "moment": "VIDEO_ID@4:12.3-4:15.6"      the exact seconds the rebuilt device plays, as the inventory writes times
    "box": [0.21, 0.16, 0.57, 0.66]         the effect itself in that picture: x, y, w, h as shares of the frame
    "full_frame": "whip to the next scene"  instead of a box, ONLY when the whole picture is the effect

The reference is the sweep's file of that video (reap/sweep.json), so nothing is downloaded. For each device:
  reap/style/zoom/<ID>/      the reference frames of the moment (frame_*.jpg, strip.jpg), and box.jpg: a grid to read the box
                             from, with the box drawn on it once there is one
  style/proof/<ID>/ours/     our clip, rendered at the reference's frame rate (kept when the composition did not change)
  style/proof/<ID>/          diff.json, worst.jpg, side_by_side.mp4 (lib/match_diff.py, device mode, on the box),
                             and proof.json: what was compared, with a fingerprint of the composition, moment and box
Your words and pictures differ from the reference's, so only the movement is scored. "same_words": true in the device's
entry also scores ink and colour.

A builder that works beside others writes these fields in style/parts/<ID>.json, which counts before style.json until the lead
has merged it there and deleted it. Give each builder's call its own --only: several calls can run at the same time.

As many devices at once as the computer has room for. A render that fails is tried once more, alone, at the end.
Exit 1 when a device could not be proven or a bar is OFF.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
COMPARE = HERE.parent / "compare.py"
SCORER = 1               # raise it when lib/match_diff.py measures differently: older proofs are then made again
WHOLE = 0.8              # a box over this share of the frame measures the background, not the effect
MOMENT = re.compile(r"(\S+)@(\d+(?::\d+)*(?:\.\d+)?)-(\d+(?::\d+)*(?:\.\d+)?)")


def secs(s):
    v = 0.0
    for p in str(s).split(":"):
        v = v * 60 + float(p)
    return v


def entry_errors(d):
    """what is wrong with a device's moment and box, in words; [] when it can be measured"""
    out, m = [], MOMENT.fullmatch(str(d.get("moment") or "").strip())
    if not m:
        out.append('no "moment" in style.json ("VIDEO_ID@4:12.3-4:15.6", the exact seconds the device plays)')
    elif secs(m.group(3)) - secs(m.group(2)) < 0.15:
        out.append(f"its moment {d['moment']} is shorter than 0.15 s")
    box, full = d.get("box"), str(d.get("full_frame") or "").strip()
    if full:
        if len(full.split()) < 3:
            out.append('"full_frame" says in 3 words or more why the whole picture is the effect')
        return out
    if not isinstance(box, list) or len(box) != 4 or not all(isinstance(v, (int, float)) for v in box):
        out.append('no "box" in style.json ([x, y, w, h] round the effect itself, as shares of the frame)')
    elif not all(0 <= v <= 1 for v in box) or box[0] + box[2] > 1.005 or box[1] + box[3] > 1.005 or min(box[2:]) < 0.01:
        out.append(f"its box {box} is not inside the frame (shares from 0 to 1)")
    elif box[2] * box[3] > WHOLE:
        out.append(f"its box covers {box[2] * box[3] * 100:.0f} % of the frame: that scores the background. Draw it round the effect; "
                   'only when the whole picture is the effect (a transition, a camera move), write "full_frame": "why" instead')
    return out


def reference(reap, moment):
    """(file, from, to) of a moment in the sweep, or a string that says what is wrong"""
    m = MOMENT.fullmatch(moment.strip())
    vid, a, b = m.group(1), secs(m.group(2)), secs(m.group(3))
    try:
        videos = json.loads((reap / "sweep.json").read_text(encoding="utf-8"))["videos"]
    except (OSError, ValueError, KeyError):
        return f"{reap / 'sweep.json'} is missing: the sweep's videos are the reference"
    v = next((x for x in videos if x["id"] == vid), None)
    if not v:
        return f"{vid} is not a swept video ({', '.join(x['id'] for x in videos[:4])} ...)"
    for s in v.get("spans") or []:
        t0 = float(s["start"])
        if t0 - 0.05 <= a and b <= t0 + float(s["len"]) + 0.05:
            f = next((p for p in (Path(s["file"]), reap / "sweep" / Path(s["file"]).name) if p.exists()), None)
            return (f, max(0.0, a - t0), b - t0) if f else f"{s['file']} is gone: run the sweep again"
    return f"{moment} is outside what the sweep studied"


def fingerprint(style, d):
    """changes when the composition, the moment or the box does, not when a file is written again unchanged"""
    comp = style / "pack" / d.get("template", "")
    what = json.dumps([SCORER, d.get("moment"), d.get("box"), d.get("full_frame"), bool(d.get("same_words"))])
    return hashlib.sha1((comp.read_bytes() if comp.is_file() else b"") + what.encode()).hexdigest()[:16]


def comp_print(style, d):
    comp = style / "pack" / d.get("template", "")
    return hashlib.sha1(comp.read_bytes()).hexdigest()[:16] if comp.is_file() else ""


def load(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def cut_frames(ref, dest):
    f, a, b = ref
    fps = min(30.0, max(8.0, 24 / (b - a)))        # at least 8 frames, dense for a short effect
    subprocess.run([sys.executable, str(HERE / "frames.py"), str(f), "--at", f"{(a + b) / 2:.3f}", "--span", f"{b - a:.3f}",
                    "--fps", f"{fps:.2f}", "--out", str(dest)], check=True, capture_output=True, text=True)


def draw_box(ref, d, dest):
    """box.jpg: the middle of the moment under a grid of tenths, to read a box off or to see that the one given is right"""
    import cv2
    f, a, b = ref
    cap = cv2.VideoCapture(str(f))
    ims = []
    for at in (0.25, 0.5, 0.75):
        cap.set(cv2.CAP_PROP_POS_MSEC, (a + (b - a) * at) * 1000)
        ok, im = cap.read()
        if not ok:
            continue
        im = cv2.resize(im, (960, 540))
        for i in range(1, 10):
            cv2.line(im, (96 * i, 0), (96 * i, 540), (255, 255, 0), 1)
            cv2.line(im, (0, 54 * i), (960, 54 * i), (255, 255, 0), 1)
            for xy in ((96 * i + 2, 12), (2, 54 * i - 3)):
                cv2.putText(im, f".{i}", xy, cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1, cv2.LINE_AA)
        if d.get("box"):
            x, y, w, h = d["box"]
            cv2.rectangle(im, (int(x * 960), int(y * 540)), (int((x + w) * 960), int((y + h) * 540)), (0, 0, 255), 3)
        ims.append(im)
    cap.release()
    if ims:
        cv2.imwrite(str(dest / "box.jpg"), cv2.vconcat(ims))


def tail(r):
    return " ".join((r.stderr or r.stdout or "").strip().splitlines()[-2:])[:300]


def render(style, d, ref):
    """our clip, unless the one there was made from this composition at this frame rate"""
    import match_diff
    out = style / "proof" / d["id"] / "ours"
    fps = float(match_diff.probe(ref[0])["fps"])
    want = {"composition": comp_print(style, d), "fps": round(fps, 3)}
    clip, made = out / "clip.mp4", out / "made_from.json"
    if clip.exists() and load(made) == want and clip.stat().st_mtime <= made.stat().st_mtime:     # newer: look.py filmed over it
        return
    r = subprocess.run([sys.executable, str(COMPARE), "device", str(style / "pack"), "--scene", d["template"], "--fps", f"{fps:g}",
                        "--out", str(out)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(f"render failed: {tail(r)}")
    (out / "made_from.json").write_text(json.dumps(want), encoding="utf-8")


def lost(style, reap, d):
    """what the finished reel is checked for (lib/film_fidelity.py), on this one clip"""
    import cv2
    import film_fidelity
    from beat_routes import index
    answers = reap / "inventory" / "CATEGORIES.md"
    _, tags = index({"devices": [d]}, answers.read_text(encoding="utf-8") if answers.exists() else "")
    ref = [cv2.imread(str(p)) for p in sorted((reap / "style" / "zoom" / d["id"]).glob("frame_*.jpg"))]
    cap = cv2.VideoCapture(str(style / "proof" / d["id"] / "ours" / "clip.mp4"))
    try:
        ours = film_fidelity.sample(cap, 0.0, cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 30))
    finally:
        cap.release()
    cats = sorted(tags.get(d["id"]) or [])
    return film_fidelity.score_pair(ref, ours, {"categories": cats, "document": "documents" in cats})[2]


def score(style, reap, d, ref):
    out = style / "proof" / d["id"]
    f, a, b = ref
    box = [0, 0, 1, 1] if d.get("full_frame") else d["box"]
    cmd = [sys.executable, str(COMPARE), "diff", str(f), "--ref-from", f"{a:.3f}", "--ref-to", f"{b:.3f}", str(out / "ours" / "clip.mp4"),
           "--mode", "device", "--width", "640", "--box", ",".join(f"{v:g}" for v in box), "--out", str(out)]
    r = subprocess.run(cmd + ([] if d.get("same_words") else ["--curves-only", "--same-text"]), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(f"scoring failed: {tail(r)}")
    diff = load(out / "diff.json")
    proof = {"id": d["id"], "print": fingerprint(style, d), "moment": d["moment"], "box": d.get("box"), "full_frame": d.get("full_frame"),
             "off": [x for x in diff["issues"] if x["verdict"] == "OFF"], "timed": any(x["what"] in ("timing", "motion curves") for x in diff["issues"]), "lost": lost(style, reap, d)}
    (out / "proof.json").write_text(json.dumps(proof, indent=1, ensure_ascii=False), encoding="utf-8")
    return proof


def current(style, d):
    """the device's proof when it still counts, else None"""
    p = load(style / "proof" / d["id"] / "proof.json")
    return p if p and p.get("print") == fingerprint(style, d) and (style / "proof" / d["id"] / "side_by_side.mp4").exists() else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("style")
    ap.add_argument("--reap", help="default: the reap folder beside the style folder")
    ap.add_argument("--only", help="device ids, comma separated")
    ap.add_argument("--jobs", type=int, default=0, help="devices at once (default: one per 3 CPU cores, 4 at most)")
    ap.add_argument("--frames-only", action="store_true", help="only cut the reference frames into reap/style/zoom")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    style = Path(a.style)
    reap = Path(a.reap) if a.reap else style.resolve().parent / "reap"
    devices = (load(style / "style.json") or {}).get("devices") or []
    for d in devices:
        part = load(style / "parts" / f"{d['id']}.json") or {}
        d.update({k: part[k] for k in ("template", "moment", "box", "full_frame", "same_words") if k in part})
    ids = [i.strip() for i in a.only.split(",")] if a.only else [d["id"] for d in devices]
    unknown = set(ids) - {d["id"] for d in devices}
    if unknown:
        sys.exit(f"not in style.json: {', '.join(sorted(unknown))}")
    bad, todo, again = [], [], []
    for d in devices:
        if d["id"] not in ids:
            continue
        wrong = [w for w in entry_errors(d) if not a.frames_only or "moment" in w.split('"box"')[0]]
        ref = "; ".join(wrong) or reference(reap, d["moment"])
        if isinstance(ref, str):
            bad.append((d["id"], ref))
        elif a.only or a.frames_only or not current(style, d):
            todo.append((d, ref))
    jobs = a.jobs or max(1, min(4, (os.cpu_count() or 4) // 3))
    print(f"{len(todo)} device(s) to do, {jobs} at once", flush=True)
    t0, off = time.time(), []

    def work(d, ref):
        zoom = reap / "style" / "zoom" / d["id"]
        cut_frames(ref, zoom)
        draw_box(ref, d, zoom)
        if a.frames_only:
            return None
        render(style, d, ref)
        return score(style, reap, d, ref)

    def tell(d, p):
        if p is None:
            return print(f"  {d['id']}: frames", flush=True)
        words = [f"{x['what']}: {x['detail']}" for x in p["off"]] + p["lost"]
        if words:
            off.append(d["id"])
        print(f"  {d['id']}: " + (" | ".join(words) if words else "inside every bar" if p["timed"] else "no move stands out in the box, so nothing was timed: check the box, "
              "then it is judged by eye"), flush=True)

    with ThreadPoolExecutor(jobs) as ex:
        running = {ex.submit(work, d, ref): (d, ref) for d, ref in todo}
        for f in as_completed(running):
            d, ref = running[f]
            try:
                tell(d, f.result())
            except Exception as e:  # noqa: BLE001  a busy computer: once more, alone, when the others are done
                print(f"  {d['id']}: {str(e)[:200]} (once more at the end)", flush=True)
                again.append((d, ref))
    for d, ref in again:
        try:
            tell(d, work(d, ref))
        except Exception as e:  # noqa: BLE001
            bad.append((d["id"], str(e)))
    for i, why in bad:
        print(f"  {i}: NOT PROVEN, {why}")
    print(f"{time.time() - t0:.0f} s. {len(todo) - len(off) - len([1 for i, _ in bad if i in {d['id'] for d, _ in todo}])} inside every bar, "
          f"{len(off)} to look at, {len(bad)} not proven" + ("" if a.frames_only else ". Look at proof/<ID>/worst.jpg, fix what a viewer would see, run it again"))
    sys.exit(1 if bad or off else 0)


if __name__ == "__main__":
    main()
