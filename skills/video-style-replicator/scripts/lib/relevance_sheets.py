#!/usr/bin/env python3
"""
qa_gate.py relevance - contact sheets for the relevance review: every footage shot as built, its first and middle frame
next to the exact words spoken over it, so a person (or you, looking at the JPGs) can judge in minutes whether each
picture shows what the voice says (gate row 15, "every clip on its line"), plus the source mix of the film.

    python qa_gate.py relevance PROJECT/timeline.json --out DIR [--project PROJECT] [--words words.json]
                               [--per 12] [--from S --to S] [--only footage|all]

timeline.json is hf_build.py's as-built timeline: shots with id, start, end, line, clip (the cut clip, relative to the
project), src, provider, official; device shots with bg_clip get a row too with --only all. The words come from
--words, else from the timeline's "words" entry (build_timeline.py's words.json: {"words": [{"w", "start", "end"}]}).
Writes DIR/rel_00.jpg ... (rows of: first frame | middle frame | id, time, device, source, spoken words, the plan's
subject), DIR/index.json and DIR/source_mix.json (share of footage lines per source / provider: no single source
should carry the film). Frames are read from the clips the page plays, so what you see is what renders.
"""
import argparse
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from priority import apply as lower_self, run as run_low  # noqa: E402  (shared priority: below normal, unthrottled)

TW, TH = 320, 180


def font(size, bold=False):
    for name in (("DejaVuSans-Bold.ttf", "arialbd.ttf") if bold else ("DejaVuSans.ttf", "arial.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def sh(cmd, **kw):
    return run_low(cmd, **kw)


def duration(f):
    try:
        return float(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], text=True).stdout.strip())
    except ValueError:
        return 0.0


def frame(f, t):
    if f is None or not Path(f).exists():
        return Image.new("RGB", (TW, TH), (60, 0, 0))
    if str(f).lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        return Image.open(f).convert("RGB").resize((TW, TH))
    p = sh(["ffmpeg", "-v", "error", "-threads", "1", "-ss", f"{max(0.0, t):.2f}", "-i", str(f), "-frames:v", "1",
            "-vf", f"scale={TW}:{TH}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    if len(p.stdout) < TW * TH * 3:
        return Image.new("RGB", (TW, TH), (60, 0, 0))
    return Image.frombytes("RGB", (TW, TH), p.stdout[:TW * TH * 3])


def load_words(a, T, tl_path):
    cands = [a.words] if a.words else []
    if T.get("words"):
        cands += [tl_path.parent / T["words"], Path(T["words"])]
    for c in cands:
        if c and Path(c).exists():
            d = json.loads(Path(c).read_text(encoding="utf-8"))
            return d["words"] if isinstance(d, dict) else d
    return []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("timeline")
    ap.add_argument("--out", required=True)
    ap.add_argument("--project", help="default: the timeline's folder")
    ap.add_argument("--words")
    ap.add_argument("--per", type=int, default=12)
    ap.add_argument("--from", dest="t0", type=float, default=0.0)
    ap.add_argument("--to", dest="t1", type=float, default=1e9)
    ap.add_argument("--only", choices=("footage", "all"), default="footage")
    a = ap.parse_args()
    lower_self()
    tl_path = Path(a.timeline)
    T = json.loads(tl_path.read_text(encoding="utf-8"))
    P = Path(a.project) if a.project else tl_path.parent
    words = load_words(a, T, tl_path)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for s in T["shots"]:
        st, en = float(s["start"]), float(s["end"])
        if en <= a.t0 or st >= a.t1:
            continue
        clip = s.get("clip") or (s.get("bg_clip") if a.only == "all" else None)
        if not clip:
            continue
        spoken = " ".join(w.get("w") or w.get("word", "") for w in words if st - 0.05 <= float(w["start"]) < en)
        rows.append((s, P / clip, spoken))
    f_b, f_n, f_s = font(19, True), font(17), font(15)
    index = []
    for n in range(0, len(rows), a.per):
        chunk = rows[n:n + a.per]
        W, H = 2 * TW + 580, 200
        sheet = Image.new("RGB", (W, H * len(chunk)), (18, 18, 18))
        d = ImageDraw.Draw(sheet)
        for j, (s, clip, spoken) in enumerate(chunk):
            y = j * H
            dd = duration(clip) if clip.suffix.lower() == ".mp4" else 2.0
            sheet.paste(frame(clip, 0.35 if dd > 1 else 0.0), (0, y + 10))
            sheet.paste(frame(clip, dd / 2), (TW + 4, y + 10))
            x = 2 * TW + 16
            src = "official" if s.get("official") else (s.get("provider") or "?")
            head = f"{s.get('id', '?')}  {float(s['start']):.1f}-{float(s['end']):.1f}s  [{s.get('device') or s.get('type') or ''}]  {src}"
            d.text((x, y + 12), head, font=f_b, fill=(255, 210, 90))
            txt, line, ly = f'Spoken: "{spoken or s.get("line", "")}"', "", y + 42
            for wd in txt.split():
                if d.textlength((line + " " + wd).strip(), font=f_n) > 550:
                    d.text((x, ly), line, font=f_n, fill=(235, 235, 235))
                    ly += 22
                    line = wd
                    if ly > y + 140:
                        break
                else:
                    line = (line + " " + wd).strip()
            d.text((x, ly), line, font=f_n, fill=(235, 235, 235))
            subj = s.get("subject") or s.get("subj") or s.get("query") or ""
            d.text((x, y + 172), (f"asked for: {subj}" if subj else f"source: {s.get('src', '')}")[:80], font=f_s, fill=(150, 150, 150))
            index.append({"sheet": n // a.per, "shot": s.get("id"), "start": s["start"], "clip": str(clip.relative_to(P)) if clip.is_relative_to(P) else str(clip),
                          "src": s.get("src"), "provider": s.get("provider"), "spoken": spoken})
        sheet.save(out / f"rel_{n // a.per:02d}.jpg", quality=85)
    (out / "index.json").write_text(json.dumps(index, indent=0, ensure_ascii=False), encoding="utf-8")
    fs = [s for s, _, _ in rows if s.get("clip")]
    by_prov = Counter("official" if s.get("official") else (s.get("provider") or "unknown") for s in fs)
    by_src = Counter(str(s.get("src")) for s in fs)
    nf = max(1, len(fs))
    mix = {"lines": len(fs), "by_provider": {k: {"lines": v, "pct": round(100 * v / nf, 1)} for k, v in by_prov.most_common()},
           "top_sources": [{"src": k, "lines": v, "pct": round(100 * v / nf, 1)} for k, v in by_src.most_common(10)]}
    (out / "source_mix.json").write_text(json.dumps(mix, indent=1), encoding="utf-8")
    print(f"{len(rows)} shots on {(len(rows) + a.per - 1) // a.per} sheets in {out}; providers: "
          + ", ".join(f"{k} {v['pct']}%" for k, v in mix["by_provider"].items())
          + (f"; busiest source {mix['top_sources'][0]['src']} {mix['top_sources'][0]['pct']}%" if mix["top_sources"] else ""))


if __name__ == "__main__":
    main()
