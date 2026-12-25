#!/usr/bin/env python3
"""
transitions.py - two-sided changes of picture for the shots of shotbook.py: the next shot lies over the last frames of the shot before it,
and both pictures move on one clock. A shot file knows nothing about it, apart from one word in its meta:

    meta=dict(arrive="whip l", ...)          kind [direction] [frames] [hold]
      cut                 nothing is added (the default)
      slide u|d|l|r [12]  both pictures on one strip, one edge against the other, moving up, down, left or right
      whip  l|r|u|d [9]   the same strip, fast, blurred along its way
      push  [12]          the camera flies into the old picture, the new one comes out of its depth and lands
      dissolve [10]       only where the channel dissolves; both still move
      hold                the new shot waits at its first picture until the cut (default: its own clock already runs, from a negative t, so that its
                          camera moves too; for a shot whose code cannot stand t < 0)

    python transitions.py PROJECT                          all shots written so far, after them and before `shotbook.py book`; call it again at any time
    python transitions.py PROJECT s012=slide:u:12 s013=cut the lead's own table: it wins over the word in the shot, and it is kept in
                                                           build/arrive.json (s012= takes one out again)
    python transitions.py PROJECT --look DIR [s012 ...]    films each change picture by picture with look.py's browser: DIR/s012.mp4 and a sheet of all its
                                                           pictures, and names a black line or a black hole between the two pictures, and an arrival on an
                                                           empty ground

What stays the same: the length of the film, the frame at which every shot begins to count its time (t = 0 at the cut), so voice, words, cues and texts.
What changes: the arriving shot is on screen `frames` earlier, over the end of the shot before. That shot is not made longer: its last sentence must be over by then.
A thing that comes in by itself at t = 0 would come in twice: it stands there already when the shot arrives (enter() of the pack's common.py sees to it).
A clip that plays from the start of a shot starts earlier in its file: cut every clip with half a second before the part you want.
The untouched shot is kept in build/plain/. Each call starts from there, or from the shot when it was written again since.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT = dict(slide=("u", 12), whip=("l", 9), push=("", 12), dissolve=("", 10))
WAY = dict(l=(-1, 0), r=(1, 0), u=(0, -1), d=(0, 1))
MARK = "<!-- two-sided: made by transitions.py. Change the shot's own file and write it again, not this one -->\n"
ALONE = 6                                          # frames a shot must have for itself, between its arrival and the next one's
STILL = [0, 0, 1, 1, 1, 0, 0, 0, 0]


# ------------------------------------------------------------------------------------------------- what moves, frame by frame
def spec(text):
    """'whip l 9' or 'whip:l:9' -> (kind, direction, frames, hold)"""
    w = str(text or "cut").replace(":", " ").lower().split()
    kind = w[0]
    if kind in ("cut", "hard"):
        return "cut", "", 0, False
    if kind not in DEFAULT:
        raise SystemExit(f"arrive={text!r}: one of cut, {', '.join(DEFAULT)}")
    way, n = DEFAULT[kind]
    hold = False
    for x in w[1:]:
        if x.isdigit():
            n = int(x)
        elif x in WAY and way:
            way = x
        elif x == "hold":
            hold = True
        else:
            raise SystemExit(f"arrive={text!r}: {x!r} is no direction, number of frames or 'hold'")
    if not 4 <= n <= 24:
        raise SystemExit(f"arrive={text!r}: 4 to 24 frames")
    return kind, way, n, hold


def rows(kind, way, n, size=(1920, 1080)):
    """(leaving, arriving): one row a frame, [x, y, scale x, scale y, light, blur along x, blur along y, soft edge px,
    opening: 0 = the whole picture, else the size of a soft hole in the middle through which it is seen]. Row k of both is the
    same frame of the film, so neither side can move before the other. Frame 0 already moves; the frame after the last row is at rest"""
    out, come = [], []
    smooth = lambda v: (lambda q: q * q * (3 - 2 * q))(min(1., max(0., v)))
    for k in range(n):
        u = (k + 1) / (n + 1)
        if kind in ("slide", "whip"):
            dx, dy = WAY[way]
            long_ = size[0] if dx else size[1]
            p = 4 * u ** 3 if u < .5 else 1 - 4 * (1 - u) ** 3
            speed = long_ * 12 * min(u, 1 - u) ** 2 / (n + 1)                      # px a frame
            b = min(44., (.144 if kind == "whip" else .07) * speed)                  # the smear of a camera whose shutter is open for half, or a quarter, of the frame
            b = 0 if b < .35 else round(b, 2)
            s = round(1 + 6 * b / long_, 4)                                         # blur eats 3 b of every edge: the picture is that much longer along its way, so nothing shows between the two
            go = min(long_ - 1, max(1, round(long_ * p)))
            a, c = go - 1, long_ - go                                               # they lie over each other by a pixel
            line = lambda v: [v * dx, v * dy, s if dx else 1, s if dy else 1, 1, b if dx else 0, b if dy else 0, 0, 0]
            out.append(line(a))
            come.append(line(-c))
        elif kind == "push":
            s = 1 + .9 * u ** 2.2
            b = min(12., (s - 1) * 150)
            w = max(0., (u - .28) / .72)
            q = 1 - .12 * (1 - w) ** 3
            hole = .5 + 2.1 * w / .55                                               # it opens in the middle, where the camera flies to: no frame round the new picture
            out.append([0, 0, round(s, 5), round(s, 5), 1, round(b, 2), round(b, 2), 0, 0])
            come.append([0, 0, round(q, 5), round(q, 5), round(min(1., w / .12), 4), *[round(8 * (1 - w) ** 2.5, 2)] * 2, round(1900 * (1 - q), 1), 0 if hole >= 2.6 else round(hole, 3)])
        elif kind == "dissolve":
            s, q = 1 + .05 * u, 1 + .04 * (1 - u) ** 2
            out.append([0, 0, round(s, 5), round(s, 5), 1, *[round((s - 1) * 180, 2)] * 2, 0, 0])      # never more blur than the scale has room for at the edges
            come.append([0, 0, round(q, 5), round(q, 5), round(smooth(u), 4), *[round((q - 1) * 180, 2)] * 2, 0, 0])
    return out, come


JS = r"""
  /* the change of picture: IN = how this shot arrives, OUT = how it leaves, one row a frame (transitions.py) */
  const TWO_=%s,twin_=get('twin'),two_=n=>{n=Math.round(n*1000)/1000;
    const at=(R,k)=>{const i=Math.floor(k),f=k-i,a=R[i],b=R[i+1]||(R===TWO_.in?%s:a);return f<.002?a:a.map((v,j)=>v+(b[j]-v)*f)};
    const go=n-(TWO_.last-TWO_.out.length),r=n<TWO_.in.length?at(TWO_.in,n):TWO_.out.length&&go>=0?at(TWO_.out,Math.min(go,TWO_.out.length-1)):null,S=twin_.style;
    if(!r){S.transform=S.filter=S.webkitMaskImage='none';S.opacity=1;return}
    const [x,y,sx,sy,o,bx,by,f,h]=r,g=d=>'linear-gradient('+d+'deg,transparent 0,#000 '+f+'px,#000 calc(100%% - '+f+'px),transparent 100%%)';
    S.transform='translate3d('+x+'px,'+y+'px,0) scale('+sx+','+sy+')';S.opacity=o;
    if(bx!==by){root.querySelector('#tw_%s feGaussianBlur').setAttribute('stdDeviation',bx+' '+by);S.filter='url(#tw_%s)'}else S.filter=bx>.2?'blur('+bx+'px)':'none';
    S.webkitMaskImage=f>.5?g(90)+','+g(180)+(h?',radial-gradient(ellipse '+50*h+'%% '+50*h+'%% at 50%% 50%%,#000 45%%,transparent 100%%)':''):'none';S.webkitMaskComposite='source-in'};
"""


# ------------------------------------------------------------------------------------------------- one shot
def _once(doc, old, new, sid):
    if doc.count(old) != 1:
        raise SystemExit(f"{sid}: {old.strip()!r} is {doc.count(old)} times in its page, not once: transitions.py works on the pages that shotbook.py writes")
    return doc.replace(old, new)


def wrap(doc, sid, arrive=None, leave=None, room=None):
    """the page of a shot with its arrival and the arrival of the next shot. arrive, leave = what spec() returns. room(src) = seconds a clip file has"""
    kind, way, lead, hold = arrive or spec("cut")
    k2, w2, tail, _ = leave or spec("cut")
    notes = []
    fps = float(re.search(r"const fps=([\d.]+)", doc)[1])
    root = re.search(r"<div\b[^>]*data-composition-id=[^>]*>", doc)
    n = round(float(re.search(r'data-duration="([\d.]+)"', root[0])[1]) * fps)
    size = [int(re.search(rf'data-{s}="(\d+)"', root[0])[1]) for s in ("width", "height")]
    if n - tail < ALONE:
        raise SystemExit(f"{sid}: {n} frames, and the next shot arrives over the last {tail} of them: make that change shorter, or this shot longer")
    late, total = lead / fps, n + lead
    tag = re.sub(r'data-duration="[\d.]+"', f'data-duration="{total / fps:.8f}"', root[0])
    if lead:
        tag = tag.replace("background:#000", "background:transparent")
    doc = doc.replace(root[0], tag, 1)

    def video(m):
        t = m[0]
        g = lambda a: float(re.search(rf'data-{a}="([-\d.]+)"', t)[1])
        s, d, at = g("start"), g("duration"), g("media-start")
        if s <= .001 and lead:                                      # it plays when the shot begins: it has to be there when the shot arrives
            k = min(late, at)
            src = re.search(r'src="([^"]+)"', t)[1]
            if k < late - .001:
                have = room(src) if room else None
                what = f"{sid}: {src} has {at:.2f} s before its first picture, the arrival needs {late:.2f} s"
                if have and have >= at + d + late - k - .02:
                    notes.append(f"{what}: it runs {late - k:.2f} s late in this shot")
                else:
                    notes.append(f"{what}, and nothing to spare at its end: its last picture stands still for {late - k:.2f} s. Cut it again with 0.5 s more in front")
            s, d, at = 0., d + late, at - k
        else:
            s += late
        for a, v in (("start", s), ("duration", d), ("media-start", at)):
            t = re.sub(rf'data-{a}="[-\d.]+"', f'data-{a}="{v:.6f}"', t, count=1)
        return t
    if lead:
        doc = re.sub(r"<video\b[^>]*>", video, doc)
        doc = _once(doc, "function source(t){", f"function source(t){{t+={late:.8f};", sid)
    doc = _once(doc, '<div class="sc"', f'<svg width="0" height="0" style="position:absolute"><filter id="tw_{sid}" x="-20%" y="-20%" width="140%" height="140%" color-interpolation-filters="sRGB">'
                f'<feGaussianBlur stdDeviation="0 0"/></filter></svg><div data-part="twin" style="position:absolute;inset:0;transform-origin:50% 50%"><div class="sc"', sid)
    doc = _once(doc, "</div>\n<script>\n(function(){", "</div></div>\n<script>\n(function(){", sid)
    table = dict(last=total, out=rows(k2, w2, tail, size)[0], **{"in": rows(kind, way, lead, size)[1]})
    doc = _once(doc, "  const play={", JS.lstrip("\n") % (json.dumps(table, separators=(",", ":")), json.dumps(STILL), sid, sid) + "  const play={", sid)
    clock = lambda x: f"Math.max(0,{x}-{late:.8f})" if hold else f"{x}-{late:.8f}"
    doc = _once(doc, "draw(n/fps)}", f"draw({clock('n/fps')});two_(n)}}", sid)
    doc = _once(doc, "\n  draw(0);\n", f"\n  draw({clock('0')});two_(0);\n", sid)
    doc, k = re.subn(r"\{filmFrame:\d+,duration:[\d.]+", f"{{filmFrame:{total},duration:{total / fps:.8f}", doc)
    doc, j = re.subn(r"tl\.set\(\{\},\{\},[\d.]+\)", f"tl.set({{}},{{}},{total / fps:.8f})", doc)
    if (k, j) != (1, 1):
        raise SystemExit(f"{sid}: its timeline is not the one shotbook.py writes")
    return MARK + doc, notes


def record(r, arrive, fps):
    """the shot's record: on screen from start_f (earlier), its time and everything in it counted from cut_f as before"""
    kind, _, lead, _ = arrive
    r = json.loads(json.dumps(r))
    if not lead:
        return r
    m = r.setdefault("meta", {})
    r["cut_f"], r["start_f"] = r["start_f"], r["start_f"] - lead
    m["over"], m["transition_in"] = f"two-sided {kind}: the shot before it still moves", kind
    for w in m.get("windows") or []:                 # counted from start_f
        if w.get("at", 0) <= .001:
            k = min(lead / fps, w["in"])
            w["in"], w["at"] = round(w["in"] - k, 5), 0.
            w["out"] = round(w["out"] + lead / fps - k, 5)
        else:
            w["at"] = round(w["at"] + lead / fps, 5)
    return r


# ------------------------------------------------------------------------------------------------- the whole project
def _length(f):
    import subprocess
    o = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout.strip()
    try:
        return float(o)
    except ValueError:
        return None


def plain(project):
    """[(record, page)] of the shots as they were written, in the order of the film"""
    pr, out = Path(project), []
    keep = pr / "build" / "plain"
    keep.mkdir(parents=True, exist_ok=True)
    for j in (pr / "build" / "shots").glob("*.json"):
        c = pr / "compositions" / f"{j.stem}.html"
        doc, rec = c.read_text(encoding="utf-8"), j.read_text(encoding="utf-8")
        if doc.startswith(MARK):
            doc, rec = ((keep / f"{j.stem}{e}").read_text(encoding="utf-8") for e in (".html", ".json"))
        else:
            for e, x in ((".html", doc), (".json", rec)):
                (keep / f"{j.stem}{e}").write_text(x, encoding="utf-8", newline="\n")
        out.append((json.loads(rec), doc))
    return sorted(out, key=lambda x: x[0]["start_f"])


def apply(project, table=None, say=print):
    """gives every shot of the project its arrival: the word in its meta ("arrive"), or table = {shot id: "whip l 9"}. -> {id: (kind, frames)}"""
    pr, S = Path(project), plain(project)
    if not S:
        raise SystemExit(f"no shots in {pr / 'build' / 'shots'}")
    lost = set(table or {}) - {r["id"] for r, _ in S}
    if lost:
        raise SystemExit(f"no such shot: {', '.join(sorted(lost))}")
    f = pr / "build" / "arrive.json"                 # the lead's table, kept for the next call (book makes one too)
    kept = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    if table:
        for k, v in table.items():
            spec(v)
        kept = {k: v for k, v in {**kept, **table}.items() if v}
        f.write_text(json.dumps(kept, indent=1), encoding="utf-8", newline="\n")
    table = kept
    how = []
    for i, (r, _) in enumerate(S):
        x = spec(table.get(r["id"]) or (r.get("meta") or {}).get("arrive"))
        if x[2] and (not i or S[i - 1][0]["end_f"] != r["start_f"]):
            say(f"  {r['id']}: {x[0]} left out, " + ("nothing is on screen before it" if not i else f"it does not begin where {S[i - 1][0]['id']} ends"))
            x = spec("cut")
        how.append(x)
    done = {}
    for i, (r, doc) in enumerate(S):
        nxt = how[i + 1] if i + 1 < len(S) else spec("cut")
        c, j = pr / "compositions" / f"{r['id']}.html", pr / "build" / "shots" / f"{r['id']}.json"
        if how[i][2] or nxt[2]:
            fps = float(re.search(r"const fps=([\d.]+)", doc)[1])
            doc, notes = wrap(doc, r["id"], how[i], nxt, lambda src: _length(pr / src))
            r = record(r, how[i], fps)
            for x in notes:
                say("  " + x)
        for f, x in ((c, doc), (j, json.dumps(r, indent=1))):
            if f.read_text(encoding="utf-8") != x:                   # an unchanged page keeps its date: the render keeps its piece
                f.write_text(x, encoding="utf-8", newline="\n")
        done[r["id"]] = how[i][0], how[i][2]
    count = {}
    for k, _ in done.values():
        count[k] = count.get(k, 0) + 1
    say(f"{len(done)} shots: " + ", ".join(f"{v} {k}" for k, v in sorted(count.items(), key=lambda x: -x[1])))
    return done


# ------------------------------------------------------------------------------------------------- looking at them
def black(pic, limit=14, share=.9):
    """rows and columns of a picture (h, w, 3) that are black over nearly their whole length"""
    dark = pic.max(2) < limit
    return int((dark.mean(1) > share).sum()), int((dark.mean(0) > share).sum())


def film(project, ids, out, more=2, say=print):
    """each change picture by picture, both shots in one page, by the engine of look.py. -> {id: [pictures]}"""
    import io
    sys.path[:0] = [str(HERE.parent), str(HERE)]
    import look
    import numpy as np
    from PIL import Image
    pr, out = Path(project), Path(out)
    R = sorted((json.loads(f.read_text(encoding="utf-8")) for f in (pr / "build" / "shots").glob("*.json")), key=lambda r: r.get("cut_f", r["start_f"]))
    out.mkdir(parents=True, exist_ok=True)
    jobs = []
    for a, r in zip(R, R[1:]):
        if (ids and r["id"] not in ids) or (not ids and "cut_f" not in r):
            continue
        A, B = look.Scene(pr, a["id"]), look.Scene(pr, r["id"])
        fps = round((r["end_f"] - r["start_f"]) / B.dur, 3)
        f0, f1 = r["start_f"] - more, r.get("cut_f", r["start_f"]) + more
        c, pics = look.Clip(out / f"{r['id']}.mp4", fps), []

        def save(i, t, data, c=c, pics=pics):
            if i == 0:
                pics.clear()
            pics.append(np.asarray(Image.open(io.BytesIO(data)).convert("RGB")))
            c.add(i, t, data)
        q = look.Job(look.Stage(pr, [(A, a["start_f"] / fps, A.dur, ""), (B, r["start_f"] / fps, B.dur, "")], f"{a['id']}+{r['id']}"), [f / fps for f in range(f0, f1)], save)
        q.id, q.pics, q.clip, q.first, q.cut = r["id"], pics, c, f0 - r["start_f"], r.get("cut_f", r["start_f"]) - r["start_f"]
        jobs.append(q)

    def done(q):
        q.clip.stop()
        P = q.pics
        ends = [black(P[0]), black(P[-1])]
        for i, p in enumerate(P):
            b = black(p)
            if any(b[j] > 1.5 * max(e[j] for e in ends) + (8 if any(e[j] for e in ends) else 0) for j in (0, 1)):          # a dark scene has black lines of its own
                say(f"  LOOK {q.id} picture {q.first + i:+d}: {b[0]} black rows, {b[1]} black columns that neither shot has")
        if P[min(q.cut - q.first, len(P) - 1)].std() < 3:
            say(f"  LOOK {q.id}: nothing stands on its ground yet when it has arrived: arrive=\"cut\", or its first thing there from t = 0")
        ims = [look.tag(Image.fromarray(p).resize((480, 270), Image.LANCZOS), f"{q.id} {q.first + i:+d}" + (" cut" if q.first + i == q.cut else "")) for i, p in enumerate(P)]
        look.sheet(ims, 5, out / f"{q.id}.jpg")
        say(f"{out / q.id}.jpg, .mp4: {len(P)} pictures" + (f"; did not load: {', '.join(q.lost)}" if q.lost else ""))
    look.film(jobs, say=done)
    return {q.id: q.pics for q in jobs}


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        sys.exit(__doc__)
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    look_to = None
    if "--look" in a:
        i = a.index("--look")
        look_to = a[i + 1]
        del a[i:i + 2]
    table = dict(x.split("=", 1) for x in a[1:] if "=" in x)
    apply(a[0], table)
    if look_to:
        film(a[0], [x for x in a[1:] if "=" not in x] or list(table), look_to)


if __name__ == "__main__":
    main()
