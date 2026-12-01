#!/usr/bin/env python3
"""Side-by-side numbers for the scanned reference videos + suggested pace targets for style.json.
   "$SV_PY" -I tools/compare.py research/scan/pop1 research/scan/pop2 research/scan/new1 research/scan/new2
Recent uploads = the channel's CURRENT style (weighted 60 %), popular ones = what worked (40 %). Names starting with
"new" count as recent. Writes research/scan/compare.md."""
import json, os, sys
import numpy as np

dirs = sys.argv[1:]
rows = []
for d in dirs:
    m = json.load(open(os.path.join(d, "metrics.json")))
    rows.append((os.path.basename(d.rstrip("/")), m))


def g(m, *path):
    for p in path:
        if m is None:
            return None
        m = m.get(p) if isinstance(m, dict) else None
    return m


cols = [("length min", lambda m: round(m["meta"]["dur"] / 60, 1)),
        ("cuts/min", lambda m: g(m, "pace", "cuts_per_min")),
        ("avg shot s", lambda m: g(m, "pace", "all", "avg")),
        ("median shot s", lambda m: g(m, "pace", "all", "median")),
        ("hook 30s avg", lambda m: g(m, "pace", "first_30s", "avg")),
        ("hook 60s avg", lambda m: g(m, "pace", "first_60s", "avg")),
        ("body avg", lambda m: g(m, "pace", "after_60s", "avg")),
        ("p90 shot", lambda m: g(m, "pace", "all", "p90")),
        ("captions %", lambda m: g(m, "captions", "frames_with_captions")),
        ("cap y", lambda m: g(m, "captions", "y_center")),
        ("cap px", lambda m: g(m, "captions", "font_px_at_1080")),
        ("cap words", lambda m: g(m, "captions", "words_per_caption_median")),
        ("cap UPPER", lambda m: g(m, "captions", "uppercase_share")),
        ("gfx text %", lambda m: g(m, "graphics_text", "frames_with_graphics_text")),
        ("saturation", lambda m: g(m, "look", "saturation")),
        ("contrast", lambda m: g(m, "look", "contrast")),
        ("B&W", lambda m: g(m, "look", "black_white_share")),
        ("vignette c/c", lambda m: g(m, "look", "corner_to_centre_brightness")),
        ("letterbox", lambda m: g(m, "look", "letterbox_bar_frac")),
        ("wpm", lambda m: g(m, "audio", "wpm")),
        ("pitch Hz", lambda m: g(m, "audio", "voice_pitch_hz_median")),
        ("bed vs voice dB", lambda m: g(m, "audio", "bed_vs_voice_db")),
        ("LUFS", lambda m: g(m, "audio", "integrated_lufs"))]
L = ["# Reference videos compared", "", "| metric | " + " | ".join(n for n, _ in rows) + " | weighted |", "|---|" + "---|" * (len(rows) + 1)]
sug = {}
for name, fn in cols:
    vals = []
    for n, m in rows:
        try:
            vals.append(fn(m))
        except Exception:
            vals.append(None)
    num = [(v, 0.6 if n.startswith("new") else 0.4) for (n, _), v in zip(rows, vals) if isinstance(v, (int, float))]
    w = None
    if num:
        ws = sum(x[1] for x in num)
        w = round(sum(v * k for v, k in num) / ws, 3)
        sug[name] = w
        spread = (max(v for v, _ in num) - min(v for v, _ in num)) / (abs(w) + 1e-9) if len(num) > 1 else 0
    flag = " ⚠ differs a lot" if num and len(num) > 1 and spread > 0.5 and name not in ("length min", "LUFS", "bed vs voice dB") else ""
    L.append(f"| {name} | " + " | ".join("-" if v is None else str(v) for v in vals) + f" | {w if w is not None else '-'}{flag} |")
L += ["", "## Suggested style.json pace (weighted)",
      json.dumps({"avg_shot": sug.get("avg shot s"), "hook_avg_shot": sug.get("hook 30s avg"), "hook_len": 30,
                  "body_avg_shot": sug.get("body avg"), "max_shot": sug.get("p90 shot") and round(max(4.0, sug["p90 shot"] * 1.6), 1)}, indent=1),
      "", "Rows marked ⚠ change a lot between videos: decide from the RECENT ones (current style) and say so in STYLE_SPEC.md."]
out = os.path.join(os.path.dirname(dirs[0].rstrip("/")), "compare.md")
open(out, "w").write("\n".join(L) + "\n")
print("\n".join(L))
