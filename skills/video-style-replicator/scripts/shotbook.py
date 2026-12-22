#!/usr/bin/env python3
"""
shotbook.py - route C: a hand-built film where every shot is its own HyperFrames sub-composition, driven frame by
frame, paired with ONE measured reference moment. Shots are written independently (one small Python file per shot,
so 2-3 builders can work in parallel), then booked into one project that the gate understands.

Library (inside a shot file):
    import sys; sys.path.insert(0, r"<skill_dir>/scripts"); from shotbook import *
    sb = Book(PROJECT, fps=30)                        # PROJECT = the HyperFrames project folder (assets/ inside)
    sb.shot("S03", start_f, end_f,
            ref="path/to/reference.mp4", at=15.0, box="x,y,w,h", device="D06",
            look="what it looks like", moves="what moves, when", why="why it moves at that instant",
            meta=dict(line=..., type="photo|broll", role="graphics|footage|cards", subject=...,
                      texts=[{"text","kind":"title|headline","start","end"}],      # film seconds, settled hold
                      windows=[{"src":"assets/x.mp4","in":0.02,"out":1.5,"at":0.0}],  # footage windows (shot s)
                      transition_in="cut|whip|glitch|light_leak|tilt",
                      over="why",                                                # a card shown over the end of the shot before it
                      # finish rules (SKILL.md "Finish rules"; checked by stills_check.py), film seconds, output px:
                      designed="why",                                            # a shot that is short on purpose
                      layers=[{"src"|"part", "designed": "why"}],                # a picture that is short on purpose
                      labels=[{"text"|"part", "leaves"|"moves": "why"}],         # a text that goes before the cut
                      boxes=[{"box": [x0,y0,x1,y1], "target": [x0,y0,x1,y1], "at": t, "kind": "text|screen|object"}],
                      insets=[{"quad": [[x,y] TL,TR,BR,BL], "at": t, "src": "assets/x.mp4", "src_t": s}],
                      cards=[{"box": [...], "zone": [...], "pad": px, "settled": t, "end": t}]),
            body=layer(...) + card(...) + vid(...),     # HTML of the shot
            code="function draw(t){ ... }")            # t = seconds inside the shot; helpers below
    Each call writes compositions/S03.html and build/shots/S03.json.

Helpers in the page (JS): get(part), lim, pct(t,a,b), out (ease-out cubic), ein (ease-in cubic), mid (smoothstep),
move(el,x,y,scale,deg), source(t) (shows the shot's videos in their windows), hl(el,t,a,b) (highlighter wipe),
reveal(el,t,a,step,dur) (per-character blur-to-sharp), vblur(id,px) (directional SVG blur for whips).
Python: vid(), layer(), chars(), card() (page crop + OCR-box highlighters + dim), svgblur().

Book:
    python shotbook.py book PROJECT --words words.json --total 36.6 [--title T] [--theme theme.css] [--designed 11.5,31.7]
      -> index.html, theme.css, timeline.json (with words, texts, footage windows split per clip, designed
         transitions), plan.json, parts.json, shots.json (the reference pairs), build_report.json (blocking list:
         gaps/overlaps between shots, a video without id, backdrop-filter or a full-frame vignette in the page
         (looks go to finish_film.py), a shot without its reference moment, a shot under the reference's minimum hold
         that is not marked designed, a finish field the stills check cannot use).
    run.py's build step reads build_report.json; stills_check.py reads shots.json.

Rules kept from the skill: no backdrop-filter, no in-page vignette or grain (finish_film.py --look-png / --grain),
recorded sound only (mix_audio.py), every footage window free of source cuts (book scans each window with ffmpeg scdet).
"""
import argparse
import hashlib
import html
import json
import re
import sys
from pathlib import Path

COMMON_JS = """
const media=Array.from(root.querySelectorAll('video'));
function source(t){media.forEach(v=>{const s=+v.dataset.start;v.style.visibility=(t>=s-.00004&&t<s+Number(v.dataset.duration)-.00004)?'visible':'hidden';});}
function hl(el,t,a,b){if(el)el.style.clipPath='inset(0 '+(100-100*pct(t,a,b))+'% 0 0)';}
function reveal(el,t,a,step,dur){Array.from(el.querySelectorAll('.ch')).forEach((c,i)=>{const o=pct(t,a+i*step,a+i*step+dur);c.style.opacity=o;c.style.filter='blur('+(16*(1-o)).toFixed(2)+'px)';});}
function vblur(id,px){const f=root.querySelector('#'+id+' feGaussianBlur');if(f)f.setAttribute('stdDeviation','0 '+px.toFixed(2));}
"""

BASE_CSS = """.sc,.sc *{box-sizing:border-box;margin:0;padding:0}
.sc{position:absolute;left:0;top:0;width:1920px;height:1080px;overflow:hidden;background:#000}
.sc .full{position:absolute;left:0;top:0;width:1920px;height:1080px;object-fit:cover;transform-origin:50% 50%}
.sc .cam{position:absolute;left:0;top:0;width:1920px;height:1080px;transform-origin:50% 50%;perspective:1700px}
.sc .tilt{position:absolute;left:0;top:0;width:1920px;height:1080px;transform-style:preserve-3d;transform-origin:50% 50%}
.sc .card{position:absolute;overflow:hidden;background:#fff;border-radius:16px;box-shadow:0 24px 70px rgba(0,0,0,.75)}
.sc .card img{position:absolute;left:0;top:0;display:block}
.sc .hl{position:absolute;background:#f4f000;mix-blend-mode:multiply;clip-path:inset(0 100% 0 0)}
.sc .ch{display:inline-block}
"""


def save(p, doc):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(doc, encoding="utf-8", newline="\n")


_VN = [0]


def vid(src, part, start, dur, media=0.0, style="", track=1, uid=""):
    """a footage window inside a shot: shown from `start` for `dur` s (shot time), from `media` s into assets/src.mp4"""
    _VN[0] += 1
    key = hashlib.sha1(f"{uid}|{src}|{part}|{start}|{dur}|{media}|{style}|{_VN[0]}".encode()).hexdigest()[:6]
    return (f'<video id="v{key}_{part}" data-part="{part}" class="clip full" data-start="{start:.6f}" '
            f'data-duration="{dur:.6f}" data-media-start="{media:.5f}" data-track-index="{track}" src="assets/{src}.mp4" '
            f'muted playsinline preload="auto" style="{style}"></video>')


def layer(part, cls, inner="", style=""):
    return f'<div data-part="{part}" class="{cls}" style="{style}">{inner}</div>'


def chars(text, cls=""):
    return "".join(f'<span class="ch {cls}">{html.escape(c) if c != " " else "&nbsp;"}</span>' for c in text)


def card(part, img, imgw, crop, scale, left, top, hls=(), pad=.2, dim=0):
    """a page crop as a card. crop=(x,y,w,h) image px; hls=[(part,(x0,y0,x1,y1))] OCR line boxes in image px"""
    x, y, w, h = crop
    inner = f'<img src="assets/{img}" style="width:{imgw*scale:.1f}px;left:{-x*scale:.1f}px;top:{-y*scale:.1f}px">'
    for hp, (a, b, c, d) in hls:
        ph = (d - b) * pad
        inner += (f'<div data-part="{hp}" class="hl" style="left:{(a-x-8)*scale:.1f}px;top:{(b-y-ph)*scale:.1f}px;'
                  f'width:{(c-a+16)*scale:.1f}px;height:{(d-b+2*ph)*scale:.1f}px"></div>')
    if dim:
        inner += f'<div style="position:absolute;inset:0;background:#000;opacity:{dim}"></div>'
    return layer(part, "card", inner, f"left:{left}px;top:{top}px;width:{w*scale:.1f}px;height:{h*scale:.1f}px")


def svgblur(fid):
    return (f'<svg width="0" height="0" style="position:absolute"><filter id="{fid}" x="-5%" y="-30%" width="110%" '
            f'height="160%"><feGaussianBlur stdDeviation="0 0"/></filter></svg>')


class Book:
    def __init__(self, project, fps=30):
        self.pr = Path(project)
        self.fps = fps

    def shot(self, sid, start_f, end_f, ref, at, box, device, look, moves, why, meta, body, code):
        fps = self.fps
        sec = (end_f - start_f) / fps
        doc = f'''<template id="{sid}-template">
<div id="{sid}-canvas" data-composition-id="{sid}" data-width="1920" data-height="1080" data-duration="{sec:.8f}" style="position:absolute;inset:0;overflow:hidden;background:#000">
<div class="sc">{body}</div>
</div>
<script>
(function(){{
  const root=document.getElementById("{sid}-canvas");
  const fps={fps};
  const get=id=>root.querySelector('[data-part="'+id+'"]');
  const lim=x=>Math.min(1,Math.max(0,x));
  const pct=(t,a,b)=>lim((t-a)/(b-a));
  const out=(t,a,b)=>1-Math.pow(1-pct(t,a,b),3);
  const ein=(t,a,b)=>Math.pow(pct(t,a,b),3);
  const mid=(t,a,b)=>{{let u=pct(t,a,b);return u*u*(3-2*u)}};
  const move=(e,x,y,s=1,ang=0)=>{{e.style.transform='translate3d('+x+'px,'+y+'px,0) rotate('+ang+'deg) scale('+s+')'}};
  {COMMON_JS}
  {code}
  const play={{at:0,get filmFrame(){{return this.at}},set filmFrame(n){{this.at=n;draw(n/fps)}}}};
  draw(0);
  const tl=gsap.timeline({{paused:true}});
  tl.to(play,{{filmFrame:{end_f-start_f},duration:{sec:.8f},ease:"none"}},0);
  tl.set({{}},{{}},{sec:.8f});
  window.__timelines=window.__timelines||{{}};
  window.__timelines["{sid}"]=tl;
}})();
</script>
</template>'''
        save(self.pr / "compositions" / f"{sid}.html", doc)
        meta = dict(meta or {})
        src = meta.pop("device_source", "reference")      # reference (measured on the channel) | derived (made for a beat)
        rec = dict(id=sid, start_f=start_f, end_f=end_f, ref=str(ref), at=at, box=box, reference_device=device,
                   device_source=src, look=look, moves=moves, why=why, meta=meta)
        if src == "derived":                                 # a device made for a beat no pack device fits
            rec["derived"] = dict(beat=meta.pop("derived_beat", ""), like=meta.pop("derived_like", []))
        save(self.pr / "build" / "shots" / f"{sid}.json", json.dumps(rec, indent=1))
        return rec


def source_cuts(path, t0, t1, thr=10):
    """scene cuts (ffmpeg scdet) strictly inside [t0+0.04, t1-0.04] of a footage file"""
    import subprocess
    if not Path(path).exists():
        return []
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t0 - 0.2):.3f}", "-to", f"{t1 + 0.2:.3f}", "-i", str(path),
                        "-vf", f"scdet=threshold={thr},metadata=print:file=-", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    base = max(0, t0 - 0.2)
    cuts = [base + float(m) for m in re.findall(r"lavfi\.scd\.time=([\d.]+)", r.stdout)]
    return [c for c in cuts if t0 + 0.04 < c < t1 - 0.04]


def ending(words, total, fade, black, style=None):
    """R14: the film ends on purpose. After the last spoken word the last picture holds, in full light, for as long as the
    reference holds its own (style.json "ending": {"kind": "...", "hold": s, "evidence": "video @time"}), 1.5 s when that was
    not measured; the fade and the black come after. -> blocking lines"""
    last = max((float(w["end"]) for w in words), default=None)
    if last is None:
        return []
    e = json.loads(Path(style).read_text(encoding="utf-8")).get("ending") if style else None
    need = float((e or {}).get("hold", 1.5))
    hold = total - black - fade - last
    if hold >= need - .05:
        return []
    return [f"ending: the last word ends at {last:.2f} s and the picture holds {max(0, hold):.2f} s before the fade; an ending holds {need:.2f} s: "
            f"lengthen the last shot by {need - hold:.2f} s and give it the reference's own ending (SKILL.md R14)"]


def device_mix(recs, fps, style, prior=None, window=60.0, slack=1.5):
    """the plan follows the reference's measured device mix: never the same device twice in a row, not again within N
    shots, at least M distinct devices in every 60 s window (style.json "variety"), and in any 60 s
    window no device more than max(1, ceil(per_min * slack)) times (the gate's rule, applied per window before the
    build). prior = an earlier part's timeline.json to continue the windows across it."""
    import math
    _sj = json.loads(Path(style).read_text(encoding="utf-8"))
    rates = {d["id"]: float(d["per_min"]) for d in _sj.get("devices", []) if d.get("per_min")}
    rates.update({k: float(v) for k, v in (_sj.get("device_rates") or {}).items()})   # pack devices beyond style.json's
    uses, end_prior = [], 0.0
    if prior:      # an earlier part's timeline.json (seconds): its devices continue the windows
        pj = json.loads(Path(prior).read_text(encoding="utf-8"))
        seen = set()
        for r in pj.get("shots", []):
            key = str(r["id"]).rstrip("abcdefgh")
            if key in seen:
                continue
            seen.add(key)
            devs = r.get("reference_devices") or str(r.get("reference_device") or r.get("device") or "").split("+")
            uses += [(float(r["start"]), d, "prior " + key) for d in devs if d in rates]
        end_prior = float(pj.get("total") or max((float(r["end"]) for r in pj.get("shots", [])), default=0))
    mine = []
    for r in recs:
        devs = [d for d in str(r.get("reference_device") or "").split("+") if d in rates]
        mine.append(devs)
        uses += [(end_prior + r["start_f"] / fps, d, r["id"]) for d in devs]
    out = []
    blocked = _sj.get("blocked_devices") or {}          # devices the user banned or the review set aside
    for r in recs:
        for d in str(r.get("reference_device") or "").split("+"):
            if d in blocked:
                out.append(f"{r['id']}: {d} is blocked ({blocked[d]}): use another device")
    for (ra, da), (rb, db) in zip(zip(recs, mine), list(zip(recs, mine))[1:]):
        same = set(da) & set(db)
        if same:
            out.append(f"{rb['id']}: {'/'.join(sorted(same))} twice in a row (after {ra['id']}): footage or another device between")
    # variety (the pack is large: a film must not spam a few devices). style.json "variety" may set both numbers;
    # defaults: no device again within N shots, N = pack size / 6 clamped 2..6; at least half the measured device
    # shots per minute must be distinct devices in every 60 s window (capped by the pack size)
    sj = json.loads(Path(style).read_text(encoding="utf-8"))
    var = sj.get("variety") or {}
    within = int(var.get("no_repeat_within") or min(6, max(2, round(len(rates) / 6))))
    min_distinct = int(var.get("min_distinct_per_min") or min(len(rates), math.ceil(0.5 * sum(rates.values()))))
    for i, (r, da) in enumerate(zip(recs, mine)):
        for j in range(max(0, i - within + 1), i - 1):     # i-1 (twice in a row) is reported above
            same = set(da) & set(mine[j])
            if same:
                out.append(f"{r['id']}: {'/'.join(sorted(same))} again {i - j} shots after {recs[j]['id']} "
                           f"(variety: no device again within {within} shots): use another device")
                break
    if recs:
        t_end = end_prior + recs[-1]["end_f"] / fps
        t = end_prior + recs[0]["start_f"] / fps
        while t + window <= t_end + 1e-6:
            inside = {u[1] for u in uses if t <= u[0] < t + window}
            if len(inside) < min_distinct:
                out.append(f"variety: only {len(inside)} distinct devices in {t:.0f}-{t + window:.0f} s ({', '.join(sorted(inside))}); "
                           f"the reference needs at least {min_distinct} per {window:.0f} s")
                t += window
            else:
                t += 10.0
    for dev, rate in rates.items():
        cap = max(1, math.ceil(rate * window / 60 * slack))
        ts = sorted(u for u in uses if u[1] == dev)
        for i in range(len(ts)):
            inside = [u for u in ts[i:] if u[0] < ts[i][0] + window]
            if len(inside) > cap and any(not u[2].startswith("prior") for u in inside):
                out.append(f"{dev}: {len(inside)} uses in {window:.0f} s from {ts[i][0]:.1f} s ({', '.join(u[2] for u in inside)}); "
                           f"the reference does {rate:g}/min (cap {cap} per {window:.0f} s)")
                break
    return out


def _rules():
    sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
    import finish_rules
    return finish_rules


FINISH_FIELDS = {"boxes": ("box", "target", "at"), "insets": ("quad", "at", "src"), "cards": ("box", "pad", "settled", "end"),
                 "layers": ("designed",), "labels": ()}


def finish_fields(recs, fps, thr):
    """the finish rules a shot list can already answer: shots under the minimum hold, and declared fields that the
    stills check could not use (a missing key, a time outside the shot)"""
    out = []
    for r in recs:
        m, s0, s1 = r.get("meta") or {}, r["start_f"] / fps, r["end_f"] / fps
        why = str(m.get("designed") or "")
        if s1 - s0 < thr - 1e-6 and len(why.split()) < 3:
            out.append(f"{r['id']}: {s1 - s0:.2f} s on screen, the minimum hold is {thr:.2f} s: lengthen it, merge it with its neighbour, "
                       'or give meta designed="why" (3+ words)')
        for k, need in FINISH_FIELDS.items():
            for d in m.get(k) or []:
                miss = [n for n in need if d.get(n) in (None, "", [])]
                if miss:
                    out.append(f"{r['id']}: {k} entry without {', '.join(miss)}")
                for tk in ("at", "settled", "end"):
                    if d.get(tk) is not None and not s0 - .05 <= float(d[tk]) <= s1 + .05:
                        out.append(f"{r['id']}: {k} {tk}={d[tk]} is outside the shot ({s0:.2f}-{s1:.2f}): film seconds, not shot seconds")
    return out


def book(a):
    pr = Path(a.project)
    recs = sorted((json.loads(p.read_text(encoding="utf-8")) for p in (pr / "build" / "shots").glob("*.json")),
                  key=lambda r: r["start_f"])
    if not recs:
        sys.exit(f"no shots in {pr / 'build' / 'shots'}")
    fps = a.fps
    blocking = []
    for prev, r in zip(recs, recs[1:]):
        over = (r.get("meta") or {}).get("over")         # a chapter card that lights up over the picture sinking under it (R18)
        if r["start_f"] != prev["end_f"] and not (over and r["start_f"] < prev["end_f"] <= r["end_f"]):
            blocking.append(f"{prev['id']}->{r['id']}: gap/overlap {prev['end_f']}..{r['start_f']} frames")
    total = recs[-1]["end_f"] / fps
    if a.total and abs(a.total - total) > 1.5 / fps:
        blocking.append(f"shots end at {total:.3f} s, the film is {a.total:.3f} s")
    for r in recs:
        if not r.get("ref") or r.get("at") is None:
            blocking.append(f"{r['id']}: no reference moment (ref + at)")
        doc = (pr / "compositions" / f"{r['id']}.html").read_text(encoding="utf-8")
        if re.search(r"<video(?![^>]*\bid=)", doc):
            blocking.append(f"{r['id']}: a <video> without id (renders frozen)")
        if "backdrop-filter" in doc:
            blocking.append(f"{r['id']}: backdrop-filter (GPU render trap)")
        if re.search(r"radial-gradient\([^)]*transparent[^;]*rgba\(0,0,0,\.9", doc):
            blocking.append(f"{r['id']}: a full-frame vignette in the page: use finish_film.py --look-png")
    if not a.no_cut_scan:
        from concurrent.futures import ThreadPoolExecutor
        jobs = [(r["id"], w) for r in recs if len(str((r.get("meta") or {}).get("one_shot") or "").split()) < 3
                for w in (r.get("meta") or {}).get("windows") or []]
        with ThreadPoolExecutor(6) as pool:
            for (sid, w), cuts in zip(jobs, pool.map(lambda j: source_cuts(pr / j[1]["src"], j[1]["in"], j[1]["out"]), jobs)):
                for c in cuts:
                    blocking.append(f"{sid}: source cut at {c:.2f} s inside {w['src']} {w['in']:.2f}-{w['out']:.2f} (a stray shot on "
                                    "screen): move the window; if you LOOKED and it is one shot (a flash in it), give meta one_shot=\"why\"")
    blocking += finish_fields(recs, fps, _rules().min_hold(a.style)[0])
    if a.style:
        blocking += device_mix(recs, fps, a.style, a.prior)
    theme = Path(a.theme).read_text(encoding="utf-8") if a.theme else ""
    if "backdrop-filter" in theme:
        blocking.append("theme.css: backdrop-filter (GPU render trap)")
    save(pr / "theme.css", BASE_CSS + theme)
    clips = "\n".join(
        f'<div id="{r["id"]}" class="clip" data-composition-id="{r["id"]}" data-composition-src="compositions/{r["id"]}.html" '
        f'data-start="{r["start_f"]/fps:.8f}" data-duration="{(r["end_f"]-r["start_f"])/fps:.8f}" data-width="1920" '
        f'data-height="1080" data-track-index="{j+1}" data-track-kind="graphics"></div>' for j, r in enumerate(recs))
    save(pr / "index.html", f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{html.escape(a.title)}</title>
<link rel="stylesheet" href="theme.css"><script src="assets/gsap.min.js"></script>
<style>html,body{{padding:0;margin:0;background:#000;width:1920px;height:1080px;overflow:hidden}} #stage{{position:relative;width:1920px;height:1080px;overflow:hidden}} .clip{{position:absolute;inset:0}}</style></head>
<body><main id="stage" data-composition-id="main" data-start="0" data-width="1920" data-height="1080" data-fps="{fps}" data-duration="{total:.8f}">
{clips}
</main>
<script>
window.__timelines=window.__timelines||{{}};
const tl=gsap.timeline({{paused:true}});tl.set({{}},{{}},{total:.8f});window.__timelines.main=tl;
</script></body></html>''')
    if not (pr / "assets" / "gsap.min.js").exists():
        blocking.append("assets/gsap.min.js missing")
    save(pr / "hyperframes.json", json.dumps({"name": a.title, "width": 1920, "height": 1080, "fps": fps}, indent=2))
    # timeline for the gate: one row per footage window (a shot holding 3 clips is 3 rows), texts, designed cuts
    words = json.loads(Path(a.words).read_text(encoding="utf-8")) if a.words else {"words": []}
    if not a.not_last:
        blocking += ending(words if isinstance(words, list) else words.get("words", []), total, a.fade, a.black, a.style)
    wl = words.get("words", words) if isinstance(words, dict) else words
    save(pr / "words.json", json.dumps({"total": total, "words": [w for w in wl if w.get("start", 0) < total]}))
    shots, designed = [], [float(x) for x in a.designed.split(",")] if a.designed else []
    for r in recs:
        s0, s1 = r["start_f"] / fps, r["end_f"] / fps
        m = dict(r.get("meta") or {})
        wins = m.pop("windows", None) or []
        base = dict(id=r["id"], start=round(s0, 4), end=round(s1, 4), dur=round(s1 - s0, 4), look=r["look"],
                    moves=r["moves"], why=r["why"], reference=dict(file=r["ref"], at=r["at"], box=r["box"]))
        devs = [d for d in str(r.get("reference_device") or "").split("+") if d and not d.startswith("none")]
        if devs:
            base["reference_device"], base["reference_devices"] = devs[0], devs
            base["device"] = devs[0]
        base.update(m)
        base["device_source"] = r.get("device_source", "reference")
        if base["device_source"] == "derived":
            base["derived"] = r.get("derived") or {}
            dv = base["derived"]
            if not dv.get("beat") or len(dv.get("like") or []) < 2:
                blocking.append(f"{r['id']}: derived device without its beat (derived_beat) or its 2-3 closest pack devices "
                                f"(derived_like): prove it belongs to the channel (stills + side-by-side), steps/4-build.md")
        if m.get("transition_in") not in (None, "cut", "hard"):
            designed.append(round(s0, 3))
        if len(wins) <= 1:
            if wins:
                w = wins[0]
                base.update(src=w["src"], src_in=w["in"], src_out=w["out"])
            shots.append(base)
            continue
        for k, w in enumerate(wins):
            e = dict(base, id=f"{r['id']}{chr(97 + k)}")
            e0 = s0 + w["at"]
            e1 = s0 + wins[k + 1]["at"] if k + 1 < len(wins) else s1
            e.update(start=round(e0, 4), end=round(e1, 4), dur=round(e1 - e0, 4), src=w["src"], src_in=w["in"],
                     src_out=w["out"])
            if k:
                e["transition_in"] = "cut"
            shots.append(e)
    tl = dict(total=total, fps=fps, fade=a.fade, black=a.black, words="words.json", designed=sorted(set(designed)),
              shots=shots)
    if a.style:
        tl["min_hold"] = _rules().min_hold(a.style)[0]
    save(pr / "timeline.json", json.dumps(tl, indent=1))
    save(pr / "plan.json", json.dumps({"shots": shots}, indent=1))
    save(pr / "parts.json", json.dumps({"fps": fps, "total": total, "parts": [
        {"part": 1, "t0": 0, "t1": total, "dur": total, "pre": 0}]}))
    save(pr / "shots.json", json.dumps({"fps": fps, "title": a.title, "shots": recs}, indent=1))
    save(pr / "build_report.json", json.dumps({"route": "shotbook", "shots": len(recs), "total": total,
                                               "blocking": blocking}, indent=1))
    print(f"{len(recs)} shots, {total:.2f} s -> {pr}/index.html, timeline.json ({len(shots)} rows)")
    for b in blocking:
        print("  BLOCK", b)
    sys.exit(1 if blocking else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("book")
    b.add_argument("project")
    b.add_argument("--fps", type=int, default=30)
    b.add_argument("--words")
    b.add_argument("--total", type=float)
    b.add_argument("--title", default="film")
    b.add_argument("--theme", help="extra CSS (fonts, the style's classes)")
    b.add_argument("--designed", help="extra designed-transition times, comma separated")
    b.add_argument("--fade", type=float, default=3.5)
    b.add_argument("--black", type=float, default=1.0)
    b.add_argument("--style", help="style.json: check the device mix (per_min caps per 60 s window, no repeat in a row)")
    b.add_argument("--prior", help="the previous part's timeline.json, to carry the 60 s windows across parts")
    b.add_argument("--not-last", action="store_true", help="a part that is not the film's last one: no ending to check")
    b.add_argument("--no-cut-scan", action="store_true", help="skip the scdet scan of every footage window")
    a = ap.parse_args()
    if a.cmd == "book":
        book(a)


if __name__ == "__main__":
    main()
