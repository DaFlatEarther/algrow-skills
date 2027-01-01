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
                      texts=[{"text","kind":"title|headline","start","end"}],      # film seconds, settled hold ([text, start, end] or the bare words are read as well)
                      windows=[{"src":"assets/x.mp4","in":0.02,"out":1.5,"at":0.0}],  # footage windows (shot s)
                      transition_in="cut|whip|glitch|light_leak|tilt",
                      arrive="slide u|whip l|push|dissolve|cut",                 # how it comes in, both shots move (lib/transitions.py)
                      over="why",                                                # a card shown over the end of the shot before it
                      # finish rules (RULES.md; checked by stills_check.py), film seconds, output px:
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
         (looks go to finish_film.py), a shot whose reference moment is not known (--style: that of the first effect it names is taken from the kit), a shot under the reference's minimum hold
         that is not marked designed, a finish field the stills check cannot use).
    run.py's build step reads build_report.json; stills_check.py reads shots.json.
    It also prints `look` lines (build_report.json "look"; they never stop the build): a scene whose words or number are cut off by the
    next scene (needs --words; --voice, or a voice.wav beside words.json, gives the real end of a word), an empty dark screen
    that waits for its first word, the same picture in two scenes (by its address and the second inside the source, from ASSETS.md:
    write the window as `45.2-49.9 s` in the row).

Plan (before the first shot is written, when a change costs nothing):
    python shotbook.py plan build/plan.json --style STYLE/style.json [--timeline build/timeline.json] [--dna STYLE/DNA.md] [--job .]
      -> how the list adds up: nearly black text cards (two a minute, or the channel's own rate), devices repeated back to back or too often (the
         rules `book` applies later), date cards although the job has pictures of that date, the share of real footage and photos beside the
         channel's Materials line. It names the shots. What stops (exit 1): a run of black cards; made scenes that do not say what they are made of ("materials": "photos"),
         a main material of the channel that is nearly missing or a made one that takes too much, one flat thing again and again (lib/real_pictures.py, rules R21 and R37);
         words, prices and arrows that stand under 1.5 s or the channel's own time. The rest is for you to judge. run.py check plan does the same.
         With a real timeline it also writes build/done_by.json: for every shot the second at which its texts and markers must be complete (0.5 s before
         the next picture begins to come in, 0.3 s in a shot under 2 s), and names the cuts that do not lie in the voice's own pause, measured from
         voice.wav beside words.json (--voice FILE). --cuts moves them there, in the timeline. --timeline also reads a list [{"id", "f0", "f1"}].

While the shots are written:
    python shotbook.py late PROJECT [d05 d06 ...]            texts and markers that are complete too late, with the seconds to write instead. It reads the
         pages in a browser, no film is needed; what was read is kept until a page changes. `book` prints the same lines (--no-events leaves them out).

Sounds that move with their scene:
    python shotbook.py cues PROJECT audio/cues_w1.json audio/cues_w2.json --out audio/cues.json
         [["paper_land", "d05 part slip", "run", 0.22, "the slip lands"], ["whoosh", "c20 in -0.1", 0.9, 0.3]] -> film seconds for sfx_vary.py and
         mix_audio.py. Events: in, cut, end, marker 1, text 2, part eko, clip 2, effect 1, or words of a text in quotes; done or off for the end of the event;
         then seconds more or less. "run" as length: as long as the event runs. A plain film second stays valid and is named with the event it belongs to.

Rules kept from the skill: no backdrop-filter, no in-page vignette or grain (finish_film.py --look-png / --grain),
recorded sound only (mix_audio.py), every footage window free of source cuts (book scans each window with ffmpeg scdet).
"""
import argparse
import contextlib
import hashlib
import html
import json
import os
import re
import subprocess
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


def renew(p, doc):
    """save(), only when it says something else than the file: what is made from the file stays valid. -> what was there before, None when nothing changed"""
    p = Path(p)
    was = p.read_bytes() if p.exists() else b""
    if was == doc.encode("utf-8"):
        return None
    save(p, doc)
    return was.decode("utf-8", "replace")


def theme_css(text=""):
    """the theme.css of a film: the rules every scene needs (BASE_CSS) once, then the kit's own. A kit's file has them already and stays as it is. `book`
    writes this and fast_render.py --watch films with it: every filmed piece hangs on these bytes"""
    text = text.lstrip("\ufeff").replace("\r\n", "\n")
    return text if BASE_CSS in text else BASE_CSS + text


HEAD = """<head><meta charset="utf-8"><title>%s</title>
<link rel="stylesheet" href="theme.css"><script src="assets/gsap.min.js"></script>
<style>html,body{padding:0;margin:0;background:#000;width:1920px;height:1080px;overflow:hidden} #stage{position:relative;width:1920px;height:1080px;overflow:hidden} .clip{position:absolute;inset:0}</style></head>"""


def index_page(recs, fps, total, title="film", head=None):
    """index.html of the booked film: the shots of recs (in the order of the film) on one clock. head: the page's own, when it has one"""
    f = float(fps)
    clips = "\n".join(
        f'<div id="{r["id"]}" class="clip" data-composition-id="{r["id"]}" data-composition-src="compositions/{r["id"]}.html" '
        f'data-start="{r["start_f"]/f:.8f}" data-duration="{(r["end_f"]-r["start_f"])/f:.8f}" data-width="1920" '
        f'data-height="1080" data-track-index="{j+1}" data-track-kind="graphics"></div>' for j, r in enumerate(recs))
    return f'''<!doctype html>
<html lang="en">{head or HEAD % html.escape(title)}
<body><main id="stage" data-composition-id="main" data-start="0" data-width="1920" data-height="1080" data-fps="{fps}" data-duration="{total:.8f}">
{clips}
</main>
<script>
window.__timelines=window.__timelines||{{}};
const tl=gsap.timeline({{paused:true}});tl.set({{}},{{}},{total:.8f});window.__timelines.main=tl;
</script></body></html>'''


def kept(project, what, file, args, ask):
    """the answer of a program about a clip, kept in PROJECT/build/probes until the clip or the question changes: `book` asks only about what is new.
    None (the clip could not be read) is not kept"""
    try:
        st = Path(file).stat()
    except OSError:
        return ask()
    f = Path(project) / "build" / "probes" / f"{hashlib.sha1(f'{what}|{Path(file).name}|{st.st_size}|{st.st_mtime_ns}|{args}'.encode()).hexdigest()[:24]}.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        x = ask()
    if x is None:
        return x
    with contextlib.suppress(OSError):
        f.parent.mkdir(parents=True, exist_ok=True)
        t = f.with_suffix(f".{os.getpid()}")
        t.write_text(json.dumps(x), encoding="utf-8")
        os.replace(t, f)
    return x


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
    asked = set()                                            # the projects that were looked at for assets/gsap.min.js

    def __init__(self, project, fps=30):
        self.pr = Path(project)
        self.fps = fps
        if str(self.pr.resolve()) not in self.asked:         # every page of shot() moves with it
            self.asked.add(str(self.pr.resolve()))
            sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
            import gsap_file
            why = gsap_file.ensure(self.pr / "assets")
            if why:
                print(f"MISSING: {why}")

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
        renew(self.pr / "compositions" / f"{sid}.html", doc)          # the same page again is no change: nobody looks at it or films it twice
        meta = dict(meta or {})
        src = meta.pop("device_source", "reference")      # reference (measured on the channel) | derived (made for a beat)
        rec = dict(id=sid, start_f=start_f, end_f=end_f, ref=str(ref), at=at, box=box, reference_device=device,
                   device_source=src, look=look, moves=moves, why=why, meta=meta)
        if src == "derived":                                 # a device made for a beat no pack device fits
            rec["derived"] = dict(beat=meta.pop("derived_beat", ""), like=meta.pop("derived_like", []))
        renew(self.pr / "build" / "shots" / f"{sid}.json", json.dumps(rec, indent=1))
        with contextlib.suppress(Exception):                 # a word to the one who writes the shot, never a stop
            sc = _clock()
            ev = sc.marks(body)
            by, goes = sc.done_by(self.pr, sid, start_f, end_f, fps) if ev else (0, 0)
            for e in ev:
                if e["done"] > by + sc.SLACK and e["on"] < goes:
                    print(f"  LOOK {sid}: {e['name']}{' ' + repr(e['text'][:40]) if e['text'] else ''} is complete at {e['done']:.2f} s, the next picture comes in at {goes:.2f}: complete by {by:.2f} (in_time() of the pack does it)")
        return rec


def source_cuts(path, t0, t1, thr=10):
    """scene cuts (ffmpeg scdet) strictly inside [t0+0.04, t1-0.04] of a footage file; None when ffmpeg could not read it"""
    import subprocess
    if not Path(path).exists():
        return []
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t0 - 0.2):.3f}", "-to", f"{t1 + 0.2:.3f}", "-i", str(path),
                        "-vf", f"scdet=threshold={thr},metadata=print:file=-", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    if r.returncode:
        return None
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
    if not e and style:                                         # the kit's own measure, from the pack job
        import channel_feel
        d = Path(style).with_name("DNA.md")
        e = {"hold": channel_feel.hold(d.read_text(encoding="utf-8")) or 1.5} if d.is_file() else None
    need = float((e or {}).get("hold", 1.5))
    hold = total - black - fade - last
    if hold >= need - .05:
        return []
    return [f"ending: the last word ends at {last:.2f} s and the picture holds {max(0, hold):.2f} s before the fade; an ending holds {need:.2f} s: "
            f"lengthen the last shot by {need - hold:.2f} s and give it the reference's own ending (RULES.md R14)" + (f". A channel that ends without a fade: build_timeline.py and the mix with --fade 0 --black 0 (counted here: {fade:g} s and {black:g} s)" if fade or black else "")]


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


def mix_stops(line):
    """which lines of device_mix stop the book: a device set aside, the same one twice in a row, or more than twice the uses the channel would have.
    The others are for the eye: a device that comes back a little early is no fault when the scene is good"""
    m = re.search(r"(\d+) uses in .*\(cap (\d+) ", line)
    return "is blocked (" in line or "twice in a row" in line or bool(m and int(m[1]) > 2 * int(m[2]))


# ------------------------------------------------------------------ the plan, before any shot is built
DATE = re.compile(r"\b(?:1[89]\d\d|20\d\d)\b")
ON_BLACK = re.compile(r"\b(?:on|over)\s+(?:a\s+|pure\s+|plain\s+)?black\b|\bblack\s+(?:card|screen|frame|slide)\b", re.I)
PAGE = re.compile(r"\b(?:page|article|headline|post|document|screenshot|capture|scan|website|advert|notice|letter|tweet)s?\b", re.I)


def _json(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def devices_named(r):
    d = r.get("reference_devices") or str(r.get("reference_device") or "").split("+")
    return [x.strip() for x in ([d] if isinstance(d, str) else d) if x and not str(x).startswith("none")]


def plan_rows(plan, timeline=None):
    """(shots in film order with start and end, are the times real?). Without a timeline the lengths are guessed from the words"""
    pj = _json(plan, {})
    rows = [dict(r) for r in (pj.get("shots", []) if isinstance(pj, dict) else pj) if isinstance(r, dict) and r.get("id")]
    tj = _json(timeline, {}) if timeline else {}
    if isinstance(tj, list):                                    # a table of one's own: [{"id", "f0", "f1"}] in frames, or with start and end in seconds
        tj = dict(shots=[dict(x, start=x.get("start", x.get("f0", 0) / 30), end=x.get("end", x.get("f1", 0) / 30)) for x in tj if isinstance(x, dict) and x.get("id") and ("f1" in x or "end" in x)])
    at = {str(r["id"]): r for r in tj.get("shots", []) if r.get("start") is not None and r.get("end") is not None}
    for r in list(at.values()):                                 # a booked scene of several clips is several rows: from the first one's start to the last one's end
        i = str(r.get("shot") or r["id"])
        if i != str(r["id"]):
            q = at.setdefault(i, dict(r, id=i))
            q["start"], q["end"] = min(q["start"], r["start"]), max(q["end"], r["end"])
    if rows and all(str(r["id"]) in at for r in rows):
        for r in rows:
            r["start"], r["end"] = float(at[str(r["id"])]["start"]), float(at[str(r["id"])]["end"])
            for k in ("words_span", "texts"):
                if at[str(r["id"])].get(k) and not r.get(k):
                    r[k] = at[str(r["id"])][k]
        return sorted(rows, key=lambda r: r["start"]), True
    t = 0.0
    for r in rows:
        r["start"], t = t, t + max(2.0, len(str(r.get("line") or "").split()) / 2.6)
        r["end"] = t
    return rows, False


def black_cards(style):
    """ids of the devices that are words on a nearly black screen, nothing real in them: `"black_card": true | false` in style.json, else
    measured on the device's picture, else read from its description"""
    sd, out = Path(style).parent, set()
    for d in (_json(style, {}) or {}).get("devices", []):
        if isinstance(d.get("black_card"), bool):
            out |= {d["id"]} if d["black_card"] else set()
            continue
        need = d.get("needs") if isinstance(d.get("needs"), dict) else {}
        if d.get("kind") in ("footage", "text_on_footage", "transition") or str(need.get("footage") or "none").strip().lower() not in ("none", "no", "-", ""):
            continue
        pic = next((p for p in (sd / a / f"{d['id']}{e}" for a in ("stills", "ref") for e in (".png", ".jpg")) if p.exists()), None)
        if pic:
            import numpy as np
            from PIL import Image
            g = np.asarray(Image.open(pic).convert("L").resize((320, 180)), float) / 255
            out |= {d["id"]} if g.mean() < .12 and (g < .15).mean() > .8 else set()
        elif re.search(r"\bblack\b.{0,30}\bcard\b|" + ON_BLACK.pattern, f"{d.get('looks_like')} {d.get('name', '').replace('_', ' ')}", re.I):
            out.add(d["id"])
    return out


def material(r, dev):
    """footage (moving or still, people too) | page | card (words) | built: what fills the screen of a planned shot"""
    if r.get("materials"):
        return _real().main_kind(r["materials"])
    ds = [dev[d] for d in devices_named(r) if d in dev]
    if r.get("type") in ("footage", "broll", "photo", "clip", "image") or r.get("role") == "footage":
        return "footage"
    for d in ds:
        need = d.get("needs") if isinstance(d.get("needs"), dict) else {}
        want = str(need.get("footage") or "")
        if want.strip().lower() not in ("", "none", "no", "-"):
            return "page" if PAGE.search(want) else "footage"
        if d.get("kind") in ("footage", "text_on_footage"):
            return "footage"
    # plain footage without a device, whatever its type is called
    clip = re.search(r"\.(mp4|mov|webm|mkv|m4v)$", str(r.get("src") or ""), re.I) or r.get("windows")
    if not ds and (clip or re.search(r"\bfootage\b", str(r.get("look") or ""), re.I)):
        return "footage"
    said = f"{r.get('subject')} " + " ".join(str(d.get("looks_like")) for d in ds)
    return "page" if PAGE.search(said) else "card" if r.get("type") in ("cards", "text") else "built"


def _real():
    sys.path[:0] = [p for p in [str(Path(__file__).resolve().parent / "lib")] if p not in sys.path]
    import real_pictures
    return real_pictures


def pictures_of(job, own=()):
    """[(where, words)] of the real footage and photos the job already has: ASSETS.md, the picks, the file names"""
    job, out = Path(job), []
    for line in (job / "ASSETS.md").read_text(encoding="utf-8", errors="replace").splitlines() if (job / "ASSETS.md").exists() else []:
        m = re.match(r"^\s*[-*]\s*([^:|]+):\s*real\s*\|([^|]*)\|?(.*)$", line, re.I)
        if m and m[1].strip() not in own:
            out.append((f"ASSETS.md {m[1].strip()}", m[3].strip() or m[2].strip()))
    sel = _json(job / "build" / "selection.json") or _json(job / "build" / "picks.json") or {}
    rows = sel if isinstance(sel, list) else sel.get("shots") or sel.get("picks") or list(sel.values())
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict) and str(r.get("id") or r.get("shot")) not in own:
            out.append((f"pick {r.get('id') or r.get('shot')}", " ".join(str(r.get(k) or "") for k in ("title", "what", "subject", "file", "src"))))
    for d in ("src", "library", "project/assets"):
        for f in sorted((job / d).glob("*")) if (job / d).is_dir() else []:
            if f.suffix.lower() in (".mp4", ".webm", ".mov", ".jpg", ".jpeg", ".png", ".webp"):
                out.append((f"{d}/{f.name}", f.stem.replace("_", " ").replace("-", " ")))
    return out


def channel_materials(dna):
    """{footage, page, card, built: share of the time} from DNA.md `## Materials`, or {}"""
    t = Path(dna).read_text(encoding="utf-8") if dna and Path(dna).exists() else ""
    if not re.search(r"^## Materials\s*$", t, re.M):
        return {}
    import materials_check
    out = dict.fromkeys(("footage", "page", "card", "built"), 0.0)
    for k, v in materials_check.shares(t).items():
        out[_real().kind(k)] += v
    return out


# ------------------------------------------------------------------ the word clock, before anything is rendered
WAIT = .1             # s a scene with words or a number on screen stays after its last word is finished
EARLY = .2            # s a plain picture cut may come before the word is finished: nobody notices
JOIN = set("and but or so the a an of to in on at for with that as".split())     # said without a stop, it leads into the next scene's words
EMPTY = .5            # s an empty dark screen may wait for its first word


def norm(v):
    return re.sub(r"[^a-z0-9]", "", str(v).lower())


def norms(text):
    return [n for n in map(norm, re.split(r"[\s\u2014/]+", str(text or ""))) if n]


def word_clock(src):
    """[{"word", "start", "end"}] from a words.json or a transcript.json: a list, {"words": [...]} or {"segments": [{"words": [...]}]}, with
    the keys word / start / end or w / s / e; [] when there is none"""
    d = src if isinstance(src, (list, dict)) else _json(src, []) if src else []
    if isinstance(d, dict):
        d = d.get("words") or [w for g in d.get("segments") or [] for w in g.get("words") or []]
    out = []
    for w in d or []:
        a = w.get("start", w.get("s")) if isinstance(w, dict) else None
        if a is not None:
            out.append(dict(word=str(w.get("word") or w.get("w") or w.get("text") or ""), start=float(a), end=float(w.get("end", w.get("e", a)))))
    return out


def word_ends(words, voice=None):
    """the end of every word; with the voice (alone, on the film's clock) the start of the silence that follows it when there is one:
    a transcript is off by up to 0.3 s"""
    E = [w["end"] for w in words]
    if not voice:
        return E
    import subprocess
    import numpy as np
    b = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(voice), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
    x = np.frombuffer(b, np.int16).astype(np.float32) / 32768
    n = len(x) // 160
    q = 20 * np.log10(np.sqrt((x[:n * 160].reshape(n, 160) ** 2).mean(1)) + 1e-6) < -45
    run, k = [], 0
    for i, v in enumerate(list(q) + [False]):
        if v:
            k += 1
        else:
            if k >= 8:
                run.append(((i - k) / 100, i / 100))
            k = 0
    for i, e in enumerate(E):
        c = [a for a, z in run if words[i]["start"] + .05 < a and a - .35 < e < z + .35]
        if c:
            E[i] = min(c, key=lambda a: abs(a - e))
    return E


def voice_of(words):
    """the voice alone, when it lies beside the word clock"""
    p = Path(words) if isinstance(words, (str, Path)) else None
    return next((f for d in (p.parent, p.parent / "audio") for f in (d / "voice.wav", d / "voice.mp3") if f.exists()), None) if p else None


def last_words(rows, words, E=None):
    """[(id, cut time, id of the next, seconds the word is cut or short, its text, wait until)]: scenes that leave before their last word is
    finished. A scene with that word or a number on screen waits for it (WAIT); another built scene may not cut into it; a plain picture may
    come EARLY. A word that belongs to the next scene (it opens that scene's line or text, or only joins: "and", "the") is no fault of this one. rows: id, start, end, line, texts, words_span, built"""
    E = E or [w["end"] for w in words]
    N, out = [norm(w["word"]) for w in words], []
    for a, b in zip(rows, rows[1:]):
        t = b["start"]
        i = max((i for i, w in enumerate(words) if w["start"] < t - .04), default=None)
        if i is None or words[i]["start"] < a["start"] - .1:
            continue
        late, own = E[i] - t, None
        if late <= -WAIT:
            continue
        # whose word is it
        after, sp = N[i:i + 3], b.get("words_span")
        nxt = [norms(b.get("line"))] + [norms(x.get("text")) for x in declared(b.get("texts"))]
        line = norms(a.get("line"))
        if isinstance(sp, (list, tuple)) and sp:
            own = i < sp[0]
        elif len(after) > 1 and any(x[:len(after)] == after for x in nxt):
            own = False
        elif N[i] in JOIN and not re.search(r"[.,;:!?]$", words[i]["word"].strip()):
            own = False
        elif line:
            own = N[i] in line[-3:] or after[:2] in [line[k:k + 2] for k in range(len(line) - 1)]
        else:
            own = t - words[i]["start"] > .35 * (E[i] - words[i]["start"])
        if not own:
            continue
        shown = any(N[i] in norms(x.get("text"))[-2:] for x in declared(a.get("texts")))     # the word itself stands on the screen
        number = a.get("built") and any(re.search(r"\d", words[k]["word"]) for k in (i - 1, i) if k >= 0)
        if late > (-WAIT if shown or number else WAIT if a.get("built") else EARLY) + 1e-6:
            out.append((a["id"], t, b["id"], late, words[i]["word"], E[i] + WAIT))
    return out


def empty_starts(rows, words, empty):
    """[(id, start, seconds)]: scenes of `empty` (words on a dark ground, nothing else) that show nothing until their first word is said"""
    out = []
    for r in rows:
        if r["id"] in empty:
            f = next((w["start"] for w in words if w["start"] >= r["start"] - .05), None)
            if f is not None and f < r["end"] and f - r["start"] >= EMPTY:
                out.append((r["id"], r["start"], f - r["start"]))
    return out


def built(kind, role, devs, dev):
    """words, pages, charts and cards: not a plain running picture"""
    if any((dev.get(d) or {}).get("kind") not in (None, "footage", "transition") for d in devs):
        return True
    named = [d for d in devs if d not in ("footage", "photo", "broll", "clip")]
    return role in ("cards", "graphics") or kind in ("cards", "graphics", "text", "page") or (bool(named) and role != "footage" and kind not in ("footage", "broll", "photo"))


def clock_lines(rows, words, fps, voice=None, empty=()):
    """the lines to look at, for `book` and `plan`"""
    if not words or len(rows) < 2:
        return []
    out = []
    for sid, t, nxt, late, word, until in last_words(rows, words, word_ends(words, voice)):
        what = f"{late:.2f} s before '{word}' is finished" if late > .005 else f"only {max(0, -late):.2f} s after '{word}'"
        out.append(f"{sid}: the next scene ({nxt}, {int(t // 60)}:{t % 60:05.2f}) arrives {what}: start it {round((until - t) * fps + .499):.0f} frames later ({until:.2f} s)")
    for sid, t, n in empty_starts(rows, words, set(empty)):
        out.append(f"{sid}: an empty dark screen for {n:.2f} s before its first word ({int(t // 60)}:{t % 60:05.2f}): let the scene before it stay, or bring the words earlier")
    return out


def declared(texts):
    """the texts a scene declares, however they are written, as [{"text", "start", "end"}]: a dict, a list [text, start, end], the bare words. What is no text is left out"""
    out = []
    for x in [texts] if isinstance(texts, (str, dict)) else texts or []:
        if isinstance(x, str):
            x = dict(text=x)
        elif isinstance(x, (list, tuple)) and x and isinstance(x[0], str):
            x = dict(text=x[0], **{k: v for k, v in zip(("start", "end"), x[1:3]) if isinstance(v, (int, float))})
        if isinstance(x, dict):
            out.append(x)
    return out


def film_texts(texts, start, end):
    """declared texts in film seconds. Written in shot seconds (every start inside the shot's length, one of them before the shot begins)
    they are moved; an end past the shot means "to its end". -> (texts, moved?)"""
    texts = declared(texts)
    on = [float(x["start"]) for x in texts if x.get("start") is not None]
    if not on or start < .3 or max(on) > end - start + .05 or min(on) < 0 or min(on) >= start - .05:
        return texts, False
    return [dict(x, **{k: round(min(float(x[k]) + start, end), 3) for k in ("start", "end") if x.get(k) is not None}) for x in texts], True


def _sources():
    sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
    import sources
    return sources


def _prints(file, a, b, fps=10):
    """the fingerprints (which half of each neighbour pair is lighter, 16 x 16) of a clip's pictures between two times; None = a flat picture"""
    import subprocess
    import numpy as np
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{max(0, a):.3f}", "-t", f"{max(.3, b - a):.3f}", "-i", str(file), "-an",
                        "-vf", f"fps={fps},scale=17:16:flags=area,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    n = len(r) // 272
    x = np.frombuffer(r[:n * 272], np.uint8).reshape(n, 16, 17).astype(np.int16)
    return (x[:, :, 1:] > x[:, :, :-1]).reshape(n, 256), x.reshape(n, 272).std(1) > 6


def alike(project, windows, ids, run=6, most=14):
    """[(id, id)]: which of these scenes play the same moment: `run` pictures in a row (10 a second) that differ in at most `most` of 256 bits,
    read from the cut clips themselves. A game or a talking head in one frame is alike at once, but not over a run. None: fewer than two clips"""
    from concurrent.futures import ThreadPoolExecutor
    import numpy as np
    import priority

    def look(j):
        """_prints(), kept as text"""
        def ask():
            x, lit = _prints(*j[1:])
            return [np.packbits(x).tobytes().hex(), "".join("01"[int(v)] for v in lit)] if len(x) else None
        x, lit = kept(project, "prints 10", j[1], j[2:], ask) or ("", "")
        return j[0], np.unpackbits(np.frombuffer(bytes.fromhex(x), np.uint8)).astype(bool).reshape(-1, 256), np.array([v == "1" for v in lit], bool)
    jobs = [(i, Path(project) / f, a, b) for i in ids for f, a, b in windows.get(i, []) if (Path(project) / f).exists()]
    if len({j[0] for j in jobs}) < 2:
        return None
    with ThreadPoolExecutor(priority.jobs(8)) as ex:
        P = list(ex.map(look, jobs))
    out = {}
    for k, (i, x, lit) in enumerate(P):
        for j, y, lit2 in P[k + 1:]:
            if i == j or (i, j) in out or min(len(x), len(y)) < run:
                continue
            D = np.where(lit[:, None] & lit2[None], (x[:, None] != y[None]).sum(2), 256)
            for o in range(-len(x) + run, len(y) - run + 1):
                d = np.diagonal(D, o)
                if (np.convolve(d <= most, np.ones(run), "valid") >= run).any():
                    out[(i, j)] = True
                    break
    return list(out)


def picture_lines(job, windows=None, project=None):
    """the same picture in two scenes: by its address and the second inside the source, not by the file's name (sources.repeats). Where
    ASSETS.md does not say the seconds, the booked clips themselves are compared"""
    say = lambda u: f"{u['id']}" + (f" ({u['t0']:.1f} to {u['t1']:.1f} s)" if u.get("t0") is not None else "")
    src, out, near, dark, rest = _sources(), [], {}, [], ": take another picture, or a moment more than 30 s away"
    for kind, a, b, gap in src.repeats(src.uses(job, windows)):
        if kind == "same":
            other = not a["still"] and project and windows and alike(project, windows, [a["id"], b["id"]]) == []
            out.append(f"{say(a)} and {say(b)}: " + (f"the same seconds of {a['key']} by ASSETS.md, but the clips do not look alike: another crop of one picture, or a wrong row"
                                                      if other else f"the same picture ({a['key']}){rest}"))
        elif kind == "near":
            near.setdefault(a["key"], []).append((gap, f"{say(a)} and {say(b)}, {gap:.0f} s apart"))
        else:
            hits = alike(project, windows, a) if project and windows else None
            if hits is None:
                dark.append(f"{', '.join(a)} from {b}")
            out += [f"{i} and {j}: the same picture ({b}){rest}" for i, j in hits or []]
    for key, L in near.items():
        out.append(f"one video, moments close to each other ({key}): " + "; ".join(t for _, t in sorted(L)[:3]) + (f" (and {len(L) - 3} more)" if len(L) > 3 else "") + ": look that they are not one picture")
    if dark:
        out.append(f"one video in several scenes, and ASSETS.md does not say which seconds of it ({'; '.join(dark[:4])}{' ...' if len(dark) > 4 else ''}): "
                   "look that no picture comes twice, and write the window (`45.2-49.9 s`) in the row")
    return list(dict.fromkeys(out))


LIGHTS_OFF = re.compile(r"(?i)\b(?:lights?|lamps?|it all|the (?:room|store|shop|screen|picture|scene|wall|whole \w+)|everything|coupons?|\w+ by \w+) (?:go(?:es)?|going|turn(?:s|ed)?|switch(?:es|ed)?|is switched|are switched|fall(?:s)?) (?:out|off|dark|black)\b|\blights?[ -](?:out|off)\b|\bswitch(?:es)? (?:off )?the lights?(?: off)?\b")


def other_numbers(r):
    """the percentages a scene shows that its line does not say, when it says one: 53 % on the page, 50 % in the voice"""
    of = lambda t: {float(x.replace(",", ".")) for x in re.findall(r"(\d+(?:[.,]\d+)?)\s*(?:%|per ?cent\b)", str(t or ""), re.I)}
    page = r.get("page") if isinstance(r.get("page"), dict) else {}
    said = of(r.get("line"))
    return said, (of(json.dumps([r.get("text"), page.get("mark")], ensure_ascii=False)) - said if said else set())


def plan_check(plan, style, timeline=None, dna=None, job=None):
    """-> (what stops, what to look at), each line with its shot ids. Read before the first shot is built, so nothing that exists is redone for it"""
    import math
    rows, timed = plan_rows(plan, timeline)
    sj = _json(style, {}) or {}
    dev = {d["id"]: d for d in sj.get("devices", [])}
    stop, warn = [], []
    if not rows:
        return stop, warn
    for r in rows:
        said, shown = other_numbers(r)
        if shown:
            warn.append(f"{r['id']}: another number on the screen: {', '.join(f'{x:g} %' for x in sorted(shown))}, and the voice says {', '.join(f'{x:g} %' for x in sorted(said))} (R5). Another passage of the page, or tell the user: they decide")
    guess = "" if timed else " (lengths guessed from the words: run it again after build_timeline.py)"
    # nearly black text cards
    dark = black_cards(style)
    black = [r for r in rows if set(devices_named(r)) & dark or (not devices_named(r) and r.get("type") in ("cards", "graphics", "text") and ON_BLACK.search(str(r.get("subject"))))]
    cap = max(2, math.ceil(1.5 * sum(float(dev[i].get("per_min") or 0) for i in dark if i in dev)))
    free = lambda r: len(str(r.get("designed") or "").split()) >= 3
    k = 0
    while k < len(black):
        inside = [r for r in black[k:] if r["start"] < black[k]["start"] + 60]
        if len(inside) > cap:
            ids = ", ".join(r["id"] for r in inside)
            text = (f"{len(inside)} nearly black text cards in the minute from {black[k]['start']:.0f} s ({ids}); at most {cap}: say some of them over footage, on a page "
                    f"or as a label{guess}")
            (stop if sum(not free(r) for r in inside) > 2 * cap else warn).append(text)
            k += len(inside)
        else:
            k += 1
    place = {r["id"]: n for n, r in enumerate(rows)}
    for a, b, c in zip(black, black[1:], black[2:]):
        if place[c["id"]] - place[a["id"]] == 2 and not any(map(free, (a, b, c))):
            stop.append(f"{a['id']}, {b['id']}, {c['id']}: three black text cards in a row. Give the middle one a real picture (or `\"designed\": \"why\"` in the plan)")
    # the device rules of `book`, before anything is built
    recs = [dict(id=r["id"], start_f=r["start"], end_f=r["end"], reference_device="+".join(devices_named(r))) for r in rows]
    if dev:
        warn += [x + (". `book` will refuse it" if mix_stops(x) else "") for x in device_mix(recs, 1, style)]
    # rule R23: bad news never switches a light off
    for r in rows:
        said = " ".join(str(r.get(x) or "") for x in ("subject", "look", "moves", "show"))
        m = LIGHTS_OFF.search(said)
        if m and not free(r):
            stop.append(f"{r['id']}: '{m[0]}': no light goes out over a scene for bad news (R23). Let the thing itself change (it falls, is crossed out, is taken away, turns red), or `\"designed\": \"why\"` when the lamp is what the line is about")
    # a date card, although there are pictures of that date
    if job:
        for r in rows:
            named = any("date" in str(dev[d].get("name", "")).split("_") for d in devices_named(r) if d in dev) and material(r, dev) != "footage"
            if r is rows[-1] or (r not in black and not named):                   # the last card closes the film: it may carry its dates
                continue
            said = " ".join(str(r.get(x) or "") for x in ("text", "subject", "line"))
            for y in dict.fromkeys(DATE.findall(said)):
                have = [w for w, words in pictures_of(job, {str(r["id"])}) if re.search(rf"(?<!\d){y}(?!\d)", words)]
                if have:
                    warn.append(f"{r['id']}: the date {y} on a card, and the job has real pictures of {y} ({', '.join(have[:3])}{' ...' if len(have) > 3 else ''}): "
                                "put the date over one of them")
                    break
    # real pictures, against the channel
    total = sum(r["end"] - r["start"] for r in rows) or 1
    got = dict.fromkeys(("footage", "page", "card", "built"), 0.0)
    for r in rows:
        r["material"] = material(r, dev)
        got[r["material"]] += 100 * (r["end"] - r["start"]) / total
    ch = channel_materials(dna)
    if ch and got["footage"] < .75 * ch["footage"]:
        made = sorted((r for r in rows if r["material"] in ("card", "built")), key=lambda r: r["start"] - r["end"])
        warn.append(f"real footage, photos and people {got['footage']:.0f} % of the film, the channel has {ch['footage']:.0f} %: the longest shots without a real picture are "
                    f"{', '.join(r['id'] for r in made[:6])}{guess}")
    if ch and got["card"] + got["built"] > ch["card"] + ch["built"] + 15:
        warn.append(f"cards and built scenes {got['card'] + got['built']:.0f} % of the film, the channel has {ch['card'] + ch['built']:.0f} %{guess}")
    if ch:
        warn += [f"{k} {got[k]:.0f} % of the film, the channel has {ch[k]:.0f} %{guess}" for k in ("page", "built") if ch[k] and far(got[k], ch[k])]
    halt, say = _real().check(rows, dev, dna, timed, word_clock(words_of(timeline)[0]) if timed else ())       # made of the same things, not one flat thing again and again, time to read
    stop += [x + guess for x in halt]
    warn += say
    sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
    import channel_feel
    halt, say = channel_feel.plan_rows(rows, dna)                # pictures a minute, the running object
    stop += [x + guess for x in halt]
    warn += world_pace(rows, style, guess) + bare_places(rows, style, guess) + [x + guess for x in say] + scene_pace(rows, dna) + without_period(rows)
    # the word clock and the pictures, as soon as the times are real
    if timed:
        w, fps = words_of(timeline)
        clock = [dict(id=str(r["id"]), start=r["start"], end=r["end"], line=r.get("line"), words_span=r.get("words_span"),
                      texts=[x["text"] for x in declared(r.get("texts") or r.get("text")) if x.get("text")],
                      built=built(r.get("type"), r.get("role"), devices_named(r), dev)) for r in rows]
        warn += clock_lines(clock, word_clock(w), fps, voice_of(w), {r["id"] for r in black if material(r, dev) != "footage"})
    if job:
        warn += picture_lines(job)
    return stop, warn


def words_of(timeline):
    """(the word clock of a timeline: its own list, the file it names or the one beside it; its pictures a second)"""
    tl = _json(timeline, {}) or {}
    tl = tl if isinstance(tl, dict) else {}
    w = tl.get("words")
    if not isinstance(w, list):
        w = next((f for f in (Path(timeline).with_name(n) for n in (w or "words.json", "words.json", "transcript.json")) if f.exists()), None)
    return w, float(tl.get("fps") or 30)


def plan_clock(plan, timeline, style=None, voice=None, cuts=False):
    """build/done_by.json: when every shot must be complete (lib/scene_clock.py), and the cuts that do not lie in the voice's pause. cuts=True moves them there, in the
    timeline itself. -> lines to look at"""
    sc = _clock()
    rows, timed = plan_rows(plan, timeline)
    if not timed:
        return []
    w, fps = words_of(timeline)
    voice, W = voice or voice_of(w), word_clock(w)
    dev = {d["id"]: d for d in (_json(style, {}) or {}).get("devices", [])} if style else {}
    R = [dict(id=str(r["id"]), start=r["start"], end=r["end"], arrive="cut" if kit_change(r.get("arrive"), dev) else r.get("arrive"), built=built(r.get("type"), r.get("role"), devices_named(r), dev)) for r in rows]
    if voice and not W:
        save(Path(plan).with_name("done_by.json"), json.dumps(sc.timing(R, [], [], fps)[0], indent=0))
        return [f"no words.json beside {Path(timeline).name}: the cuts are not compared with the voice" + (", none is moved" if cuts else "")]
    quiet, out = sc.pauses(voice) if voice else [], []
    done, C = sc.timing(R, W, quiet, fps)
    off = [c for c in C if c[4] and (c[1] < c[3] + sc.AFTER - .02 or c[2] - c[1] > .25)]
    if voice and cuts:
        made = any((Path(timeline).parent / "compositions").glob("*.html"))                        # scenes stand on these times already: only a cut that is wrong moves
        to = {c[0]: c[2] for c in (off if made else C) if c[4] and abs(c[2] - c[1]) > .5 / fps}
        far_ = max((abs(c[2] - c[1]) for c in C if c[0] in to), default=0)
        moved = _move_cuts(timeline, to, fps)
        for a, b in zip(R, R[1:]):
            if b["id"] in to:
                a["end"] = b["start"] = to[b["id"]]
        done, C = sc.timing(R, W, quiet, fps)
        out.append(f"{moved} cuts moved into the voice's pauses in {Path(timeline).name} (the largest by {far_:.2f} s)" + (f". These scenes are built on the old times, make them again: {', '.join(map(str, to))}" if made and moved else ""))
    elif voice:
        for i, at, to, said, _ in off:
            out.append(f"{i}: its cut at {sc.say_time(at)} ({at:.2f} s) " + (f"comes {said - at:.2f} s before the last word is finished" if said > at + .02 else f"leaves {at - said:.2f} s after the last word" if at < said + sc.AFTER - .02
                       else "comes early in a long pause") + f"; the voice's own pause: cut at {to:.2f} s")
        if off:
            out.append(f"{len(off)} of {len(C)} cuts do not use the pause of the voice: `shotbook.py plan ... --cuts` moves them all")
    else:
        out.append("no voice beside the words (voice.wav, or --voice): the pauses are not measured, the cuts stand on the transcript alone, which is off by up to 0.3 s")
    on = [r["id"] for r in R if r["built"] and done[r["id"]].get("said") is not None and not done[r["id"]].get("pause")]
    if on and voice:
        out.append("the voice runs straight on after " + ", ".join(f"{i} (complete by {done[i]['done_by']:.2f} s, its last word ends at {done[i]['said']:.2f})" for i in on[:8]) + (f" and {len(on) - 8} more" if len(on) > 8 else ""))
    save(Path(plan).with_name("done_by.json"), json.dumps(done, indent=0))
    return out


def _move_cuts(timeline, to, fps):
    """the new cuts, written into the timeline (or table): start, end, dur or f0, f1. Nothing else in it is touched"""
    d = _json(timeline)
    S = d if isinstance(d, list) else d["shots"]
    n = 0
    for a, b in zip([None] + S, S):
        i = str(b.get("shot") or b["id"])
        if i not in to or (a is not None and str(a.get("shot") or a["id"]) == i):
            continue
        n += 1
        for x, k, f in ((b, "start", "f0"), (a, "end", "f1")):
            if x is None:
                continue
            if k in x or f not in x:
                x[k] = round(to[i], 4)
            if f in x:
                x[f] = round(to[i] * fps)
            if "dur" in x:
                x["dur"] = round(x["end"] - x["start"], 4)
    save(timeline, json.dumps(d, indent=1, ensure_ascii=False))
    return n


def world_pace(rows, style, guess=""):
    """how often the plan changes place, against the channel (fingerprint.json beside style.json; the same numbers fingerprint.py measures
    on the finished film, here before anything is built). Shots in a row that share a `"world"` in the plan count as one place"""
    rng = (_json(Path(style).with_name("fingerprint.json"), {}) or {}).get("range") or {}
    import channel_feel
    out, s = [], channel_feel.spread(rows)
    if len(rows) >= 15 and "shot_spread" in rng and s < channel_feel.EVEN * rng["shot_spread"][0]:
        out = [f"rhythm: the lengths of the shots spread by {s:.2f}, the channel's by {rng['shot_spread'][0]:.2f} to {rng['shot_spread'][1]:.2f}: {channel_feel.UNEVEN}{guess}"]
    if "worlds_per_min" not in rng or "long_world_pct" not in rng or len(rows) < 6:
        return out
    runs, clip = [], lambda r: str(r.get("type") or "") in ("footage", "photo") and not r.get("device")
    for k, r in enumerate(rows):
        w = str(r.get("world") or "").strip().lower()
        if runs and w and runs[-1][0] == w and not (clip(r) and clip(rows[k - 1])):       # the next clip is another picture, whatever the plan calls the place
            runs[-1][1] += r["end"] - r["start"]
        else:
            runs.append([w, r["end"] - r["start"]])
    total = sum(n for _, n in runs) or 1
    per_min, long_ = 60 * len(runs) / total, 100 * sum(n for _, n in runs if n >= 8) / total
    hi, lo = rng["worlds_per_min"][1], rng["long_world_pct"][0]
    if per_min <= hi and long_ >= lo:
        return out
    return out + [f"the plan changes place {per_min:.0f} times a minute and is {long_:.0f} % of the time in places of 8 s or more; the channel {rng['worlds_per_min'][0]:.0f} to {hi:.0f} times, "
            f"{lo:.0f} to {rng['long_world_pct'][1]:.0f} %. Let shots that follow each other share one place (same `\"world\"` in the plan; two clips in a row are two places) and add things inside it. The finished film is measured the same way and stops above {hi + 2.5:.0f} or under {max(0, lo - 15):.0f} %{guess}"]


BARE = re.compile(r"\b(white|blank|bare|empty|plain|paper|black|dark)\b.*\b(stage|ground|page|card|screen|background|void|studio|floor)\b|^(white|black|blank|stage|void)$", re.I)


def bare_places(rows, style, guess=""):
    """the check `empty-share` of `look`, before anything is built: scenes that the plan itself puts on a bare ground"""
    rng = (_json(Path(style).with_name("fingerprint.json"), {}) or {}).get("range") or {}
    if "empty_fifth_pct" not in rng:
        return []
    L = [r for r in rows if BARE.search(str(r.get("world") or "").replace("_", " ").strip())]
    share, most = 100 * sum(r["end"] - r["start"] for r in L) / (sum(r["end"] - r["start"] for r in rows) or 1), rng["empty_fifth_pct"][1]
    if share < 1.25 * most or share < most + 5:
        return []
    return [f"{share:.0f} % of the plan stands on a bare ground ({', '.join(r['id'] for r in L[:18])}{' ...' if len(L) > 18 else ''}); the channel's emptiest video {most:.0f} %, and `look` measures it later. "
            f"Give the ones that lose nothing a real place: the table, the shelf, the street it belongs to{guess}"]


def far(film, channel):
    """is a share of the film far from the channel's? 33 for 17 is, 3 for 12 is, 14 for 17 is not"""
    return abs(film - channel) >= 7 and not .6 * channel <= film <= 1.5 * channel


def scene_pace(rows, dna):
    """more scenes than the channel's cuts give ("11 cuts a minute" in DNA.md) are time of the writers that no viewer sees"""
    m = re.search(r"(\d+(?:[.,]\d+)?) cuts (?:a|per) minute", Path(dna).read_text(encoding="utf-8")) if dna and Path(dna).exists() else None
    total = sum(r["end"] - r["start"] for r in rows)
    want = round(float(m[1].replace(",", ".")) * total / 60) if m else 0
    if not want or len(rows) < 1.08 * want:
        return []
    short = sorted(rows, key=lambda r: r["end"] - r["start"])[: len(rows) - want]
    return [f"{len(rows)} scenes, the channel's pace ({m[1]} cuts a minute) gives {want}: join some with their neighbour, the shortest are {', '.join(r['id'] for r in short[:8])}"]


YEAR = re.compile(r"(?<!\d)(1[89]\d\d|200\d)(?:s\b|(?!\d))")


def without_period(rows):
    """a line about another time, and a search without that time brings pictures of the wrong decade"""
    out = []
    for r in rows:
        said = YEAR.findall(str(r.get("line") or ""))
        if said and r.get("material") == "footage" and not re.search(r"(?<!\d)(1[89]|20)\d\d", " ".join(str(r.get(k) or "") for k in ("period", "show", "subject", "queries"))):
            out.append(f"{r['id']} ({said[-1]})")
    return [f"no time in the search, so pictures of the wrong decade come back: {', '.join(out[:10])}. Write place and time into `show` and `queries` (\"Milan street, 1930s\"), also for the lines after it that stay in that time"] if out else []


def kit_change(word, dev):
    """a change of scene that is a device of the kit ("leak": D04 light_leak): the pictures change with a cut, the device lies over it. -> its id, or ''"""
    from transitions import DEFAULT
    w = str(word or "cut").replace(":", " ").lower().split()[0]
    return "" if w in ("cut", "hard", *DEFAULT) else next((k for k, d in dev.items() if w in re.split(r"[_\W]+", str(d.get("name", "")).lower())), "")


def plan_command(a):
    st = Path(a.style)
    tl = a.timeline or Path(a.plan).with_name("timeline.json")
    clock = plan_clock(a.plan, tl, st, a.voice, a.cuts)
    stop, warn = plan_check(a.plan, st, tl, a.dna or st.parent / "DNA.md", a.job or Path(a.plan).resolve().parent.parent)
    named = {x.split(":")[0] for x in clock if ": its cut at " in x}                  # said once: the pause of the voice knows better than the transcript
    warn = clock + [x for x in warn if not ((m := re.search(r": the next scene \((\S+),", x)) and m[1] in named)]
    rows, timed = plan_rows(a.plan, tl)
    print(f"{len(rows)} shots, {rows[-1]['end'] if rows else 0:.0f} s{'' if timed else ' (guessed: no timeline yet)'}")
    print("\n".join([f"  STOP {x}" for x in stop] + [f"  look {x}" for x in warn]) or "  OK: cards, devices and real pictures add up like the channel")
    sys.exit(1 if stop else 0)


def _clock():
    sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
    import scene_clock
    return scene_clock


def late_command(a):
    """what `book` says about texts and markers, for the shots that are written: no booking, no film"""
    sc, pr = _clock(), Path(a.project)
    w = a.words or next((f for f in (pr / "words.json", pr.resolve().parent / "build" / "words.json", pr / "build" / "words.json") if f.exists()), None)
    L = sc.late(pr, set(a.ids) or None, word_clock(w), a.fps, print)
    print("\n".join("  " + sc.late_line(x) for x in L) or "  OK: every text and marker is complete in time")
    sys.exit(1 if L else 0)


def cues_command(a):
    """cues written as shot + event -> film seconds for sfx_vary.py and mix_audio.py"""
    sc = _clock()
    out, bad, look = sc.cues(a.project, a.cues, a.fps)
    for x in bad:
        print("  STOP", x)
    for x in look:
        print("  look", x)
    import ears
    for x in ears.said_of(out):                           # a note without a sound in it finds no recording
        print("  look", x)
    if a.out and not bad:
        save(a.out, json.dumps(out, indent=0, ensure_ascii=False))
    print(f"{len(out)} sounds, {len(look)} without their event, {len(bad)} that cannot be placed" + (f" -> {a.out}" if a.out and not bad else ""))
    sys.exit(1 if bad else 0)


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


def look_lines(recs, fps, pr, style, words, voice=None, events=True):
    """what `book` asks to look at before the render: last words, empty starts, the same picture twice. A check that breaks says so, it never stops the book"""
    dev = {d["id"]: d for d in (_json(style, {}) or {}).get("devices", [])} if style else {}
    black = black_cards(style) if style else set()
    rows, empty, windows = [], set(), {}
    for r in recs:
        m = r.get("meta") or {}
        w = m.get("windows") or []
        rows.append(dict(id=r["id"], start=r["start_f"] / fps, end=r["end_f"] / fps, line=m.get("line"), words_span=m.get("words_span"),
                         texts=[x["text"] for x in declared(m.get("texts")) if x.get("text")], built=built(m.get("type"), m.get("role"), devices_named(r), dev)))
        if not w and black & set(devices_named(r)):
            empty.add(r["id"])
        windows[r["id"]] = [(x["src"], x["in"], x["out"]) for x in w]
    job = next((d for d in (pr.resolve().parent, pr) if (d / "ASSETS.md").exists()), None)
    out = []
    for name, f in (("texts and markers in time", lambda: [_clock().late_line(x) for x in _clock().late(pr, None, word_clock(words), fps, out.append)] if events else []), ("the word clock", lambda: clock_lines(rows, word_clock(words), fps, voice, empty)), ("pictures twice", lambda: picture_lines(job, windows, pr) if job else [])):
        try:
            out += f()
        except Exception as e:                               # noqa: BLE001
            out.append(f"{name}: not checked ({type(e).__name__}: {e})")
    return out


def moments(style):
    """{effect of the kit: (the channel's clip of it, the second in it, its box "x,y,w,h" in px)}, for every effect whose clip is on this computer"""
    out, sd = {}, Path(style).resolve().parent if style else None
    for d in (_json(style, {}) or {}).get("devices", []) if style else []:
        m = d.get("reference") if isinstance(d.get("reference"), dict) else {}
        f = next((p for p in (sd.parent / m["clip"], sd / m["clip"]) if p.is_file()), None) if m.get("clip") else None
        if f and d.get("id"):
            b = d.get("box") if isinstance(d.get("box"), (list, tuple)) and len(d.get("box")) == 4 else (0, 0, 1, 1)
            out[d["id"]] = (f.as_posix(), float(m.get("clip_at") or 0), ",".join(str(round(v * (k if max(b) <= 1 else 1))) for v, k in zip(b, (1920, 1080, 1920, 1080))))
    return out


LENGTH = {}


def within(pr, w):
    """the second at which a clip's window ends, or the end of the file when that comes first: a scene may ask for more than the file holds, and then its last picture stands still"""
    f = Path(pr) / str(w["src"])
    if not re.search(r"\.(mp4|mov|webm|mkv|m4v)$", f.name, re.I) or not f.is_file():
        return w["out"]
    if f not in LENGTH:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration:format=duration", "-of", "default=nw=1:nk=1", str(f)], capture_output=True, text=True)
        LENGTH[f] = next((float(x) for x in r.stdout.split() if re.fullmatch(r"[\d.]+", x)), None)
    return w["out"] if LENGTH[f] is None or float(w["out"]) - LENGTH[f] < .1 else round(LENGTH[f], 3)      # two pictures more or less nobody sees


def with_moment(recs, style):
    """every scene beside its moment of the channel: written in the scene, or that of the first effect of the kit it names (a derived one: of its first parent). -> (what blocks, what to look at)"""
    kit, stop, alone = moments(style), [], []
    for r in recs:
        if r.get("ref") and r.get("at") is not None:
            continue
        names = devices_named(r) + list((r.get("derived") or {}).get("like") or [])
        got = next((kit[x] for x in names if x in kit), None)
        if got:
            r["ref"], r["at"] = got[:2]
            r["box"] = r["box"] if r.get("box") and r["box"] != "0,0,1920,1080" else got[2]
        elif names and not style:                                # nobody can look it up
            stop.append(f"{r['id']}: no reference moment (ref + at), and no --style to take it from")
        elif not str(r.get("reference_device") or "").startswith("none"):
            alone.append(r["id"])
    return stop, [f"no moment of the channel to lay beside {len(alone)} scenes: {', '.join(alone[:12])}{' ...' if len(alone) > 12 else ''}. Fine for plain pictures and for what this film shows in a way of its own"] if alone else []


def book(a):
    pr = Path(a.project)
    if any((pr / "build" / "shots").glob("*.json")):
        sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
        import transitions                                # meta arrive="slide u": both shots move, the arriving one starts earlier
        transitions.apply(pr)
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
    halt, beside = with_moment(recs, a.style)
    blocking += halt
    for r in recs:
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
        import priority
        with ThreadPoolExecutor(priority.jobs(6)) as pool:
            for (sid, w), cuts in zip(jobs, pool.map(lambda j: kept(pr, "cuts 10", pr / j[1]["src"], (j[1]["in"], j[1]["out"]), lambda: source_cuts(pr / j[1]["src"], j[1]["in"], j[1]["out"])), jobs)):
                for c in cuts or []:
                    blocking.append(f"{sid}: source cut at {c:.2f} s inside {w['src']} {w['in']:.2f}-{w['out']:.2f} (a stray shot on "
                                    "screen): move the window; if you LOOKED and it is one shot (a flash in it), give meta one_shot=\"why\"")
    blocking += finish_fields(recs, fps, _rules().min_hold(a.style)[0])
    if a.style:
        mix = device_mix(recs, fps, a.style, a.prior)
        blocking += [x for x in mix if mix_stops(x)]
    css = Path(a.theme) if a.theme else pr / "theme.css"      # without --theme the project keeps its own
    theme = theme_css(css.read_text(encoding="utf-8") if a.theme or css.exists() else "")
    if "backdrop-filter" in theme:
        blocking.append("theme.css: backdrop-filter (GPU render trap)")
    was = renew(pr / "theme.css", theme)
    if was and theme_css(was).replace(BASE_CSS, "") != theme.replace(BASE_CSS, ""):
        print("  theme.css is another one than before: everything that was filmed with the old one is filmed again")
    renew(pr / "index.html", index_page(recs, fps, total, a.title))
    if not (pr / "assets" / "gsap.min.js").exists():
        blocking.append("assets/gsap.min.js missing")
    save(pr / "hyperframes.json", json.dumps({"name": a.title, "width": 1920, "height": 1080, "fps": fps}, indent=2))
    # timeline for the gate: one row per footage window (a shot holding 3 clips is 3 rows), texts, designed cuts
    words = json.loads(Path(a.words).read_text(encoding="utf-8")) if a.words else {"words": []}
    if not a.not_last:
        blocking += ending(words if isinstance(words, list) else words.get("words", []), total, a.fade, a.black, a.style)
    wl = words.get("words", words) if isinstance(words, dict) else words
    save(pr / "words.json", json.dumps({"total": total, "words": [w for w in wl if w.get("start", 0) < total]}))
    shots, designed, shifted = [], [float(x) for x in a.designed.split(",")] if a.designed else [], []
    for r in recs:
        s0, s1 = r["start_f"] / fps, r["end_f"] / fps
        m = dict(r.get("meta") or {})
        wins = [dict(w, out=within(pr, w)) for w in m.pop("windows", None) or []]
        base = dict(id=r["id"], start=round(s0, 4), end=round(s1, 4), dur=round(s1 - s0, 4), look=r["look"],
                    moves=r["moves"], why=r["why"], reference=dict(file=r["ref"], at=r["at"], box=r["box"]))
        devs = [d for d in str(r.get("reference_device") or "").split("+") if d and not d.startswith("none")]
        if devs:
            base["reference_device"], base["reference_devices"] = devs[0], devs
            base["device"] = devs[0]
        base.update(m)
        base["texts"], moved = film_texts(m.get("texts"), s0, s1) if m.get("texts") else (m.get("texts"), False)
        if moved:
            shifted.append(r["id"])
        elif not base["texts"]:
            base.pop("texts", None)
        base["device_source"] = r.get("device_source", "reference")
        if base["device_source"] == "derived":
            base["derived"] = r.get("derived") or {}
            dv = base["derived"]
            if not dv.get("beat") or len(dv.get("like") or []) < 2:
                blocking.append(f"{r['id']}: derived device without its beat (derived_beat) or its 2-3 closest pack devices "
                                f"(derived_like): start with kit_check.py brief, steps/2-plan.md, A line no device fits")
        if m.get("transition_in") not in (None, "cut", "hard") or m.get("over"):
            designed.append(round(s0, 3))
        if len(wins) <= 1:
            if wins:
                w = wins[0]
                base.update(src=w["src"], src_in=w["in"], src_out=w["out"])
            shots.append(base)
            continue
        for k, w in enumerate(wins):
            e = dict(base, id=f"{r['id']}{chr(97 + k)}", shot=r["id"])          # rows of one scene: the gate counts its device and texts once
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
        with contextlib.suppress(ValueError):                 # another drive: no relative path
            tl["style"] = Path(os.path.relpath(a.style, pr)).as_posix()
    save(pr / "timeline.json", json.dumps(tl, indent=1))
    save(pr / "plan.json", json.dumps({"shots": shots}, indent=1))
    save(pr / "parts.json", json.dumps({"fps": fps, "total": total, "parts": [
        {"part": 1, "t0": 0, "t1": total, "dur": total, "pre": 0}]}))
    save(pr / "shots.json", json.dumps({"fps": fps, "title": a.title, "shots": recs}, indent=1))
    look = look_lines(recs, fps, pr, a.style, wl, a.voice or voice_of(a.words), not a.no_events)
    look += beside + ([x for x in mix if not mix_stops(x)] if a.style else [])
    if shifted:
        look.append(f"texts written in shot seconds, moved to film seconds in timeline.json: {', '.join(shifted[:12])}{' ...' if len(shifted) > 12 else ''}")
    save(pr / "build_report.json", json.dumps({"route": "shotbook", "shots": len(recs), "total": total,
                                               "blocking": blocking, "look": look}, indent=1))
    print(f"{len(recs)} shots, {total:.2f} s -> {pr}/index.html, timeline.json ({len(shots)} rows)")
    for b in blocking:
        print("  BLOCK", b)
    for b in look:
        print("  look ", b)
    sys.exit(1 if blocking else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("book")
    b.add_argument("project")
    b.add_argument("--fps", type=int, default=30)
    b.add_argument("--words")
    b.add_argument("--voice", help="the voice alone, on the film's clock: the real end of each word (default: voice.wav beside words.json)")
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
    b.add_argument("--no-events", action="store_true", help="do not read the scenes' own events (texts and markers that are complete too late)")
    q = sp.add_parser("plan")
    q.add_argument("plan")
    q.add_argument("--style", required=True)
    q.add_argument("--timeline", help="default: timeline.json beside the plan")
    q.add_argument("--dna", help="default: DNA.md beside style.json")
    q.add_argument("--job", help="the film's folder (ASSETS.md, build/, src/): default the folder above the plan's")
    q.add_argument("--voice", help="the voice alone, on the film's clock (default: voice.wav beside the words)")
    q.add_argument("--cuts", action="store_true", help="move the cuts of the timeline into the voice's own pauses")
    t = sp.add_parser("late")
    t.add_argument("project")
    t.add_argument("ids", nargs="*")
    t.add_argument("--words", help="default: words.json of the project or of the film's build folder")
    t.add_argument("--fps", type=int, default=30)
    c = sp.add_parser("cues")
    c.add_argument("project")
    c.add_argument("cues", nargs="+")
    c.add_argument("--out", help="the list with film seconds, for sfx_vary.py and mix_audio.py")
    c.add_argument("--fps", type=int, default=30)
    a = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
    import priority
    priority.apply()                                          # book works beside the camera and the user: the switch counts here too
    priority.guard_tree(type("Me", (), dict(pid=os.getpid(), poll=staticmethod(lambda: None))), every=1)       # and the browser of scene_clock.py
    if a.cmd == "book":
        book(a)
    if a.cmd == "plan":
        sys.stdout.reconfigure(encoding="utf-8")
        plan_command(a)
    if a.cmd in ("late", "cues"):
        sys.stdout.reconfigure(encoding="utf-8")
        (late_command if a.cmd == "late" else cues_command)(a)


if __name__ == "__main__":
    main()
