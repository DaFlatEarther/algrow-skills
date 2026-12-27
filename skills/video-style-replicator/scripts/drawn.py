"""drawn.py - everything a channel MADE IN CODE needs besides the picture itself: it measures theirs, prepares, compares, checks and joins. The picture comes from the tool the job uses
(`run.py mode`: toon, toon3d, cel, blox, or a small one of the kit's own; lib/engines.py). First references/code-made-channels.md.

  what is theirs made of?
  drawn.py measure --reap reap | FILE ...      made in code, and with which technique? `channel start` does it by itself -> reap/drawn.json, reap/drawn.jpg. It proposes, you look
  drawn.py study  VIDEO@1:12,2:40 PICTURE ... [--out DIR]    line, colours, shadow, light in numbers, and crops at full size -> study.jpg, STUDY.json
  drawn.py study  VIDEO --motion 1:10-1:40     new drawings a second, camera, length of a shot
  drawn.py cuts FILM [--fixed .02,.02,.24,.2] [--out DIR]    its shots a minute: other counters take each new pose for a cut (lib/drawn_cuts.py)
  the kit
  drawn.py init   STYLE [--reap reap]          style/toon (a neutral look.json, cast/, sets/, shots/) and the builders' page. What is there stays
  drawn.py beside STYLE --theirs A,B,C,D --ours a,b,c,d      our stills beside theirs, and the test for a stranger -> style/match/
  drawn.py demo   STYLE [ID,ID]                toon/shots/<name>.js -> pack/compositions/<name>.html, one page with everything in it, for `compare.py prove`
  the film (FILM = the job's folder)
  drawn.py plan   FILM                         build/plan.json: an idea for every sentence, jokes, places, what comes back -> build/PLAN_CHECK.md
  drawn.py start  FILM                         project/ from the kit: look, fonts, cast, sets, the seconds of every shot and word
  drawn.py check  FILM [--every .25]           the check of the tool, and what the drawing itself noted -> project/check/CHECK.json
  drawn.py join   FILM --audio build/mix.wav   project/render/film.mp4 + sound -> out/final.mp4
  drawn.py motion FILM                         the finished film: dead stretches, flashes, empty pictures -> review/motion/, and review/REVIEW.md for the reviewer
"""
import argparse
import base64
import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "lib"))
import drawn_look  # noqa: E402
import drawn_mode as D  # noqa: E402
import engines  # noqa: E402
try:
    import priority  # noqa: E402  (shared level, hidden windows)
    priority.apply()
except Exception:                                                # noqa: BLE001
    pass


def files():
    """the scripts of the engine, in the order toon.py loads them"""
    m = re.search(r'\(("ink\.js"[^)]*)\)', D.text(HERE / "toon.py"))
    return re.findall(r'"([\w.]+)"', m[1]) if m else ["ink.js", "stage.js", "actor.js", "film.js"]


# the little that stands between the engine and the shots: a shot says who it is, the clock says when it is
CLOCK = """/* made by drawn.py: when each shot and each word is. Not by hand */
(function (g) {
  const T = g.TOON; g.TIMES = @TIMES@; g.WORDS = @WORDS@;
  const was = T.shot; T.book = []; T.shot = s => { T.book.push(s); return was ? was(s) : s; };
  // the shots with their seconds: from the timeline, else one after the other with their own `dur`
  T.timed = () => { let end = 0; return T.book.map(s => { const q = g.TIMES[s.id], t0 = q ? q[0] : end, t1 = q ? q[1] : end + (s.dur || 4); end = t1; return Object.assign({}, s, { t0, t1 }); }).sort((a, b) => a.t0 - b.t0); };
  // the second, inside the shot, at which a word is said: T.word('s03', 'plague') or the 2nd one: T.word('s03', 'plague', 2)
  T.word = (id, w, n = 1) => { const q = g.TIMES[id] || [0, 1e9], c = x => String(x).toLowerCase().replace(/[^a-z0-9]/g, ''), hit = g.WORDS.filter(x => x[1] >= q[0] - .3 && x[1] < q[1] && c(x[0]) === c(w))[n - 1]; if (!hit) { (T.notes = T.notes || []).push(`error ${id} ${q[0]} s: the word "${w}" is not said in this shot`); return 0; } return hit[1] - q[0]; };
})(window);
"""
FILM_JS = "// the film: the shots of shots/*.js at their seconds. over(S, t) = the layer that stays on the screen (a number sign)\nTOON.film({ look: TOON.look, shots: TOON.timed(), over: window.OVER });\n"


def say(x):
    print(x, flush=True)


def job(folder):
    """the paths of a film job, or of a bare folder with project/, build/, out/, review/"""
    d = Path(folder).resolve()
    q = (D.jload(d / "RUN.json") or {}).get("paths") or {}
    return {k: d / q.get(k, v) for k, v in dict(style="style", build="build", project="project", final="out/final.mp4", review="review", reap="reap").items()} | {"dir": d}


def write(p, t):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    if not Path(p).exists() or D.text(p) != t:
        Path(p).write_text(t, encoding="utf-8", newline="\n")


def clock_js(times=None, words=None, own=False):
    """own: the tool has its seconds from times.json already, this file only adds the words"""
    return CLOCK.replace("@TIMES@", "g.TIMES || {}" if own else json.dumps(times or {})).replace("@WORDS@", json.dumps(words or []))


def words_of(build):
    j = D.jload(build / "words.json") or D.jload(build / "transcript.json") or []
    return [[str(w.get("word") or w.get("w") or "").strip(), round(float(w.get("start", w.get("s", 0))), 3), round(float(w.get("end", w.get("e", 0))), 3)] for w in (j.get("words") if isinstance(j, dict) else j) or [] if isinstance(w, dict)]


# ------------------------------------------------------------------------------------------------------------- the kit
def init(a):
    new = D.starter(Path(a.style), a.reap)
    toon, e = Path(a.style) / "toon", D.tool(a.style)
    if e["clock"] == "film.js" and not (toon / "shots" / "00_times.js").exists():
        write(toon / "shots" / "00_times.js", clock_js())
        write(toon / "film.js", FILM_JS)
        new.append("toon/film.js")
    say(f"{toon}: {', '.join(new) if new else 'nothing new'}. It has no people, no places and a grey look: this tool ({D.technique(a.style)}: {e['name']}) has no style. Next: `drawn.py study` on the channel's pictures, "
        "what it says goes into toon/look.json (with \"hero\": \"#rrggbb\", another colour than its hero, and \"measured\": the pictures it comes from), then one still beside theirs, then the cast, then one demo for each entry of the list")


def engine_text():
    eng = D.engine()
    gone = [f for f in ("ink.js", "stage.js", "film.js") if not (eng / f).exists()]
    if gone:
        sys.exit(f"{eng} lacks {', '.join(gone)}")
    return [(eng / f).read_text(encoding="utf-8") for f in files() if (eng / f).exists()]


def tool_files(name):
    """the code of a tool, so that a demo is filmed again when the tool itself changed"""
    root = engines.assets(name)
    return [f for k in (("src",) if name == "toon3d" else ("src", "pen", "people", "fx")) for f in sorted((root / k).glob("*.js"))] if root else []


def demo_page_3d(style, name):
    """the page of a demo that another tool than toon.py films (a 3D scene needs its bundle and a graphics card): it shows that film and changes when any of its sources changes"""
    toon, e = Path(style) / "toon", D.technique(style)
    shot = toon / "shots" / f"{name}.js"
    if not shot.exists():
        return f"no {shot.relative_to(style).as_posix()}: SHOTS.push({{ id: '{name}', set, time, cam, dur: 6, draw(S, t, u) {{ ... }} }})"
    code = shot.read_text(encoding="utf-8")
    if not D.jload(toon / "look.json"):
        return "toon/look.json is missing or no valid JSON"
    if name not in D.shot_ids_in(code):
        return f"{shot.name} has no SHOTS.push with id '{name}'"
    durs = [float(x) for x in re.findall(r"\bdur\s*:\s*(\d+(?:\.\d+)?)", code)]
    sec, h = durs[0] if durs else 6.0, hashlib.sha1()
    for f in [*(toon / x for x in ("look.json", "film.json", *(engines.OWN if e == "own" else ()))), *(f for k in ("cast", "people", "sets") for f in sorted((toon / k).glob("*.js"))), *tool_files(e), shot]:
        h.update(f.read_bytes() if f.is_file() else b"")
    i = next((d["id"] for d in (D.jload(Path(style) / "style.json") or {}).get("devices", []) if d.get("name") == name), name)
    return f"""<template id="{name}-template">
<div id="{name}-film" data-composition-id="{name}" data-width="1920" data-height="1080" data-duration="{sec:.8f}" style="position:absolute;inset:0;overflow:hidden;background:#000">
<div class="sc"><video data-part="drawing" muted src="../../proof/{i}/ours/clip.mp4" width="1920" height="1080" style="position:absolute;left:0;top:0"></video></div>
</div>
<script>/* made by drawn.py demo, filmed by {engines.E[e]["script"]} from toon/ (sources {h.hexdigest()}): change those files, not this page */
window.__timelines = window.__timelines || {{}};
window.__timelines["{name}"] = gsap.timeline({{ paused: true }}).to({{}}, {{ duration: {sec:.8f} }}, 0);
</script>
</template>
"""


def demo_page(style, name, only=None):
    """one page that carries the engine, the look, the cast, the sets and ONE demo: it changes when any of them changes, so the proof is always of the kit as it is"""
    if D.technique(style) != "toon":
        return demo_page_3d(style, name)
    toon = Path(style) / "toon"
    shot = toon / "shots" / f"{name}.js"
    if not shot.exists():
        return f"no {shot.relative_to(style).as_posix()}: TOON.shot({{ id: '{name}', dur: 6, draw(S, t, u) {{ ... }} }})"
    look, code = D.jload(toon / "look.json"), shot.read_text(encoding="utf-8")
    if not look:
        return "toon/look.json is missing or no valid JSON"
    if name not in D.shot_ids_in(code):
        return f"{shot.name} has no TOON.shot with id '{name}'"
    durs = [float(x) for x in re.findall(r"\bdur\s*:\s*(\d+(?:\.\d+)?)", code)]
    sec, fps, W, H = durs[0] if durs else 6.0, look.get("fps", 24), *(look.get("size") or [1920, 1080])
    used = [n for n in look.get("fontFiles", {})]
    fonts = "".join(f"document.fonts.add(new FontFace({json.dumps(n)}, Uint8Array.from(atob('{base64.b64encode(f.read_bytes()).decode()}'), c => c.charCodeAt(0))));" for n in used
                    for f in [next((q for q in (toon / "fonts" / look["fontFiles"][n], D.engine() / "fonts" / look["fontFiles"][n]) if q.exists()), None)] if f)
    js = [*engine_text(), clock_js(), *(f.read_text(encoding="utf-8") for k in ("cast", "sets") for f in sorted((toon / k).glob("*.js"))), code,
          f"TOON.film({{ look: TOON.look, shots: TOON.timed().filter(s => s.id === '{name}').map(s => Object.assign({{}}, s, {{ t1: s.t1 - s.t0, t0: 0 }})), over: window.OVER, canvas }});"]
    body = "\n".join(js).replace("</script", "<\\/script")
    n = max(1, round(sec * 30))
    return f"""<template id="{name}-template">
<div id="{name}-canvas" data-composition-id="{name}" data-width="{W}" data-height="{H}" data-duration="{sec:.8f}" style="position:absolute;inset:0;overflow:hidden;background:#000">
<div class="sc"><canvas data-part="drawing" width="{W}" height="{H}" style="position:absolute;left:0;top:0"></canvas></div>
</div>
<script>/* made by drawn.py demo from toon/: change those files, not this page */
(function () {{
  const canvas = document.querySelector('[data-composition-id="{name}"] canvas[data-part="drawing"]');
  {fonts}
  const box = {{ TOON: {{ look: {json.dumps(look)} }}, ERR: [] }};
  (function (window) {{ const TOON = window.TOON;
{body}
  }})(box);
  const at = t => box.draw(Math.floor(t * {fps} + 1e-4) / {fps});
  at(0);
  const play = {{ at: 0, get frame() {{ return this.at; }}, set frame(n) {{ this.at = n; at(n / 30); }} }};
  const tl = gsap.timeline({{ paused: true }});
  tl.to(play, {{ frame: {n}, duration: {sec:.8f}, ease: "none" }}, 0);
  window.__timelines = window.__timelines || {{}};
  window.__timelines["{name}"] = tl;
}})();
</script>
</template>
"""


def prove_sha(f):
    return hashlib.sha1(Path(f).read_bytes()).hexdigest()


def film_demo(style, i, name):
    """the demo filmed by toon.py, ten times as fast as the camera of the kit, and put where compare.py prove looks for the clip: it then only compares"""
    import film_look
    import prove
    look = style / "look.json"
    e = prove.Effect(style, i, film_look.stamp(film_look.read(look) if look.is_file() else {}), style.parent / "reap")
    try:
        e.find_page()
        e.find_moment()
    except LookupError as x:                                     # no moment on disk yet: prove will say it
        return str(x)
    e.open()
    if e.filmed():
        return ""
    toon, sec = style / "toon", e.n / e.fps
    with tempfile.TemporaryDirectory(prefix="vsr_toon_", ignore_cleanup_errors=True) as tmp:
        t = Path(tmp)
        for k in ("cast", "sets", "fonts", "people", "tex"):
            if (toon / k).is_dir():
                shutil.copytree(toon / k, t / k)
        (t / "shots").mkdir()
        shutil.copy2(toon / "shots" / f"{name}.js", t / "shots")
        for f in sorted((toon / "shots").glob("[A-Z]_*.js")):    # what all shots of a kit share
            shutil.copy2(f, t / "shots")
        k = D.technique(style)
        if k == "toon":
            write(t / "shots" / "00_times.js", clock_js())
            write(t / "film.js", f"TOON.film({{ look: TOON.look, shots: TOON.timed().filter(s => s.id === '{name}').map(s => Object.assign({{}}, s, {{ t1: s.t1 - s.t0, t0: 0 }})), over: window.OVER }});\n")
        else:
            write(t / "film.json", D.text(toon / "film.json") or '{"people": [], "sets": []}')
        for n in engines.OWN if k == "own" else ():
            if (toon / n).is_file():
                shutil.copy2(toon / n, t / n)
        if k in ("cel", "blox", "own"):
            D.dump(t / "times.json", {name: [0.0, round(sec, 5)]})
        D.dump(t / "look.json", dict(D.jload(toon / "look.json"), fps=e.fps))
        more = [] if engines.E[k]["shots"] else ["--parts", "1", "--at-once", "1", "--dur", f"{sec:.5f}", "--crf", "14"]
        r = subprocess.run([sys.executable, str(toon_py(style)), "render", str(t), *more], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=600)
        got = t / "render" / "film.mp4"
        if r.returncode or not got.exists():
            return " ".join((r.stdout + r.stderr).split())[-400:]
        n = frames(got)[0]
        if n != e.n:                                             # a tool with a clock of its own (30 a second) beside a film of 24 or 25: the same seconds, the nearest pictures
            again = t / "render" / "again.mp4"
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(got), "-vf", f"fps={e.fps:g}:round=near,tpad=stop=3:stop_mode=clone", "-frames:v", str(e.n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", "-an", str(again)], stdin=subprocess.DEVNULL)
            if not again.exists() or frames(again)[0] != e.n or abs(n / e.n - 1) > .35:
                return f"{n} pictures instead of {e.n}"
            got = again
        e.clip.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(got, e.clip)
    D.dump(e.record, dict(project=e.pack.as_posix(), scene=dict(id=name, rel=f"compositions/{name}.html", width=1920, height=1080, duration=e.n / e.fps), scene_sha1=prove_sha(e.file), dur_s=e.n / e.fps, fps=e.fps, frames=e.n,
                          clip=e.clip.as_posix(), did_not_load=[], warnings=[], no_font_file=[], made_of=e.film_key, by="drawn.py demo"))
    return ""


def demo(a):
    style = Path(a.style).resolve()
    st = D.jload(style / "style.json") or {}
    want = {x for q in a.ids or [] for x in re.split(r"[ ,]+", q) if x}
    rows = [(d["id"], d["name"]) for d in st.get("devices", []) if d.get("name") and (not want or d["id"] in want or d["name"] in want)]
    if not rows:
        sys.exit("no such entry in style.json (analyze.py pack init makes it from the list)")
    bad, made = [], []
    for i, name in rows:
        t = demo_page(style, name)
        if not t.startswith("<template"):
            bad.append(f"{i} {name}: {t}")
            continue
        write(style / "pack" / "compositions" / f"{name}.html", t)
        made.append(i)
    for i, name in rows if not a.no_film else []:
        if i in made:
            t0 = time.time()
            why = film_demo(style, i, name)
            if why:
                bad.append(f"{i} {name}: not filmed: {why}")
                made.remove(i)
            else:
                say(f"{i}: filmed, {time.time() - t0:.0f} s")
    say(f"ready: {', '.join(made) or 'none'}. Now: compare.py prove {style.as_posix()} --only {','.join(made)}")
    for x in bad:
        say(f"  - {x}")
    if bad and (want or not made):
        sys.exit(1)


# ------------------------------------------------------------------------------------------------------------- the film
def plan(a):
    J = job(a.film)
    p = D.jload(J["build"] / "plan.json")
    if p is None:
        sys.exit(f"{J['build'] / 'plan.json'} is missing or no valid JSON")
    stop, look = D.check_plan(p, D.jload(J["build"] / "timeline.json"), J["style"])
    write(J["build"] / "PLAN_CHECK.md", "# The plan before anything is drawn\n\n" + "\n".join([f"- STOP {x}" for x in stop] + [f"- look {x}" for x in look] or ["Nothing to say."]) + "\n")
    for x in stop:
        say(f"STOP {x}")
    for x in look:
        say(f"look {x}")
    say("the plan holds" if not stop else f"{len(stop)} to repair")
    sys.exit(1 if stop else 0)


def start(a):
    """project/ from the kit. What somebody changed here stays; the seconds are always written anew"""
    J = job(a.film)
    P, src, new = J["project"], J["style"] / "toon", []
    if not (src / "look.json").exists():
        sys.exit(f"{src} has no look.json: this kit is not a drawn one")
    if (src / "look.json").exists() and (D.jload(src / "look.json") or {}).get("measured") is False:
        sys.exit(f"{src / 'look.json'} is still the neutral look of the tool: measure the channel first (references/code-made-channels.md, 2 to 6). Nobody's film is grey")
    name, e = D.technique(J["style"]), D.tool(J["style"])
    for k in ("cast", "sets", "shots", "fonts", *(k for k in ("people", "tex") if (src / k).is_dir())):
        (P / k).mkdir(parents=True, exist_ok=True)
        for f in sorted((src / k).glob("*") if k != "shots" else (src / k).glob("[A-Z]_*.js")):                    # A_common.js: what all shots share
            if f.is_file() and not (P / k / f.name).exists():
                shutil.copy2(f, P / k / f.name)
                new.append(f"{k}/{f.name}")
    own_clock = e["clock"] == "times.json"
    for n, t in (("look.json", D.text(src / "look.json")), ("film.json", D.text(src / "film.json") or '{"people": [], "sets": []}\n') if own_clock else ("film.js", FILM_JS), *((n, D.text(src / n)) for n in engines.OWN if name == "own")):
        if t and not (P / n).exists():
            write(P / n, t)
            new.append(n)
    tl = D.jload(J["build"] / "timeline.json") or {}
    times = {s["id"]: [round(float(s["start"]), 4), round(float(s["end"]), 4)] for s in tl.get("shots", []) if s.get("id") and s.get("end") is not None}
    said = words_of(J["build"])
    if name != "blox":                                           # TOON.word('s03', 'plague') in every shot; blox reads sound/words.json by itself
        write(P / "shots" / "00_times.js", clock_js(times, said, own_clock))
    if own_clock:
        write(P / "times.json", json.dumps(times))
        write(P / "sound" / "words.json", json.dumps([dict(w=w, t0=a0, t1=b0) for w, a0, b0 in said]))
    brief = D.text(HERE.parent / "assets" / "drawn_starter" / "WRITER.md")
    brief = D.for_engine(brief, name).replace("@SCRIPTS@", HERE.as_posix()).replace("{{project}}", P.as_posix())
    if brief and not (J["build"] / "WRITER.md").exists():
        write(J["build"] / "WRITER.md", brief)
    say(f"{P}: {len(new)} new files, {len(times)} shots timed. The writers' page is build/WRITER.md: one file shots/NN_name.js each. Then {D.camera(J['style'], HERE.as_posix())} still {P} 1,3,5")


def toon_py(style=None):
    """the camera of this kit: toon.py, or the tool its technique names (lib/engines.py)"""
    k = D.technique(style) if style and D.of(style) else "toon"
    f = engines.script(k, style)
    if f.exists():
        return f
    sys.exit(f"{f} is missing: " + ("a tool of the kit's own answers to `still DIR 1,2.5`, `strip DIR 3-5`, `render DIR [--dur S]`, `check DIR` (references/code-made-channels.md, 4)" if k == "own" else f"this copy of the skill has no `{k}` yet"))


def probe(project, hero="hero"):
    """what the drawing itself knows: feet that slide, arms that grow, a hero nobody can find (lib/drawn_probe.js). Nothing is painted, so it takes seconds"""
    try:
        import toon
        toon.page(Path(project))
        with toon.Browser() as B:
            g = B.tab(toon.Server(Path(project)).url + "index.html")
            return ["  - " + x for x in g.evaluate((HERE / "lib" / "drawn_probe.js").read_text(encoding="utf-8").strip() + f"({json.dumps(hero)})")]
    except (Exception, SystemExit) as e:                         # noqa: BLE001
        return [f"  - error film 0 s: the people could not be looked at: {type(e).__name__}: {str(e)[:200]}"]


def check(a):
    J = job(a.film)
    P = J["project"] if (J["project"] / "look.json").exists() else J["dir"]
    before = D.sha(P)
    flat = D.technique(J["style"]) == "toon" or not D.of(J["style"])
    r = subprocess.run([sys.executable, str(toon_py(J["style"])), "check", str(P), "--every", f"{a.every:g}"], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    out = r.stdout + r.stderr
    pl = D.jload(J["build"] / "plan.json")
    more = [] if not flat else probe(P, pl.get("hero") or "hero" if isinstance(pl, dict) else "hero")     # the 3D tools look at their figures themselves
    out += "\n".join(["", *more])
    rows = [D.fault_of(x) for x in out.splitlines() if x.startswith("  - ")]
    if "of memory free" in out and not re.search(r"pictures?[:,]", out):       # the computer was full: no fault of the film, the last check stays
        sys.exit(f"not checked: {out.strip()[-200:]}. Close something, or wait for the other work, then the same line again")
    if not re.search(r"pictures?[:,]", out):                                   # it did not come to the pictures
        rows.append(dict(check="error", shot="", t=0.0, what=" ".join(out.split())[-300:] or f"{toon_py(J['style']).name} check said nothing"))
    tl = {s.get("id"): s for s in (D.jload(J["build"] / "timeline.json") or {}).get("shots", [])}
    for q in rows:                                               # a time of the film gets its shot, the time of a shot becomes one of the film
        if not q["shot"]:
            q["shot"] = next((i for i, s in tl.items() if float(s.get("start") or 0) <= q["t"] < float(s.get("end") or 0)), "")
    (P / "check").mkdir(exist_ok=True)
    D.dump(P / "check" / "CHECK.json", dict(made=dt.datetime.now().isoformat(timespec="seconds"), sha1=before, every=a.every, faults=rows, said=[x for x in out.splitlines() if re.search(r"pictures?[:,]", x)]))
    say(out.strip()[-1800:])
    say(f"{P / 'check' / 'CHECK.json'}: {len(rows)} faults")
    sys.exit(1 if rows else 0)


def frames(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets,r_frame_rate", "-of", "json", str(f)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    s = json.loads(r.stdout)["streams"][0]
    n, d = map(int, s["r_frame_rate"].split("/"))
    return int(s["nb_read_packets"]), n / d


def join(a):
    """picture + mix: one part, no grade and no grain (they are in the drawing)"""
    J = job(a.film)
    f = J["project"] / "render" / "film.mp4"
    if not f.exists():
        sys.exit(f"{f} missing: {D.camera(J['style'], HERE.as_posix())} render {J['project']}")
    n, fps = frames(f)
    D.dump(J["project"] / "parts.json", dict(fps=fps, parts=[dict(part=1, t0=0, t1=n / fps, pre=0)]))
    cmd = [sys.executable, str(HERE / "finish_film.py"), str(J["project"]), "--renders", str(f.parent), "--pattern", "film.mp4", "--out", str(J["final"]), "--fade", f"{a.fade:g}", "--black", f"{a.black:g}", "--threads", "2",
           *(["--audio", str(a.audio)] if a.audio else [])]
    sys.exit(subprocess.run(cmd, stdin=subprocess.DEVNULL).returncode)


def small(f, w=192, h=108):
    """every picture of the film, small"""
    import numpy as np
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", str(f), "-an", "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    n = w * h * 3
    with p:
        while len(b := p.stdout.read(n)) == n:
            yield np.frombuffer(b, np.uint8).reshape(h, w, 3)


def film_faults(f, fps, end=None):
    """[(second, check, what)] measured on the finished pictures. `end`: the fade at the end is no fault"""
    import cv2
    import numpy as np
    out, last, before, quiet, since, bare = [], None, None, 0, 0.0, 0
    for k, im in enumerate(small(f)):
        t, x = k / fps, im.astype(np.float32)
        if end is not None and t > end:
            break
        # nothing drawn: one tone, white, or bare sky and floor. The black moment between two shots is shorter than this
        what = "one tone fills the picture" if x.std() < 5 else "nearly white" if x.mean() > 240 else "nothing is drawn but the ground" if not cv2.Canny(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), 40, 100)[3:-3, 3:-3].any() else ""
        bare = bare + 1 if what else 0
        if bare >= .4 * fps:
            out.append((t - (bare - 1) / fps if bare < .4 * fps + 1 else t, "empty", what))
        if last is not None:
            d = float(np.abs(x - last).mean())
            if d < .12:
                quiet += 1
                if quiet == int(1.5 * fps):
                    out.append((since, "dead", "the picture stands still for 1.5 s or more"))
            else:
                quiet, since = 0, t
            if before is not None and d > 14 and before[1] > 14 and float(np.abs(x - before[0]).mean()) < .35 * min(d, before[1]):
                out.append((t - 1 / fps, "flash", "one picture unlike the ones before and after it"))
            before = (last, d)
        last = x
    rows = []
    for q in out:                                                # a stretch is one fault
        if rows and rows[-1][1] == q[1] and q[0] - rows[-1][3] < .5:
            rows[-1][3] = q[0]
        else:
            rows.append([*q, q[0]])
    return [(t, c, w) for t, c, w, _ in rows]


def review_page(J, shots, sheets, changed):
    """review/REVIEW.md: the reviewer's page. Answers stay when it is made again; a shot whose pictures changed is asked again where it was OPEN"""
    p, COLS = J["review"] / "REVIEW.md", D.COLS
    old, verdict = D.review_answers(p)[0], re.search(r"(?mi)^verdict\s*:.*$", D.text(p))
    brief = D.text(HERE.parent / "assets" / "drawn_starter" / "REVIEWER.md") or "# Look at the film\n"
    plan_ = {str(s.get("id")): s for s in D.plan_rows(D.jload(J["build"] / "plan.json") or {})}
    L = [brief.rstrip(), "", "## Shots", "", f"| shot | seconds | sheets | {' | '.join(COLS)} |", "|" + "---|" * (len(COLS) + 3)]
    for s in shots:
        i = str(s["id"])
        was = old.get(i) or [""] * len(COLS)
        cells = [("LOOK AGAIN, it was " + re.sub(r"^LOOK AGAIN, it was ", "", c) if c.startswith("OPEN") and i in changed else c) for c in was]
        L.append(f"| {i} | {s['start']:.1f}-{s['end']:.1f} | {', '.join(sheets.get(i, []))} | " + " | ".join(cells) + " |")
    L += ["", "## What each shot is meant to show", ""] + [f"- {i}: {plan_[i].get('line', '')} -> {plan_[i].get('action', '')}. Joke: {plan_[i].get('joke', '')}" for i in (str(s["id"]) for s in shots) if i in plan_]
    L += ["", "## The film as a whole", "", verdict[0] if verdict else "Verdict:"]
    write(p, "\n".join(L) + "\n")
    return p


def motion(a):
    """the finished film once through: what is measured, and a sheet of every shot for the eye"""
    import cv2
    import numpy as np
    J = job(a.film)
    f, out = J["final"], J["review"] / "motion"
    if not f.exists():
        sys.exit(f"{f} missing")
    n, fps = frames(f)
    tl = D.jload(J["build"] / "timeline.json") or {}
    shots = [dict(id=s["id"], start=float(s["start"]), end=float(s["end"])) for s in tl.get("shots", []) if s.get("end") is not None] or [dict(id="film", start=0.0, end=n / fps)]
    black = float(tl.get("fade") or 0) + float(tl.get("black") or 0)
    rows = film_faults(f, fps, n / fps - black if black else None)
    out.mkdir(parents=True, exist_ok=True)
    was = {p.name: cv2.imread(str(p)) for p in out.glob("*.jpg")}
    for p in out.glob("*.jpg"):
        p.unlink()
    pics, want = {}, {}
    for s in shots:                                              # 16 pictures of a shot of 4 s, more sheets for a longer one
        k = max(8, min(48, round((s["end"] - s["start"]) * a.per_s)))
        for t in (s["start"] + (s["end"] - s["start"]) * (j + .5) / k for j in range(k)):
            want.setdefault(min(n - 1, int(t * fps)), []).append((s["id"], t))
    for k, im in enumerate(small(f, 480, 270)):
        for i, t in want.get(k, []):
            q = im.copy()
            cv2.rectangle(q, (0, 0), (64, 18), (20, 20, 20), -1)
            cv2.putText(q, f"{t:.2f}", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, .45, (120, 220, 255), 1, cv2.LINE_AA)
            pics.setdefault(i, []).append(q)
    sheets, changed = {}, set()
    for i, ims in pics.items():
        for j in range(0, len(ims), 16):
            part = ims[j:j + 16] + [np.zeros_like(ims[0])] * (-len(ims[j:j + 16]) % 4)
            im, name = np.vstack([np.hstack(part[r:r + 4]) for r in range(0, len(part), 4)]), f"{i}_{j // 16 + 1:02d}.jpg"
            cv2.imwrite(str(out / name), im, [cv2.IMWRITE_JPEG_QUALITY, 88])
            sheets.setdefault(i, []).append(name)
            o = was.get(name)
            if o is None or o.shape != im.shape or float(np.abs(o.astype(int) - im).mean()) > 1.5:
                changed.add(str(i))
    of = lambda t: next((s["id"] for s in shots if s["start"] <= t < s["end"]), shots[-1]["id"])
    L = ["# In motion", "", f"film: {f.name}, {n} pictures, {n / fps:.2f} s", "", "| at | shot | check | what |", "|---|---|---|---|"] + [f"| {int(t // 60)}:{t % 60:05.2f} | {of(t)} | {c} | {w} |" for t, c, w in rows] + ([] if rows else ["", "Nothing measured."])
    (out / "MOTION.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    p = review_page(J, shots, sheets, changed)
    for t, c, w in rows:
        say(f"  {t:.2f} s {c}: {w}")
    say(f"{out / 'MOTION.md'}: {len(rows)} measured, {sum(map(len, sheets.values()))} sheets. Give {p} to an agent that drew nothing here")


def measure(a):
    if a.reap:
        say(drawn_look.of_reap(a.reap) or "no videos in that folder yet")
    else:
        m = drawn_look.measure(a.files, a.sheet)
        say(json.dumps(m, indent=1))
        say(drawn_look.words(m, a.sheet or "the pictures") or drawn_look.eye(a.sheet or "the pictures"))


def study(a):
    import study as S
    if a.motion:
        x, y = (S.second(q) for q in a.motion.split("-"))
        m = S.motion(a.files[0], x, y)
        say(S.motion_words(m))
        if a.out:
            D.dump(Path(a.out) / "MOTION.json", m)
        return
    out = Path(a.out) if a.out else None
    say(S.words(S.study(a.files, out)))
    if out:
        say(f"{out / 'study.jpg'}: LOOK at it: each picture, its line, its shadow and its ground at full size, its colours. The numbers go into look.json, what no number says goes into DNA.md")


def beside(a):
    import study as S
    out = S.beside(Path(a.style), a.theirs.split(",") if "@" not in a.theirs else a.theirs.split(";"), a.ours.split(","))
    say(f"{out / 'beside.jpg'}, {out / 'MATCH.md'}: look, then one answer a cell. {out / 'stranger.jpg'}: for an agent that has not seen the build. Keep style/match for yourself: it holds pictures of the channel")


def cuts(a):
    import drawn_cuts
    q = drawn_cuts.cuts(a.film, [float(x) for x in a.fixed.split(",")] if a.fixed else None, a.out)
    say(json.dumps({k: v for k, v in q.items() if k != "cuts"}, indent=1) + (f"\n{a.out}: cuts.json and the sheets: look at them" if a.out else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("measure"); x.add_argument("files", nargs="*"); x.add_argument("--reap"); x.add_argument("--sheet")
    x = s.add_parser("cuts"); x.add_argument("film"); x.add_argument("--fixed"); x.add_argument("--out")
    x = s.add_parser("study"); x.add_argument("files", nargs="+", help="VIDEO@1:12,2:40 or pictures"); x.add_argument("--out"); x.add_argument("--motion", help="1:10-1:40")
    x = s.add_parser("beside"); x.add_argument("style"); x.add_argument("--theirs", required=True, help="pictures with commas between, or VIDEO@1:12,2:40;VIDEO2@0:30"); x.add_argument("--ours", required=True)
    x = s.add_parser("init"); x.add_argument("style"); x.add_argument("--reap")
    x = s.add_parser("demo"); x.add_argument("style"); x.add_argument("ids", nargs="*"); x.add_argument("--no-film", action="store_true", help="only write the pages")
    x = s.add_parser("plan"); x.add_argument("film")
    x = s.add_parser("start"); x.add_argument("film")
    x = s.add_parser("check"); x.add_argument("film"); x.add_argument("--every", type=float, default=.25)
    x = s.add_parser("join"); x.add_argument("film"); x.add_argument("--audio"); x.add_argument("--fade", type=float, default=0); x.add_argument("--black", type=float, default=0)
    x = s.add_parser("motion"); x.add_argument("film"); x.add_argument("--per-s", type=float, default=4, help="pictures a second on the sheets")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    {"measure": measure, "study": study, "beside": beside, "cuts": cuts, "init": init, "demo": demo, "plan": plan, "start": start, "check": check, "join": join, "motion": motion}[a.cmd](a)


if __name__ == "__main__":
    main()
