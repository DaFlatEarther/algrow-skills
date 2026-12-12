#!/usr/bin/env python3
"""
Merge several analysis.json files (2-3 videos of the same channel) into one style profile.

    python analyze.py merge a/analysis.json b/analysis.json [...] --out merged.json

For every numeric summary metric: mean, min, max and cv (coefficient of variation = std / mean).
Low cv (< 0.15) = stable across videos = part of the STYLE. High cv (> 0.4) = depends on the content.
merged.json keeps the same shape as an analysis summary (values = means) so compare.py accepts it,
plus a "spread" block. The pace blocks (analyze.py changes) are pooled, not averaged: summary.pace has cuts per minute
by segment type (documentary stretch vs montage beat) over all the videos, with each video's spread.
"""
import argparse
import json
from pathlib import Path

import numpy as np


SEP = "\x1f"   # path separator: keys such as "0.5-1" (shot length histogram) contain dots


def flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)) and v is not None:
            out[key] = float(v)
        elif isinstance(v, dict):
            out.update(flatten(v, key + SEP))
    return out


def set_path(d, dotted, value):
    parts = dotted.split(SEP)
    for p in parts[:-1]:
        d = d.setdefault(p, {})
    d[parts[-1]] = value


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    sums = [json.loads(Path(f).read_text(encoding="utf-8"))["summary"] for f in a.files]
    flats = [flatten(s) for s in sums]
    keys = sorted(set().union(*flats))
    merged = {"files": [s.get("file") for s in sums], "videos": len(sums)}
    spread = {}
    print(f"{'metric':45} {'mean':>9} {'min':>9} {'max':>9} {'cv':>6}  verdict")
    for k in keys:
        vals = np.array([f[k] for f in flats if k in f])
        if len(vals) < max(2, len(flats) // 2 + 1) or k in ("width", "height"):
            continue
        mean = float(vals.mean())
        cv = float(vals.std() / abs(mean)) if mean else 0.0
        verdict = "STYLE" if cv < 0.15 else ("content" if cv > 0.4 else "loose")
        spread[k.replace(SEP, ".")] = {"mean": round(mean, 4), "min": round(float(vals.min()), 4),
                     "max": round(float(vals.max()), 4), "cv": round(cv, 3), "verdict": verdict}
        set_path(merged, k, round(mean, 4))
        print(f"{k.replace(SEP, '.'):45} {mean:9.3f} {vals.min():9.3f} {vals.max():9.3f} {cv:6.2f}  {verdict}")
    paces = [s.get("pace") for s in sums if s.get("pace")]
    if paces:                                   # pooled over every video (seconds-weighted), with the spread
        from shot_changes import merge_pace
        merged["pace"] = merge_pace(paces)
    # palettes: keep all, so the spec writer sees each video's colours
    merged["palettes"] = [s.get("look", {}).get("palette", []) for s in sums]
    merged["spread"] = spread
    Path(a.out).write_text(json.dumps({"summary": merged}, indent=1), encoding="utf-8")
    print(f"-> {a.out}")


if __name__ == "__main__":
    main()
