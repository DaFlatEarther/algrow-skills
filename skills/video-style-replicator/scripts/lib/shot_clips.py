#!/usr/bin/env python3
"""
shot_clips.py - precise clips for every footage shot of the plan, in one command: the very thing the line names, not generic stock.

    python source.py clips check PLAN.json [--needs build/searches.json]                 are the searches there, and precise? (no request)
    python source.py clips find  PLAN.json --out clips [--minutes N] [--only s014,s020]  run it in the background: sheets come part by part
    python source.py clips take  PLAN.json --out clips VERDICTS.json --to project/assets   the chosen clips, 1920x1080, 30 fps, and their ASSETS.md rows

Write the searches into the shots of plan.json, or into a file of their own ({"s014": {...}}, --needs; default: searches.json beside the plan):
    {"show": "people waiting in a long line outside an Apple store",      what a camera sees (default: "subject")
     "queries": ["iPhone launch line outside Apple Store", "..."],         2 or 3 searches: the thing itself, then its surroundings or its use
     "must": ["Apple Store"], "say": ["waiting in line"],                  names that prove it is the right one; words a narrator says near that moment
     "not": ["a protest"], "when": "2010s",                                lookalikes to refuse; the years of the picture (only if they matter)
     "stock": ["people waiting in line"], "archive": [...], "nasa": [...],  free libraries (Mixkit + Coverr, archive.org, NASA), beside or instead of YouTube
     "people_ok": true, "still": "why no clip can exist", "same_as": "s013"}
"real": false marks a line about people or things in general: its "queries" then go to the free libraries, "yt" searches YouTube as well.
Shots looked at: type footage / broll / clip or role footage, and every shot named in --needs.

find: all searches, then about 2 videos per shot, all downloads asked for together. YouTube goes through the Algrow downloader when the
person has a key (ALGROW_API_KEY), else over the ways of source.py yt (own connection, paced, or proxies); BROLL_NO_DIRECT=1 keeps the own
connection off YouTube. Videos put into OUT/given/ as <shot>__<YouTube id>__<start second>.mp4 by any other downloader count too, and so do
--own folders (the library, the user's files). A part of the film (--part, 9 shots) is cut and drawn as soon as its shots have their videos:
OUT/review/part_01.jpg with up to 5 candidates per shot, each cut clean to the length of its shot, and the flags of the checks (another era, text or
logo, still picture, low resolution, already used ...). OUT/STATUS.md says what is ready. A second `find --only` adds to those shots.
VERDICTS.json: {"s014": {"pick": "B", "shows": "what is really seen, in your words"}, "s020": {"pick": "A", "also": ["C"]}, "s031": ""} ("shows" goes into the
record, else the title of the video; empty: nothing fits, use a page, a photo or a device).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import textwrap
import threading
import time
from pathlib import Path

os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE), str(HERE.parent)) if p not in sys.path]
import filler_check  # noqa: E402  (scripts/: the rule against anonymous stock people)
import sources  # noqa: E402

LET = "ABCDEFGHIJKLMNOPQRST"
CLIPS = ("yt", "stock", "archive", "nasa", "own")
TOPIC = re.compile(r"(?i)\b(story|history|documentary|explained|biography|rise and fall|downfall|what happened|why|how did)\b")      # finds people who tell it over slides
VAGUE = re.compile(r"(?i)\b(concept|idea|success|failure|innovation|emotion|feeling|metaphor|symboli\w*|representing|abstract|something|generic|related to)\b")
FLAG = {"overlay": "logo or text", "caption": "burnt-in text", "slide": "slide", "graphic": "graphic", "lowres": "low resolution", "soft": "blurry", "talking": "talks to the camera", "bars": "black bars", "maybe_caption": "text?", "maybe_watermark": "watermark?", "upright": "upright clip"}
MOST, LEAST = 6.0, 1.6                                                  # s: a longer shot gets a clip of 6 s (it wants a second one), a shorter one a clip with room at its ends


def read(f, default=None):
    try:
        return json.loads(Path(f).read_text(encoding="utf-8-sig"))
    except OSError:
        if default is None:
            sys.exit(f"{f} is missing")
        return default
    except ValueError as e:
        sys.exit(f"{f} is not valid JSON: {e}")


def write(f, v):
    f = Path(f)
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f"{f.name}.{os.getpid()}.tmp")
    tmp.write_text(v if isinstance(v, str) else json.dumps(v, indent=1, ensure_ascii=False), encoding="utf-8")
    for _ in range(20):
        try:
            return os.replace(tmp, f)
        except PermissionError:                                      # Windows refuses while somebody reads it
            time.sleep(.1)


def load(a):
    """-> (shots of the plan, {id: what to look for}, {id: {"id", "text", "start", "end"}}, channels to leave out)"""
    plan = read(a.plan)
    shots = plan["shots"] if isinstance(plan, dict) else plan
    top = plan.get("topic") or {} if isinstance(plan, dict) else {}
    beside = Path(a.plan).parent / "searches.json"
    more = read(a.needs) if a.needs else read(beside, {})
    more = more.get("shots", more) if isinstance(more, dict) else {str(x["id"]): x for x in more}
    clock = next((read(f) for f in ([a.timeline] if a.timeline else [Path(a.plan).parent / "timeline.json", Path(a.plan).parent.parent / "project" / "timeline.json"])
                  if Path(f).exists()), {})
    at = {str(x.get("id")): x for x in (clock.get("shots", []) if isinstance(clock, dict) else clock)}
    N, L, t = {}, {}, 0.0
    for s in shots:
        sid, n = str(s.get("id")), dict(s, **(more.get(str(s.get("id"))) or {}))
        c = at.get(sid) or {}
        text = str(n.get("line") or n.get("anchor") or "")
        start = float(c.get("start", t))
        dur = float(c.get("dur") or c.get("end", 0) - c.get("start", 0) or s.get("dur") or max(1.0, len(text.split()) / 2.7))
        t = start + dur
        L[sid] = {"id": sid, "text": text, "start": start, "end": start + min(MOST, max(LEAST, dur)), "long": dur}
        if sid not in more and not (str(s.get("type")) in ("footage", "broll", "clip", "video") or s.get("role") == "footage"):
            continue
        for k in ("queries", "query", "yt", "stock", "archive", "nasa", "must", "say", "not"):
            if isinstance(n.get(k), str):
                n[k] = [n[k]]
        q = n.get("queries") or n.get("query") or []
        n["generic"] = n.get("real") is False
        n["yt"] = list(n.get("yt") or ([] if n["generic"] else q))
        n["stock"] = list(n.get("stock") or (q if n["generic"] else []))
        n["show"] = str(n.get("show") or n.get("subject") or "")
        if not (n["yt"] or n["stock"] or n.get("archive") or n.get("nasa")) and isinstance(n.get("real"), dict) and not (n.get("still") or n.get("same_as")):
            r = n["real"]                                            # nobody wrote a search: one from the names of the line
            g = " ".join(str(x) for x in [*(r.get("entities") or [])[:2], r.get("event") or "", (n["show"] if " " in n["show"] else "")] if x).split()[:8]
            n["yt"], n["made"] = [" ".join(g)] if len(g) > 1 else [], True
        N[sid] = {k: v for k, v in n.items() if v not in (None, [], "")}
        N[sid].setdefault("show", text)
    return shots, N, L, [str(c) for c in top.get("exclude_channels") or []], [str(e) for e in top.get("entities") or []]


def wants(n):
    return not n.get("still") and not n.get("same_as") and any(n.get(k) for k in CLIPS)


def check(a, quiet=False):
    shots, N, L, exclude, names = load(a)
    bad, warn = [], []
    ctx = filler_check.sentences([(i, L[i]["text"]) for i in L])
    made = [i for i, n in N.items() if n.get("made")]
    for i, n in N.items():
        if n.get("still") or n.get("same_as"):
            continue
        k = sum(len(n.get(x) or []) for x in CLIPS)
        if not k:
            bad.append(f"{i}: no search. The line: {L[i]['text']}")
        elif k < 2 and not n.get("made"):
            warn.append(f"{i}: one search only, add its surroundings or its use (the shop, the advert, the news report, the person at work)")
        if VAGUE.search(n["show"]):
            warn.append(f"{i}: \"show\" is an idea, not something a camera can film: {n['show']}")
        if n.get("yt") and not n.get("must") and not n["generic"] and not n.get("made"):
            warn.append(f"{i}: no \"must\" (the name or object that proves it is the right picture)")
        for q in n.get("yt") or []:
            if TOPIC.search(q):
                warn.append(f"{i}: \"{q}\" finds other channels' slides, name what a camera filmed")
            if len(q.split()) > 9:
                warn.append(f"{i}: a search of {len(q.split())} words finds little: {q}")
        why = filler_check.judge(ctx[i], n["show"], stock=not n.get("yt"), names=names)
        if why:
            warn.append(f"{i}: filler ahead, {why}. The line: {L[i]['text']}")
    only = {x.strip() for x in (getattr(a, "only", None) or "").split(",") if x.strip()}
    if only:                                                          # a search for some shots: the others are not its business
        bad = [x for x in bad if x.split(":")[0] in only]
    if made:
        warn.append(f"{len(made)} shots have no search of their own, one was made from their names (weak, write 2 or 3): {', '.join(made[:30])}")
    for s in [f"FIX   {x}" for x in bad] + ([] if quiet else [f"LOOK  {x}" for x in warn]):
        print(s)
    print(f"{len(N)} footage shots, {sum(map(wants, N.values()))} with a search, {len({q.lower() for n in N.values() for q in n.get('yt') or []})} different YouTube searches")
    return bad, N, L, exclude


# ---------------------------------------------------------------- the free libraries
def libraries(out, N, L, got):
    """Mixkit + Coverr, archive.org and NASA through broll_search.py, with its own checks -> got: {shot: {file: what is known of it}}; they are
    looked at and cut like every other file"""
    def one(field, provs, height):
        plan = [{"id": i, "line": L[i]["text"], "queries": n[field], "subject": n["show"], "kind": "video", "real": False, "bw_ok": field != "stock", "loose_subject": True,
                 "people_ok": bool(n.get("people_ok") or n["generic"]), "dur": L[i]["end"] - L[i]["start"] + 2} for i, n in N.items() if n.get(field) and wants(n)]
        if not plan:
            return
        d = out / "find" / field
        write(d / "plan.json", plan)
        with open(d / "run.log", "w", encoding="utf-8") as log:
            subprocess.run([sys.executable, str(HERE / "broll_search.py"), str(d / "plan.json"), "--out", str(d), "--providers", provs, "--per-query", "2", "--workers", "2",
                            "--also-generic", "--min-height", height], stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        man = read(d / "manifest.json", {})
        for x in plan:
            for c in (man.get(x["id"]) or {}).get("candidates") or []:
                if (c.get("kind") or "video") == "video" and (d / c["file"]).exists():
                    got.setdefault(x["id"], {})[str(d / c["file"])] = {"title": c.get("title") or c.get("query"), "channel": f"{c.get('provider')} {c.get('author') or ''}".strip(), "page": c.get("page"),
                                                                       "licence": c.get("licence") or c.get("license"), "base": float(c.get("start") or 0), "lines": {x["id"]: 1.0}, "free": field == "stock"}
        print(f"  {field}: {sum(1 for x in plan if got.get(x['id']))} of {len(plan)} shots", flush=True)
    for field, provs, height in (("stock", "mixkit,coverr", "1080"), ("archive", "archive", "480"), ("nasa", "nasa", "480")):
        try:
            one(field, provs, height)
        except Exception as e:                                       # noqa: BLE001 (one library down never stops the others)
            print(f"  FAILED {field}: {type(e).__name__}: {str(e)[:120]}", flush=True)


# ---------------------------------------------------------------- the search, part by part
class Parts:
    """the film in parts; a part is cut and drawn as soon as its shots have their videos"""

    def __init__(self, out, N, L, cands, each, per, used, only):
        import moments
        self.ym, self.out, self.N, self.L, self.cands, self.per, self.used, self.only = moments, out, N, L, cands, per, used, only
        ids = [i for i in L if i in N and wants(N[i])]
        self.parts, self.done, self.t0, self.free, self.own = [ids[k:k + each] for k in range(0, len(ids), each)], {}, time.time(), {}, {}
        self.left = [i for i in L if i in N and not wants(N[i])]
        self.status(first=True)

    def status(self, first=False):
        rows = [f"# Clips: {len(self.done)} of {len(self.parts)} parts ready, {time.strftime('%H:%M:%S')}"]
        for k, p in enumerate(self.parts):
            rows.append(f"- part {k + 1}, {p[0]} to {p[-1]}: " + (self.done.get(k) or "not yet"))
        if self.left:
            rows.append("- not searched (a still, the picture before, or no search written): " + ", ".join(self.left))
        write(self.out / "STATUS.md", "\n".join(rows) + "\n")

    def tick(self, lack, late):
        """called while the downloads run: at most one part a time"""
        for k, p in enumerate(self.parts):
            if k not in self.done and not set(lack(1 if late else 2)) & set(p):
                files = self.files(p)
                if files:
                    self.work(k, files=files)
                    return

    def files(self, p):
        src = read(self.out / "given" / "sources.json", {})
        return {n for n, m in src.items() if set(m.get("lines") or {}) & set(p) and (self.out / "given" / n).exists()}

    def work(self, k, files=None, found=None, vids=None, net=None, some=None):
        """moments -> clean takes -> candidates -> the sheet of one part. some: only these shots of it are searched again"""
        ym, p, t = self.ym, self.parts[k], time.time()
        need = {i: self.N[i] for i in some or p}
        vs = dict(self.own, **(vids or {}))
        if files is None or files:
            vs.update(ym.own_files(self.out / "given", self.out, given=True, only=files) if (self.out / "given").is_dir() else {})
        old = [(c["source"], c["from"] + float(c.get("len") or 0) / 2) for i in p for c in self.cands.get(i) or [] if c.get("from") is not None]
        for i in need:
            for file, m in list(self.free.get(i, {}).items()):
                for v in ym.own_files(Path(file).parent, self.out, only={Path(file).name}).values():
                    v.meta.update(m)
                    vs[v.key] = v
        need = {i: dict(n, own=True) if self.own or self.free.get(i) else n for i, n in need.items()}
        mo = ym.moments(need, self.L, found or {}, vs, self.per, avoid=old) if vs else {}
        new = ym.fetch(self.out, self.L, need, mo, vs, net) if any(mo.values()) else {}
        for i in need:
            prev = self.cands.get(i) or []
            fresh = [dict(c, flags=c["flags"] + ["free stock"] * bool(vs[c["source"]].meta.get("free"))) for c in new.get(i, [])
                     if not any(x["source"] == c["source"] and abs(float(x.get("from") or 0) - c["from"]) < 2 for x in prev)]      # the same seconds, offered before
            known = {c["source"] for c in prev}
            hard = lambda c: sum(1 for f in c["flags"] if str(f).split()[0] in ("overlay", "caption", "slide", "graphic", "talking", "lowres", "soft", "dark", "another", "still", "upright"))      # noqa: E731
            fresh.sort(key=lambda c: 3 * (c["source"] in known) + .8 * hard(c) - (c.get("score") or 0) + 1.5 * (c["kind"] == "video" and float(c.get("len") or 99) < .6 * (self.L[i]["end"] - self.L[i]["start"])))
            best = fresh[:5 if not prev else 3]
            if (lib := next((c for c in fresh if "free stock" in c["flags"]), None)) and lib not in best:
                best = best[:-1] + [lib]                              # one clip of the free libraries stays in the choice
            self.cands[i] = (prev + best)[:len(LET)]
        self.mark()
        write(self.out / "candidates.json", self.cands)
        f = sheet(self.out, [self.L[i] for i in p], self.N, self.cands, self.out / "review" / (f"part_{k + 1:02d}.jpg" if not self.only else f"again_{p[0]}.jpg"))
        have = [i for i in p if any(c["kind"] == "video" for c in self.cands.get(i) or [])]
        self.done[k] = f"{f.name}, {len(have)} of {len(p)} shots with clips" + (f", nothing for {', '.join(i for i in p if i not in have)}" if len(have) < len(p) else "") + \
                       f" (minute {(time.time() - self.t0) / 60:.1f})"
        print(f"PART {k + 1} ready: {f}  {self.done[k]}, {time.time() - t:.0f} s of work", flush=True)
        self.status()

    def mark(self):
        """a picture that is in the film already, or that two shots are offered: named on the sheet"""
        seen = {}
        for i in self.L:
            for c in self.cands.get(i) or []:
                key, at, n = sources.from_value(c.get("page")), float(c.get("at") or 0), float(c.get("len") or 0)
                hit = [u["id"] for u in self.used if u["key"] == key and u["id"] != i and (u["t0"] is None or u["t0"] < at + n and at < (u["t1"] or u["t0"]))]
                also = [x for x, a0, a1 in seen.get(key, []) if x != i and a0 < at + n and at < a1]
                c["flags"] = [f for f in c["flags"] if not str(f).startswith(("already used", "also offered"))] + \
                    ([f"already used: {', '.join(dict.fromkeys(hit))}"] if hit else []) + ([f"also offered: {', '.join(dict.fromkeys(also))}"] if also else [])
                if n and key:
                    seen.setdefault(key, []).append((i, at, at + n))


def find(a):
    import priority
    priority.apply()
    out = Path(a.out)
    bad, N, L, exclude = check(a, quiet=True)
    only = {x.strip() for x in a.only.split(",")} if a.only else None
    N = {i: n for i, n in N.items() if only is None or i in only}
    if not any(map(wants, N.values())):
        sys.exit("nothing to search: write \"queries\" for the footage shots first (source.py clips check)")
    import moments as ym
    import yt_fast
    for i, n in N.items():
        n["era"] = ym.era_of(n, L[i]) if n.get("when") else None      # a year in the line is often the year of the story, not of the picture: only a written "when" refuses a clip
    cands = read(out / "candidates.json", {})
    if only is None:
        cands = {i: c for i, c in cands.items() if i not in N} if a.again else cands
    shown = {i: {m[1] for c in v if (m := re.search(r"[?&]v=([\w-]{11})", str(c.get("page"))))} for i, v in cands.items()}
    many = sum(map(wants, N.values()))                               # a whole film: fewer frames looked at per video, one moment less per shot, or the processor is what everybody waits for
    ym.FRAMES = max(12, min(ym.FRAMES, 1200 // many))
    P = Parts(out, N, L, cands, a.part, a.per or (4 if many <= 30 else 3), sources.uses(Path(a.plan).resolve().parent.parent), only)
    print(f"{len(P.parts)} parts; what is ready: {out / 'STATUS.md'}", flush=True)
    lib = threading.Thread(target=libraries, args=(out, N, L, P.free), daemon=True)
    lib.start()
    for folder in a.own or []:
        P.own.update(ym.own_files(folder, out))
    clip = {i: n for i, n in N.items() if wants(n)}
    rest, late = {i: n for i, n in clip.items() if n.get("yt")}, []
    (out / "given").mkdir(parents=True, exist_ok=True)
    api = None
    if rest and a.youtube in (None, "algrow"):
        import algrow_api as aa
        api = aa.Algrow()
        if not api.dead:
            b0 = api.used()
            rest, late = aa.gather(out, clip, L, api, exclude, a.videos, a.minutes, shown, tick=P.tick)
            print(f"  {api.used() - b0} downloads used", flush=True)
        if api.dead and api.why != "no ALGROW_API_KEY":
            print(f"  ALGROW STOPPED: {api.why[:160]}", flush=True)
    found, vids, net = {}, {}, None
    if rest and a.youtube in (None, "direct") and (api is None or api.dead):
        try:
            net = ym.Net(a.workers)
        except SystemExit as e:                                       # BROLL_NO_DIRECT and no proxy: said, and the free libraries go on
            print(f"  YOUTUBE SKIPPED: {e}", flush=True)
        if net and net.dead:
            print(f"  YOUTUBE SKIPPED: {net.why}", flush=True)
        elif net:
            found = ym.search(out, rest, net, exclude)
            todo = ym.choose(found, a.videos or min(yt_budget(yt_fast), 2 * len(rest) + 4))
            for k, p in enumerate(P.parts):
                if k in P.done:
                    continue
                vids.update(ym.study(out, found, [v for v in todo if v not in vids and any(v in found.get(i, {}) for i in p)], net))
                P.work(k, found=found, vids=vids, net=net)
    if lib.is_alive():
        lib.join(60 * (a.minutes or 6))
    for k, p in enumerate(P.parts):
        if k not in P.done:
            src, lone = read(out / "given" / "sources.json", {}), lambda f: f.name.split("__")[0] in p or f.name.split("__")[0] not in L      # fetched by hand: for its shot, or for all
            P.work(k, files=P.files(p) | {f.name for f in (out / "given").glob("*.mp4") if f.name not in src and lone(f)}, found=found, vids=vids, net=net)
        elif bare := [i for i in p if not any(c["kind"] == "video" for c in cands.get(i) or []) and P.files([i])]:
            P.work(k, files=P.files(bare), some=bare)                 # what came for them after their part was drawn
        elif more := [i for i in p if P.free.get(i) and not any("free stock" in c["flags"] or "archive" in str(c.get("page")) or "nasa" in str(c.get("page")) for c in cands.get(i) or [])]:
            P.work(k, files=set(), some=more)                                    # what the free libraries brought since
    empty = [i for p in P.parts for i in p if not any(c["kind"] == "video" for c in cands.get(i) or [])]
    print(f"{sum(len(c) for i, c in cands.items() if i in N)} candidates for {len(clip) - len(empty)} of {len(clip)} shots in {(time.time() - P.t0) / 60:.1f} min")
    if empty:
        print(f"no clip yet: {', '.join(empty)}. Other searches (the shop, the advert, the news report), then: source.py clips find {a.plan} --out {a.out} --only {','.join(empty)}")
    print(f"next: look at {out / 'review'}/*.jpg, write verdicts.json, then source.py clips take {a.plan} --out {a.out} verdicts.json --to project/assets")


def yt_budget(yt_fast):
    """videos looked into over the own connection: few, so that it is not refused"""
    return 40


# ---------------------------------------------------------------- the sheet
def font(sz, bold=False):
    from PIL import ImageFont
    for f in (("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "Arial.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(f, sz)
        except OSError:
            pass
    return ImageFont.load_default(sz)


def grabs(f, times):
    """frames of a clip in one pass"""
    import cv2
    from PIL import Image
    v, got = cv2.VideoCapture(str(f), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2]), []
    try:
        fps, n = v.get(cv2.CAP_PROP_FPS) or 25, int(v.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        at = 0
        for t in sorted(min(max(0, round(x * fps)), max(0, n - 2)) for x in times):
            while at < t and v.grab():
                at += 1
            ok, im = v.read()
            at += 1
            got.append(Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)) if ok else None)
    finally:
        v.release()
    return got


def sheet(out, lines, needs, cands, dest, width=1900):
    """one picture for one part of the film: a row per shot with its words and what it must show, then up to 5 candidates, each with its
    first, middle and last frame (a clip that drifts is seen), and the flags in red"""
    from PIL import Image, ImageDraw
    cw = (width - 10) // 5
    big, small = (cw - 8, (cw - 8) * 9 // 16), ((cw - 10) // 2, (cw - 10) // 2 * 9 // 16)
    blocks = []

    def fit(im, w, h):
        bg = Image.new("RGB", (w, h), "black")
        if im is not None:
            k = min(w / im.width, h / im.height)
            im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))))
            bg.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
        return bg

    def cut(g, s, f, w):
        s = " ".join(str(s).split())
        while s and g.textlength(s, font=f) > w:
            s = s[:-2]
        return s
    for x in lines:
        n, cs = needs.get(x["id"]) or {}, (cands.get(x["id"]) or [])[-5:]
        first = len(cands.get(x["id"]) or []) - len(cs)
        row = big[1] // 2 + small[1] // 2 + 76 if cs else 6
        head = [(f"{x['id']}  {int(x['start'] // 60)}:{x['start'] % 60:04.1f}  {x['long']:.1f} s   “{x['text']}”", font(23, True), "#111"),
                ("must show: " + str(n.get("show") or "") + (f"   NOT: {', '.join(n['not'])}" if n.get("not") else "") + ("" if cs else "   -> NOTHING FOUND"), font(19), "#0a4fa0" if cs else "#c00000")]
        im = Image.new("RGB", (width, 62 + row), "white")
        g = ImageDraw.Draw(im)
        g.rectangle([0, 0, width, 3], fill="#222")
        for k, (s, f, c) in enumerate(head):
            g.text((8, 8 + 27 * k), cut(g, s, f, width - 16), font=f, fill=c)
        for j, c in enumerate(cs):
            x0, y0 = 6 + j * cw, 64
            try:
                d = float(c.get("len") or 3)
                fr = grabs(out / c["file"], (.06, d / 2, max(.1, d - .15))) if c["kind"] == "video" else [Image.open(out / c["file"]).convert("RGB")]
            except (OSError, ValueError):
                fr = []
            fr = (fr + [None] * 3)[:3]
            mid = (small[0], small[1])                               # three frames: two on top, one below with the words beside it
            im.paste(fit(fr[0], *mid), (x0, y0))
            im.paste(fit(fr[2], *mid), (x0 + mid[0] + 2, y0))
            im.paste(fit(fr[1], *mid), (x0, y0 + mid[1] + 2))
            g.rectangle([x0, y0, x0 + 30, y0 + 30], fill="#ffd400")
            g.text((x0 + 7, y0 + 1), LET[first + j], font=font(24, True), fill="black")
            tx, ty, w = x0 + mid[0] + 6, y0 + mid[1] + 4, cw - mid[0] - 14
            bad = [FLAG.get(str(f), str(f)) for f in c["flags"]]
            words = [(s, "#222", True) for s in textwrap.wrap(str(c.get("title") or ""), 24)[:2]] + [(str(c.get("author") or c.get("source") or ""), "#555", False), (f"{float(c.get('len') or 0):.1f} s", "#555", False)]
            for s, col, b in words:
                g.text((tx, ty), cut(g, s, font(14, b), w), font=font(14, b), fill=col)
                ty += 17
            for s in textwrap.wrap("; ".join(bad), 25)[:3]:
                g.text((tx, ty), cut(g, s, font(14, True), w), font=font(14, True), fill="#c00000")
                ty += 17
        blocks.append(im.crop((0, 0, width, 62 + (2 * small[1] + 10 if cs else 6))))
    im = Image.new("RGB", (width, sum(b.height for b in blocks)), "white")
    y = 0
    for b in blocks:
        im.paste(b, (0, y))
        y += b.height
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, quality=86)
    return dest


# ---------------------------------------------------------------- the chosen ones
def take(a):
    out, to = Path(a.out), Path(a.to)
    _, N, L, _, _ = load(a)
    cands, V = read(out / "candidates.json"), read(a.verdicts)
    to.mkdir(parents=True, exist_ok=True)
    rows, none, jobs = [], [], []
    for i, v in V.items():
        v = v if isinstance(v, dict) else {"pick": v}
        letters = re.findall(r"[A-T]", str(v.get("pick") or "")) + [x for x in v.get("also") or []]
        if not letters:
            none.append(i)
        for k, x in enumerate(letters):
            c = (cands.get(i) or [])[LET.index(x):][:1]
            if not c:
                print(f"{i}: there is no {x}")
                continue
            jobs.append((i, c[0], v.get("shows") if not k else None, to / f"{i}{'' if not k else '_' + chr(97 + k)}.mp4"))
    size = a.size.replace("x", ":")
    for i, c, shows, f in jobs:
        src, ss = (Path(c["raw"]), float(c["raw_at"])) if c.get("raw_at") is not None and Path(str(c.get("raw"))).exists() else (out / c["file"], 0.0)
        n = float(c.get("len") or 0)
        p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-threads", "2", "-ss", f"{ss:.3f}", *(["-t", f"{n:.3f}"] if n else []), "-i", str(src), "-an", "-vf",
                            f"scale={size}:force_original_aspect_ratio=increase,crop={size},fps=30,setsar=1", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-g", "15",
                            "-pix_fmt", "yuv420p", "-threads", "2", str(f)], capture_output=True, text=True)
        if p.returncode:
            print(f"{i}: not cut, {p.stderr.strip()[-120:]}")
            continue
        page, at = re.sub(r"&t=\d+s$", "", str(c.get("page") or "")), float(c.get("at") or 0)
        rows.append(f"- {i}: real | {page} {at:.1f}-{at + n:.1f} s | {shows or c.get('title')} ({f.name}; {c.get('author') or c.get('source')}; {c.get('licence')})")
    write(out / "ASSETS_rows.md", "\n".join(rows) + "\n")
    print(f"{len(rows)} clips in {to}; their lines for ASSETS.md: {out / 'ASSETS_rows.md'}" + (f"; nothing chosen for {', '.join(none)}: a page, a photo or a device" if none else ""))


def main():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    for c in ("check", "find", "take"):
        s = sp.add_parser(c)
        s.add_argument("plan")
        s.add_argument("--needs", help="searches per shot, in a file of their own")
        s.add_argument("--timeline", help="default: timeline.json beside the plan, or project/timeline.json")
        if c != "check":
            s.add_argument("--out", default="clips")
        if c == "take":
            s.add_argument("verdicts")
            s.add_argument("--to", default="project/assets")
            s.add_argument("--size", default="1920x1080")
        if c == "find":
            s.add_argument("--only", help="shot ids: ADD candidates to these shots")
            s.add_argument("--again", action="store_true", help="forget the candidates and start over")
            s.add_argument("--own", action="append", help="a folder of files on this disk (the library, the user's clips), searched as well")
            s.add_argument("--part", type=int, default=9, help="shots per part and sheet")
            s.add_argument("--per", type=int, default=0, help="moments per shot (default 4, or 3 for more than 30 shots)")
            s.add_argument("--videos", type=int, default=0, help="YouTube videos to fetch (default: two per shot)")
            s.add_argument("--minutes", type=float, default=0, help="how long to wait for the downloads (default 4 to 12, by the number of shots)")
            s.add_argument("--workers", type=int, default=4, help="connections used at once (only with your own proxies)")
            s.add_argument("--youtube", choices=("algrow", "direct", "no"), help="default: Algrow when there is a key, else the ways of source.py yt; no: free libraries and files on disk only")
    a = ap.parse_args()
    if a.cmd == "check":
        sys.exit(1 if check(a)[0] else 0)
    {"find": find, "take": take}[a.cmd](a)


if __name__ == "__main__":
    main()
