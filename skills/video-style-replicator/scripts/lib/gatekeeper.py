#!/usr/bin/env python3
"""gatekeeper.py - the lock between a film and the person it is for. Behind run.py look | film | review | release.

    look      before filming: books the scenes and runs every check of the pages side by side. Only what changed is measured again
    film      asks for a clean look and a mix that passed, then films what changed; the copy to send lands in out/held/
    review    on the filmed film: every check of moving pictures side by side, the sheets, and one page of questions for a fresh reviewer
    release   nothing open: the copy goes to out/send/. There is no other way into that folder

A check prints what it thinks; here it is sorted. STOP = somebody who only watches would see it: the film stays here until it is repaired, or judged false in review/DISMISSED.md with a
reason and a picture (`- tilted c02: the sign is really like that (look/c02.jpg)`). look = a hint: it goes to the reviewer with its scene, it stops nothing.
What was found is kept in review/GATE.json with a print of every scene, so a scene that changes later is open again, and a film older than its scenes is never released."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import film_rate  # noqa: E402
import host  # noqa: E402
NOWIN = 0x08000000 if os.name == "nt" else 0
HELD, SEND = "held", "send"
# hints that a program is often wrong about: they reach the reviewer, they never stop a film by themselves
ONLY_LOOK = {"same-picture", "empty-start", "copies"}
# findings about the whole film, not about a picture: judged false with a reason, no picture needed. The first five keep their own way of being answered, in what their check prints
# what the gate measures and cannot judge, as a question to somebody who looks. Its own words are for whoever writes checks
LOOK_AT = dict(flat_to_look_at="is the picture empty for a moment?", source_cadence="does the clip stutter? Its source has 24 or 25 pictures a second: order it again with `smooth`", stutter="does the clip stutter?", creep_jitter_soft="does the slow move tremble?",
               speed_step="does the move jerk?", edge_band_unconfirmed="a strip of something else along the edge?", edge_band_static="a strip of something else along the edge?", reframe="is what matters cut, or pushed to the edge?",
               move_judder_card="does the card shake?", lead_in="is the first picture of the film worth seeing?", halo_own_colour="a coloured rim round a cut-out?", cut_in_shot="a cut nobody planned?", cut_in_card="a cut nobody planned?",
               title_ocr_only="can you read it at once?", title_passing="can you read it at once?")
MAKERS = {"filter-to-check", "asset", "plan", "book", "empty-share", "cut_timing", "freeze_dismissed", "short_freeze_dismissed", "loop_dismissed", "source_often", "materials", "cue-note"}      # nothing a viewer could answer
WHOLE = {"plan", "materials", "book", "empty-share", "sound-run", "fingerprint", "gate"}


def read(p, default=""):
    try:
        return Path(p).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return default


def jload(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def clock(t):
    return "" if t is None else f"{int(t // 60)}:{t % 60:04.1f}"


class Film:
    """the folders of one film job"""

    def __init__(self, d, paths=None):
        self.d = Path(d).resolve()
        st = jload(self.d / "RUN.json", {}) or {}
        p = dict(build="build", project="project", out="out", final="out/final.mp4", review="review", style="style", reap="reap", **{}) | (paths or st.get("paths") or {})
        at = lambda k: Path(p[k]) if Path(p[k]).is_absolute() else self.d / p[k]
        self.build, self.project, self.out, self.final, self.review, self.style, self.reap = (at(k) for k in ("build", "project", "out", "final", "review", "style", "reap"))
        self.state, self.name = self.review / "GATE.json", re.sub(r"[^\w-]+", "_", st.get("slug") or self.d.name)
        self.held = self.out / HELD / "film_1080p.mp4"

    @property
    def drawn(self):
        """a film of a channel made in code: the same road, other checks (drawn_road.py)"""
        import drawn_mode
        return drawn_mode.of(self.style) == "drawn"

    def shots(self):
        """[(id, start, end)] in seconds"""
        if self.drawn:
            import drawn_road
            return drawn_road.shots(self)
        R = [r for r in (jload(f) for f in (self.project / "build" / "shots").glob("*.json")) if r and "start_f" in r]
        rate = film_rate.of(self.project)                                          # never 30 for granted: the reviewer of a film at 60 saw scenes of twice their length, their second half black
        return sorted(((r["id"], r["start_f"] / rate, r["end_f"] / rate) for r in R), key=lambda x: x[1])

    def scene_at(self, t):
        return next((i for i, a, b in reversed(list(self.shots())) if a - .006 <= t < b), None)       # 133.03 is the beginning of the scene that starts at 133.033

    def prints(self):
        """{scene: what its picture is made of}: its page, its record, the files it shows, the theme"""
        if self.drawn:
            import drawn_road
            return drawn_road.prints(self)
        out, seen = {}, {}
        theme = read(self.project / "theme.css")

        def stamp(f):
            if f not in seen:
                try:
                    s = (self.project / f).stat()
                    seen[f] = f"{s.st_size}:{s.st_mtime_ns}"
                except OSError:
                    seen[f] = "-"
            return seen[f]
        for i, a, b in self.shots():
            t = read(self.project / "compositions" / f"{i}.html")
            files = sorted(set(re.findall(r"assets/[\w./ -]+?\.\w{2,5}\b", t)))
            out[i] = hashlib.sha1("|".join([theme, t, f"{a:.3f}-{b:.3f}", *(f"{f}={stamp(f)}" for f in files)]).encode()).hexdigest()[:16]
        return out

    def load(self):
        return jload(self.state, {}) or {}

    def save(self, **new):
        g = self.load() | new
        self.review.mkdir(parents=True, exist_ok=True)
        tmp = self.state.with_suffix(".tmp")
        tmp.write_text(json.dumps(g, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.state)
        return g


# ---------------------------------------------------------------------------------------------------- the judged-false list
def pictures_named(line):
    """the pictures a line gives in brackets, also `(cuts.jpg, first row)`"""
    return [f for p in re.findall(r"\(([^()]+)\)", line) for f in re.findall(r"[^,;\s][^,;]*?\.(?:jpg|jpeg|png|webp)\b", p, re.I)]


def dismissed(film):
    """[(the line, its worth)] of review/DISMISSED.md. Worth: True, False (no picture that is there), or "old": the scene was changed after the picture was taken, so the picture shows another scene"""
    rows, now = [], film.prints()
    page = lambda i: film.project / "compositions" / f"{i}.html"
    if film.drawn:
        import drawn_road
        page = lambda i: drawn_road.page_of(film, i)                             # noqa: E731
    # a line whose picture was there once stays accepted for that state of its scene: the sheets of the reviewer are made new with every review
    known = film.load().get("shown") or {}
    known = known if isinstance(known, dict) else {line: None for line in known}
    fresh, since = {}, film.load().get("since") or {}
    # when each scene came to look as it does: every `look` writes all pages anew, also those that say the same
    stand = {i: [p, min(m, since[i][1]) if since.get(i, [""])[0] == p else m] for i, p in now.items() if (m := page(i).stat().st_mtime if page(i).exists() else 0) or True}
    if stand != since:
        film.save(since=stand)
    for line in read(film.review / "DISMISSED.md").splitlines():
        if not line.strip().startswith("-"):
            continue
        named = pictures_named(line)
        parts = {w.lower() for f in named for w in re.split(r"[^A-Za-z0-9]+", Path(f).stem)}         # join_b01_b02.jpg shows both: it is old when either was made anew
        ids = [i for i in now if i.lower() in parts or re.search(rf"(?<![\w-]){re.escape(i)}(?![\w-])", line.partition(":")[0], re.I)]
        state = "|".join(now[i] for i in ids)
        if line in known and known[line] in (None, state):
            rows.append((line, True))
            continue
        pics = [f for e in named for f in (film.d / e, film.review / e, Path(e)) if f.exists()]
        new = [f for f in pics if all(f.stat().st_mtime >= stand[i][1] for i in ids)]
        ok = True if new else "old" if pics or line in known else False
        if ok is True:
            fresh[line] = state
        rows.append((line, ok))
    if fresh:
        film.save(shown=known | fresh)
    return rows


def known_faults(film):
    """what the maker says is true and stays: `- known-fault fingerprint long_world_pct: why`. It goes into the message to the user"""
    return [line.strip("- ").partition("known-fault")[2].strip() for line, _ in dismissed(film) if line.lstrip(" -").lower().startswith("known-fault")]


def judged_false(row, rows):
    """a line that names the check, and the scene or the second; for a finding about the whole film its first word, or some of its words in quotes. -> True, False (no picture, or no reason) or None"""
    check, sid, t, what = row["check"].lower(), str(row.get("id") or "").lower(), row.get("t"), row["what"].lower()
    for line, ok in rows:
        low = line.lower()
        if not re.search(rf"(?<![\w-]){re.escape(check)}(?![\w-])", low):
            continue
        if low.lstrip(" -").startswith("known-fault") and check not in ("fingerprint", "materials", "empty-share"):
            continue                                                              # a fault in a scene is repaired. Only what would mean another plan can stay, and is said
        if check in WHOLE:
            ok = len(line.partition(":")[2].split()) >= 4                         # a reason; no picture is asked of these
        if t is not None and any(abs(float(n) - t) <= .35 for n in re.findall(r"(?<![\w.:])(\d+(?:\.\d+)?)(?![\w.:])", line)):
            return ok
        if sid and re.search(rf"(?<![\w-]){re.escape(sid)}(?![\w-])", low):
            return ok
        if not sid and t is None and (any(len(q) >= 8 and q in what for q in re.findall(r'"([^"]+)"', low)) or re.search(rf"(?<![\w-]){re.escape(re.split(r'[:\s]', what)[0])}(?![\w-])", low.partition(":")[0]) and check == "fingerprint"):
            return ok
    return None


# ---------------------------------------------------------------------------------------------------- what the checks print
def _row(stop, check, i, t, what):
    if not stop and check in LOOK_AT:
        what = LOOK_AT[check] + (f" ({what})" if '"' in str(what) and not str(what).startswith("{") else "")
    return dict(stop=bool(stop) and check not in ONLY_LOOK, check=check, id=i or "", t=t, what=" ".join(str(what).split())[:420])


def _lost(check, what):
    """a check that did not come to its end: open, and nothing of this round is remembered as measured"""
    last = next((x for x in reversed(str(what).splitlines()) if x.strip()), str(what))
    crash = f"the check itself broke, this says nothing about the film: {last.strip()}   (all of it: review/checks/; a fault of the tool, or a value in a scene it cannot read)" if "Traceback" in str(what) else what
    return dict(_row(True, check, None, None, crash), lost=True)


def _mmss(x):
    m, _, s = str(x).rpartition(":")
    return int(m or 0) * 60 + float(s)


ID = r"[A-Za-z]+\d+[a-z]?"


def of_book(film, code, text):
    for lv, w in re.findall(r"^\s+(BLOCK|look)\s+(.*)$", text, re.M):
        i = re.match(rf"({ID})\b", w)
        yield _row(lv == "BLOCK", "book", i and i[1], None, w)
    if code and "BLOCK" not in text:
        yield _lost("book", "the scenes could not be booked: " + text.strip()[-300:])


def of_stops(check):
    def go(film, code, text):
        hit = False
        for lv, w in re.findall(r"^\s*(STOP|look:?|note:)\s+(.*)$", text, re.M):
            hit |= lv == "STOP"
            i = re.match(rf"({ID})\b(?!\s*%)", w)
            yield _row(lv == "STOP", check, i and i[1], None, w)
        if code and not hit:
            yield _lost(check, "it did not run to its end: " + text.strip()[-300:])
    return go


def of_cuesheet(film, code, text):
    """a sound tied to something its scene no longer has: it would be missing from the mix without a word"""
    lost, by = re.findall(r"^\s*STOP\s+(.*)$", text, re.M), {}
    for w in lost:
        by.setdefault(w.split(":")[0], []).append(w)
    for f, L in by.items():
        if len(L) > 6:                                   # one cause (another way of writing the whole list, a scene list that changed), one line
            yield _row(True, "cue-lost", None, None, f"{f}: {len(L)} sounds are tied to nothing in their scene, as this one: {L[0].split(':', 1)[-1].strip()}. Tie them all, then shotbook.py cues and mix again")
            continue
        for w in L:
            i = re.search(rf"'({ID})\b", w)
            yield _row(True, "cue-lost", i and i[1], None, f"{w}. Tie it to one of these, then shotbook.py cues and mix again")
    for w in re.findall(r"^\s*look\s+(\d+ (?:notes do not say|of \d+ sounds have no note).*)$", text, re.M):
        yield _row(False, "cue-note", None, None, w)
    if "sounds, " not in text:
        yield _lost("cue-lost", "the sounds of the writers were not read: " + text.strip()[-300:])


def of_origin(film, code, text):
    for lv, i, check, w in re.findall(r"^\s+(BLOCK|look)\s+(\S+)\s+(\S+)\s+(.*)$", text, re.M):
        yield _row(lv == "BLOCK", check, i, None, w)


def of_rules(film, code, text):
    n, ids = 0, {i for i, *_ in film.shots()}
    for lv, at, check, w in re.findall(r"^\s+(B|W)\s+(\d+:[\d.]+)\s+([\w-]+):\s*(.*)$", text, re.M):
        n += lv == "B"
        t, i = _mmss(at), re.match(r"([\w-]+?)(?::|\s)", w)                        # the scene it names, else the one at that second
        yield _row(lv == "B", check, i[1] if i and i[1] in ids else film.scene_at(t + .05), t, w)
    m = re.search(r"finish rules: (\d+) of (\d+)", text)
    if not m or code and not n:
        yield _lost("rules", "the pages were not measured: " + text.strip()[-300:])


def of_edges(film, code, text):
    start = {i: a for i, a, _ in film.shots()}
    for i, a, b, w in re.findall(rf"^({ID}) ([\d.]+)-([\d.]+) s\s+(.*)$", text, re.M):
        if w.startswith("too pale"):
            yield _row(True, "text-pale", i, start.get(i, 0) + float(a), w)
            continue
        yield _row("cut by" in w, "text-at-edge", i, start.get(i, 0) + float(a), f"{float(b) - float(a):.1f} s: {w}")
    if "scenes clean" not in text:
        yield _lost("text-at-edge", "the edges were not measured: " + text.strip()[-300:])


def of_kit(film, code, text):
    for lv, i, w in re.findall(r"^- (BLOCK|look) (\S+): (.*)$", text, re.M):
        yield _row(lv == "BLOCK", "kit", i, None, w)
    if code and "- BLOCK" not in text:
        yield _lost("kit", "the scenes were not compared with the kit: " + text.strip()[-300:])


def of_assets(film, code, text):
    own = {f.name for d in (film.style / "pack" / "assets", film.style / "assets") if d.is_dir() for f in d.iterdir()}
    for lv, n, w in re.findall(r"^- (look|STOP) (\S+?): (.*)$", text, re.M):
        if w.startswith("small") and n in own:                                # the kit's own dust, cloth and paper: the same in every film, nothing to do here
            continue
        used = [i for i, *_ in film.shots() if n in read(film.project / "compositions" / f"{i}.html")]
        for i in used[:4]:
            yield _row(lv == "STOP", "doubled" if lv == "STOP" else "asset", i, None, f"{n}: {w}")


def of_motion(film, code, text):
    for at, i, check, w in re.findall(r"^\|\s*(\d+:[\d.]+)\s*\|\s*(\S+)\s*\|\s*([\w-]+)\s*\|\s*(.*?)\s*\|\s*$", text, re.M):
        yield _row(True, check, i, _mmss(at), w)
    for w in re.findall(r"^([\w-]+): not checked \((.*)\)$", text, re.M):
        yield _lost(w[0], "not checked: " + w[1])
    if "| time |" not in text:
        yield _lost("motion", "the film was not read: " + text.strip()[-300:])


def of_picture(film, code, text):
    for check, at, w in re.findall(r"^([\w-]+)\s+.*?(\d+:[\d.]+)\s{2}(.*)$", text, re.M):
        t = _mmss(at)
        yield _row(True, check, film.scene_at(t), t, w)
    if code:
        yield _lost("picture", text.strip()[-300:])


def _whose(film, j, key):
    """which scenes make a share of the picture too high: how many points of it each one brings"""
    each, ref, have = j.get("each") or {}, (j.get("reference") or {}).get(key), (j.get("film") or {}).get(key)
    row, fps = each.get(key), each.get("fps")
    if not row or not ref or have is None or have <= ref[1]:
        return ""
    got = {i: sum(row[round(a * fps):round(b * fps)]) / len(row) for i, a, b in film.shots()}
    top = [(i, p) for i, p in sorted(got.items(), key=lambda x: -x[1]) if p >= .3][:5]
    return f" (film {have}, channel {ref[0]} to {ref[1]}); most of it comes from " + ", ".join(f"{i} ({p:.1f})" for i, p in top) if top else ""


def of_print(film, code, text):
    if g := re.search(r"(?ms)^REMARK common ground: .*?(?=^\S|\Z)", text):           # three numbers or more outside what the channel's videos share: said, never a stop
        yield _row(False, "common-ground", None, None, " ".join(g[0].split())[7:])
    m = re.search(r"OUT OF RANGE: (.*)", text)
    if m:
        j = jload(film.review / "fingerprint.json", {}) or {}
        for w in m[1].split(", "):
            yield _row(True, "fingerprint", None, None, f"{w}: outside the channel's own range{_whose(film, j, w)}")
    elif "FINGERPRINT OK" not in text:
        yield _lost("fingerprint", "not measured: " + text.strip()[-300:])


def of_clock(film, code, text):
    own = {i for i, *_ in film.shots()}
    for lv, check, i, t, w in re.findall(r"^\s+(STOP|look) (\S+) (\S+) (\S+) (.*)$", text, re.M):
        t = float(t) if re.fullmatch(r"[\d.]+", t) else None
        if i not in own and i[:-1] in own:                                        # h02a: the first clip of the scene h02. One scene has one name, here and in DISMISSED.md
            i = i[:-1]
        yield _row(lv == "STOP", check, i if re.fullmatch(ID, i) else t is not None and film.scene_at(t), t, w)
    if "to repair" not in text:
        yield _lost("clock", "it did not run to its end: " + text.strip()[-300:])


GATE_LEFT_OUT = ("cut_strips",)


def of_gate(film, code, text):
    import qa_gate
    j, ids = jload(film.out / "qa_gate" / "qa_gate.json", {}) or {}, {i for i, *_ in film.shots()}
    for c in j.get("checks", []):
        for h in c.get("hits") or []:
            t = h.get("t") if isinstance(h, dict) else h
            what = qa_gate.in_words(c["check"], h)
            try:
                t = float(t) if t is not None else None
            except (TypeError, ValueError):                                       # a place in a page ("a03.html:3"), not a second
                i = re.match(ID, str(t))
                yield _row(c.get("blocker"), c["check"], i and i[0], None, f"{t} {what}")
                continue
            own = h.get("shot") if isinstance(h, dict) else None                  # the scene the check itself names
            yield _row(c.get("blocker"), c["check"], own if own in ids else t is not None and film.scene_at(t), t, what)
    lost = [x for x in j.get("skipped") or [] if x not in GATE_LEFT_OUT]              # what we told it to leave out is not missing
    if not j or j.get("errors") or not j.get("complete", True) and (lost or not j.get("skipped")):
        yield _lost("gate", f"the gate did not complete: {j.get('errors') or '; '.join(lost) or text.strip()[-300:]}")


def of_pairs(film, code, text):
    if code and "|" not in text and not list((film.review / "fidelity").glob("pairs_*.jpg")):
        yield _lost("pairs", "no sheets ours beside theirs: " + text.strip()[-300:])


# ---------------------------------------------------------------------------------------------------- running them
def run(film, name, args, most=600):
    """one script of the skill, quietly -> (exit code, all it printed)"""
    t = time.time()
    try:
        r = subprocess.run([sys.executable, "-X", "utf8", str(S / args[0]), *map(str, args[1:])], cwd=film.d, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                           timeout=most, creationflags=NOWIN, env=dict(os.environ, PYTHONPATH=os.pathsep.join([str(S), str(HERE)]), VSR_GATE="1"))
        code, text = r.returncode, r.stdout + ("\n" + r.stderr if r.returncode else "")
    except subprocess.TimeoutExpired:
        code, text = 1, f"stopped after {most} s"
    (film.review / "checks").mkdir(parents=True, exist_ok=True)
    (film.review / "checks" / f"{name}.txt").write_text(text, encoding="utf-8")
    return code, text, time.time() - t


def all_of(film, tools, say):
    """[(name, args, parser)] side by side -> rows"""
    import priority
    rows, spent, t0 = [], [], time.time()

    def one(x):
        name, args, parse = x
        code, text, s = run(film, name, args)
        got = [dict(r, by=name) for r in parse(film, code, text)]
        spent.append((s, name))
        if time.time() - t0 > 60:                                                 # a minute without a word looks like a program that hangs
            say(f"  {name} is done after {time.time() - t0:.0f} s" + (f", still at it: {', '.join(x[0] for x in tools if x[0] not in [n for _, n in spent])}" if len(spent) < len(tools) else ""))
        return got
    with ThreadPoolExecutor(max(2, min(6, priority.jobs(6)))) as ex:
        for x, got in zip(tools, ex.map(one, tools)):
            rows += got
    if spent:
        s, n = max(spent)
        say(f"{len(tools)} checks, the longest: {n}, {s:.0f} s")
    return rows


def sort_out(film, rows):
    """-> (open stops, hints, judged false). A stop that was judged false without a picture stays open and says so"""
    dis, stop, look, off = dismissed(film), [], [], []
    for r in rows:
        if not r["stop"]:
            look.append(r)
            continue
        j = judged_false(r, dis)
        if j is True:
            off.append(r)
        else:
            stop.append(r if j is None else dict(r, what=r["what"] + ("   (judged false, but the scene was changed after that picture: take it again, look at it, name it)" if j == "old" else "   (judged false, but the line names no picture that is there)")))
    return stop, look, off


def hints_page(title, look):
    """the hints, the rare ones first: three useful lines between eighty about filters are read by nobody"""
    G, L = {}, [f"# Hints of `{title}`: they stop nothing; those a viewer can answer go to the reviewer with their scene", ""]
    for r in look:
        G.setdefault(r["check"], []).append(r)
    for k, q in sorted(G.items(), key=lambda x: (x[0] in MAKERS, len(x[1]))):
        if len(q) > 6:
            n = {}
            for r in q:
                n[r["id"] or "-"] = n.get(r["id"] or "-", 0) + 1
            L.append(f"- {k}, {len(q)} times ({', '.join(i + (f' x{c}' if c > 1 else '') for i, c in n.items())}): {q[0]['what']}")
        else:
            L += [f"- {r['id'] or '-'} {clock(r['t'])} {k}: {r['what']}" for r in q]
    return "\n".join(L) + "\n"


def tell(film, title, stop, look, say, off=0, most=40):
    """the findings, grouped under their rule, each rule said once"""
    try:
        import rulebook
        of, R = rulebook.of_row, rulebook.load(drawn=film.drawn)
    except Exception:                                                            # noqa: BLE001   the findings are worth more than their headings
        of, R = (lambda c: None), {}
    G, n = {}, 0
    for r in stop:
        G.setdefault(of(f"{r['check']}: {r['what']}" if r["check"] in WHOLE else r["check"]) or r["check"], []).append(r)
    for k, L in G.items():
        if k in R:
            say(f"\n{k} {R[k]['title']}: {R[k]['do']}")
        else:
            say(f"\n{k}")
        same = {}                                                                # one sentence for the scenes that have the same fault
        for r in L:
            what = re.sub(rf"^{re.escape(r['id'])}\b:?\s*", "", r["what"]) if r["id"] else r["what"]
            same.setdefault((r["check"], what), []).append(r)
        for (check, what), q in same.items():
            n += 1
            if n <= most:
                say(f"  STOP {q[0]['id'] or '-':<5}{clock(q[0]['t']):>7}  {check}: {what}" if len(q) == 1 else f"  STOP {check}: {what}\n       {len(q)} scenes: {' '.join(r['id'] or '-' for r in q)}")
    if n > most:
        say(f"  ... and {n - most} more in {film.state}")
    (film.review / f"{title}_HINTS.md").write_text(hints_page(title, look), encoding="utf-8")
    say(f"\n{title}: {len(stop)} to repair, {len(look)} hints for the reviewer ({(film.review / (title + '_HINTS.md')).name})" if stop else f"{title}: clean, {len(look)} hints for the reviewer" + (f", {off} judged false" if off else ""))
    if stop:
        say(f"Repair them all, then the same command again: only what changed is measured. One that is wrong: look at the picture, then `- CHECK SCENE: why (picture.jpg)` in {film.review / 'DISMISSED.md'}")


# ---------------------------------------------------------------------------------------------------- look
def booked(film):
    """the arguments of `shotbook.py book` for this film"""
    tl = jload(film.build / "timeline.json", {}) or {}
    a = ["shotbook.py", "book", film.project, "--style", film.style / "style.json", "--words", film.build / "words.json", "--fade", tl.get("fade", 0), "--black", tl.get("black", 0)]
    a += ["--fps", round(tl["fps"])] if tl.get("fps") else []                       # a film planned at 60 must not be booked at 30: it would run twice as long
    v = next((v for v in (film.build / "voice.wav", film.d / "audio" / "voice.wav") if v.exists()), None)
    return a + (["--voice", v] if v else [])


def cues_of(film):
    return next((c for c in (film.d / "audio" / "cues.json", film.build / "cues.json") if c.exists()), None)


def sheets_of_cues(film):
    """the writers' own lists of sounds (audio/cues_w1.json ...)"""
    return sorted((film.d / "audio").glob("cues_w*.json"))


def look_tools(film, new, only=False):
    """[(name, the script and its arguments, who reads what it prints)] of `look`. new: the scenes to measure; only: these and no others"""
    if film.drawn:
        import drawn_road
        c = cues_of(film)
        return drawn_road.look_tools(film, of_stops, _row, _lost) + ([("cues", ["mix_audio.py", "runs", c], of_stops("sound-run"))] if c else [])
    st = film.style / "style.json"
    tools = [("plan", ["shotbook.py", "plan", film.build / "plan.json", "--style", st], of_stops("plan")),
             ("clock", ["qa_gate.py", "timeline", film.project / "timeline.json"], of_clock),
             ("origin", ["origin_check.py", "check", "."], of_origin),
             ("empty", ["stills_check.py", "empty", film.project, "--style", st], of_stops("empty-share")),
             ("kit", ["kit_check.py", "check", film.project, "--style", film.style, "--out", film.review], of_kit),
             ("assets", ["asset_check.py", film.project, "--used", "--out", film.review], of_assets)]
    if (film.build / "SCENES.md").exists() and (film.style / "DNA.md").exists():
        tools.append(("materials", ["materials_check.py", film.style / "DNA.md", film.build / "SCENES.md", "--built", film.d], of_stops("materials")))
    if new:
        k = 3 if len(new) > 24 else 1                                             # the slowest one in parts
        tools += [("rules", ["stills_check.py", "rules", film.project, "--style", st, *(["--only", ",".join(new)] if only else []), "--jobs", "3"], of_rules)]
        tools += [(f"edges{n + 1}", ["edge_check.py", film.project, ",".join(new[n::k]), "--step", ".3", "--margin", "5"], of_edges) for n in range(k)]
    c = cues_of(film)
    if c:
        tools.append(("cues", ["mix_audio.py", "runs", c], of_stops("sound-run")))
    if L := sheets_of_cues(film):
        tools.append(("cuesheet", ["shotbook.py", "cues", film.project, *L], of_cuesheet))
    return tools


def review_tools(film, new, few=False):
    """the same of `review`, for the filmed film. few: the motion of the new scenes only"""
    if film.drawn:
        import drawn_road
        return drawn_road.review_tools(film, _row, _lost)
    ref = film.style / "fingerprint.json"
    stem = lambda n: next((w for w in (film.build / "stems" / f"{n}.wav", film.d / "audio" / "stems" / f"{n}.wav") if w.exists()), None)
    v = stem("voice") or next((v for v in (film.build / "voice.wav", film.d / "audio" / "voice.wav") if v.exists()), None)
    motion = ["motion_check.py", film.final, "--project", film.project, "--scenes", film.project / "shots.json", "--words", film.build / "words.json", "--out", film.review / "motion"]
    motion += (["--voice", v] if v else []) + (["--only", ",".join(new)] if few and new else [])
    tools = [("picture", ["picture_check.py", film.final], of_picture)] + ([("motion", motion, of_motion)] if new or not few else [])
    if ref.exists():
        tools.append(("fingerprint", ["fingerprint.py", "gate", film.final, "--ref", ref, "--out", film.review / "fingerprint.json"], of_print))
    gate = ["qa_gate.py", film.final, "--project", film.project, "--timeline", film.project / "timeline.json", "--out", film.out / "qa_gate",
            "--skip", ",".join(GATE_LEFT_OUT)]                                              # sheets for the eye: ASK.md has its own, and these read the whole film again
    for k, n in (("--voice", "voice"), ("--music", "music_ducked"), ("--sfx", "sfx")):
        gate += [k, stem(n)] if stem(n) else []
    return [*tools, ("gate", gate, of_gate)]


def check_one(film, name, say=print, only=()):
    """`run.py check NAME`: one check of look or review alone, all it says. It locks and unlocks nothing. -> its exit code, None = no such check"""
    ids = list(only) or [i for i, *_ in film.shots()]
    tools = look_tools(film, ids, bool(only)) + (review_tools(film, ids, bool(only)) if film.final.exists() else [])
    hit = [t for t in tools if t[0] == name or re.sub(r"\d+$", "", t[0]) == name]
    worst = 0 if hit else None
    for n, args, _ in hit:
        code, text, s = run(film, n, args)
        say(text.strip() + f"\n({n}: {s:.0f} s, review/checks/{n}.txt)")
        worst = max(worst, code)
    return worst


def look(film, say=print, everything=False):
    """-> number of open stops"""
    if not film.shots():
        say(f"no scene is written in {film.project / ('shots' if film.drawn else 'build/shots')}: first build them (steps/4-build.md)")
        return 1
    t0, old = time.time(), film.load().get("look") or {}
    import new_cuts
    if got := new_cuts.told(new_cuts.bring(film.d, film.project)):
        say(got)
    code, text = (0, "") if film.drawn else run(film, "book", booked(film))[:2]     # may write arrivals into the pages: what the scenes are is read after it
    now, was = film.prints(), {} if everything else old.get("prints") or {}
    stopped = {r["id"] for r in old.get("rows") or [] if r.get("stop") and re.match(r"rules|edges", r.get("by", ""))}
    new = [i for i in now if was.get(i) != now[i] or i in stopped]                 # what was stopped is measured again, changed or not
    rows = [dict(r, by="book") for r in of_book(film, code, text)]
    say(f"look: {len(now)} scenes, {len(new)} new or changed")
    rows += all_of(film, look_tools(film, new, bool(was)), say)
    rows += [] if film.drawn else stands_still(film)
    plan = {r["what"] for r in rows if r["by"] == "plan"}
    rows = [r for r in rows if r["by"] != "materials" or r["what"] not in plan]     # the plan check asks the same of the plan
    # what was measured on the pages that did not change is still true
    rows += [r for r in old.get("rows") or [] if re.match(r"rules|edges", r.get("by", "")) and r["id"] in now and r["id"] not in new]
    stop, hints, off = sort_out(film, rows)
    film.save(look=dict(at=time.time(), prints=now, rows=rows))
    tell(film, "LOOK", stop, hints, say, len(off))
    sheets = [] if film.drawn else sheet_of(film, say)
    if sheets:
        say(f"Now look yourself, once: {', '.join(sheets)}: is every picture clear in one second, whole, and as good as the channel beside it?")
    if not stop:
        before_filming(film, now, say)
    say(f"({time.time() - t0:.0f} s)")
    return len(stop)


def stands_still(film):
    """the check `frozen` of the finished film, told before it is filmed: the stills of a scene are the same picture over 1.5 seconds or more"""
    import empty_share
    out, took = [], empty_share.stills_of(film.project)
    for i, a, b in film.shots():
        run = [a]
        for k, f in enumerate(P := took.get(i) or []):
            t = a + (b - a) * empty_share.AT[k] if len(P) == len(empty_share.AT) else a
            same = k and f.read_bytes() == P[k - 1].read_bytes()                   # the browser gives the same bytes for the same picture
            run = [run[0], t] if same else [t]
            if len(run) == 2 and run[1] - run[0] >= 1.5 and (k == len(P) - 1 or P[k + 1].read_bytes() != f.read_bytes()):
                out.append(dict(_row(True, "frozen", i, run[0], f"{run[1] - run[0]:.1f} s without any movement: a slow push of the camera, or something in it that goes on"), by="stills"))
    return out


def before_filming(film, now, say):
    """the fresh reader gets the scenes as stills, before the film is made: what they find costs a scene then, not another film, another review. Once a film; what changes later is asked after filming"""
    seen, g = seen_still(film), film.load()
    if g.get("review"):
        return
    ask = g.get("asked") or {}
    left = [x for x in musts(film) if now.get(x["scene"]) == (ask.get("prints") or {}).get(x["scene"])] if ask.get("still") else []
    if left:
        say("\nTHE REVIEWER, still open:\n" + "\n".join(f"  MUST {x['scene']} {x['t']}: {x['what']} -> {x['todo']}" for x in left[:30]))
    if ask.get("still") and not seen_all(film):
        say(f"\nThe fresh reviewer has not answered yet; its answer comes into the same round of repairs. Nobody was asked? Somebody who built nothing here gets this one sentence:\n  Read {film.review / 'ASK.md'} and do what it says.")
        return
    new = [i for i in now if seen.get(i) != now[i]]
    if len([i for i in now if i not in seen]) > len(now) / 3:                      # once a film: what is repaired after it stands on the page of the finished film
        say(f"\nNow the page for the fresh reviewer is written ({len(new)} scenes, about a minute): let this command end by itself")
        page(film, new, say, still=True)
        say("  Do that now" + ("" if host.EDITOR else " and go on with run.py film: both take minutes") + ". Then one round of repairs with everything they found.")


def seen_still(film):
    """{scene: its print} of the scenes a fresh reviewer has judged on stills"""
    g = film.load()
    ask, seen = g.get("asked") or {}, g.get("seen_still") or {}
    if ask.get("still") and seen_all(film) and any(seen.get(i) != p for i, p in ask["prints"].items()):
        seen = seen | ask["prints"]
        film.save(seen_still=seen)
    return seen


def channel_videos(film):
    """whole videos of the channel, when the kit still has them, else ten of its reference clips"""
    P = [d for d in (film.reap, film.style.parent / "reap") if d]
    full = next((v for d in P if (v := sorted((d / "full").glob("*.mp4")))), [])
    clips = [] if full else next((v for d in P if (v := sorted((d / "hd").glob("*.mp4"))) or (v := sorted((d / "sweep").glob("*.mp4")))), [])
    return full or [clips[round(k * (len(clips) - 1) / 9)] for k in range(10)] if full or len(clips) > 4 else []


def excused(film, ids):
    """[(scene, line)]: where the maker told a check to be silent. That costs a few words, so somebody who built nothing looks at each of them"""
    out, dis = [], dismissed(film)
    out += [("the whole film", line.strip("- ").strip()[:260]) for line, _ in dis if (w := re.match(r"[\s-]*(?:known-fault\s+)?([\w-]+)", line)) and w[1] in WHOLE]
    for i in ids:
        m = jload(film.project / "build" / "shots" / f"{i}.json", {}) or {}
        out += [(i, f"{k}: {json.dumps(m[k], ensure_ascii=False) if not isinstance(m[k], str) else m[k]}"[:160]) for k in ("designed", "montage", "one_shot", "in_place") if m.get(k)]
        out += [(i, line.strip("- ").strip()[:200]) for line, ok in dis if ok is True and re.search(rf"(?<![\w-]){re.escape(i)}(?![\w-])", line.partition(":")[0])]
    return out


def sheet_of(film, say=lambda *a: None):
    """the stills that the empty check took of every scene, and ten of the channel beside ten of ours"""
    f = film.project / "audit" / "empty.jpg"
    out = [str(p.relative_to(film.d).as_posix()) for p in sorted(f.parent.glob("empty*.jpg"))] if f.exists() else []
    vids = channel_videos(film)
    if vids and out:
        try:
            import empty_share
            b = empty_share.beside(film.project, [str(v) for v in vids], [(i, 0) for i, *_ in film.shots()])
            out.append(str(Path(b).relative_to(film.d).as_posix()))
        except Exception as e:                                                   # noqa: BLE001
            say(f"note: the channel could not be laid beside it ({type(e).__name__}: {str(e)[:120]})")
    return out


def look_open(film):
    """why this film may not be joined now: [] = it may"""
    g = film.load().get("look")
    if not g:
        return ["nobody has looked at its scenes: run.py look"]
    now = film.prints()
    new = [i for i in now if (g.get("prints") or {}).get(i) != now[i]]
    if new:
        return [f"{len(new)} scene(s) changed since the last look: {', '.join(new[:12])}{' ...' if len(new) > 12 else ''}: run.py look"]
    stop, _, _ = sort_out(film, g.get("rows") or [])
    return [f"{r['id'] or '-'} {clock(r['t'])} {r['check']}: {r['what'][:160]}" for r in stop]


# ---------------------------------------------------------------------------------------------------- the lock in the render scripts
def job_of(project):
    """the film job this project belongs to, or None (a test, a kit, a loose project)"""
    for d in list(Path(project).resolve().parents)[:3]:
        j = jload(d / "RUN.json")
        if j:
            return Film(d) if j.get("job") == "film" else None
    return None


def before_join(project):
    """called by every render script before it joins a whole film: stops when the look is open. -> the film job, or None (a test, a kit)"""
    film = job_of(project)
    if not film or not film.shots():
        return None
    miss = look_open(film)
    if miss:
        sys.exit("NOT JOINED: the scenes are filmed, the film is not put together while something is open:\n  " + "\n  ".join(miss[:12]) + ("\n  ..." if len(miss) > 12 else "") +
                 "\nThen `run.py film --dir .` (or this command again: what is filmed is kept)")
    return film


def held(film, name):
    """where a copy to send may land: in out/held/, whatever was asked for"""
    if not film:
        return Path(name)
    film.held.parent.mkdir(parents=True, exist_ok=True)
    return film.held


def joined(film, out):
    """a render script of its own (rented host, finish_film.py) has made the whole film: `run.py review` goes on from there, the copy to send waits in out/held/"""
    out = Path(out)
    if not film or not out.exists() or out.resolve() != film.final.resolve():
        return
    film.held.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out, film.held)
    film.save(film=dict(at=time.time(), prints=film.prints(), size=out.stat().st_size, mix=None))
    print(f"the film waits in {film.held}: next run.py review --dir {film.d}", flush=True)


# ---------------------------------------------------------------------------------------------------- film
def mix_of(film):
    """(the newest mix with its receipt, why not)"""
    L = [m for m in (film.build / "mix.wav", film.d / "audio" / "mix.wav") if m.exists()]
    if not L:
        return None, "no mix (build/mix.wav): steps/4-build.md, the sound"
    m = max(L, key=lambda p: p.stat().st_mtime)
    if not Path(f"{m}.audio.json").exists():
        return None, f"{m.name} has no receipt: mix_audio.py mix refused it (the voice is covered, sounds rattle, or a source is missing). Mix again and read its last lines"
    c = cues_of(film)
    if c and c.stat().st_mtime > m.stat().st_mtime + 1:
        return None, f"{c.name} is newer than {m.name}: mix again"
    late = [f.name for f in sheets_of_cues(film) if c and f.stat().st_mtime > c.stat().st_mtime + 1]
    if late:
        return None, f"{', '.join(late)}: newer than {c.name}. shotbook.py cues, then mix again"
    try:                                                  # known before the minutes of filming, not after them
        import recorded_audio
        recorded_audio.verify(m)
    except (ValueError, KeyError, TypeError) as e:
        return None, f"{m.parent.name}/{m.name}: {e}. Mix straight to that file (mix_audio.py mix --out {m.parent.name}/{m.name}); a mix that is copied takes its {m.name}.audio.json with it"
    return m, ""


def film_it(film, say=print, more=()):
    miss = look_open(film)
    m, why = mix_of(film)
    if miss or why:
        say("NOT FILMED:\n  " + "\n  ".join(miss[:12] + ([why] if why else [])))
        return 1
    import sound_dna                                      # is music used as on the channel? Said before the minutes of filming, a stop only when it is far off
    near, far = sound_dna.before_film(m, film.d)
    say("\n".join(near))
    if far:
        say("NOT FILMED, the sound is far from the channel (R28, references/sound-design.md):\n  " + "\n  ".join(far) + f"\n  Mix again. Right for this film all the same: `- {sound_dna.FAR} film: why` in {film.review / 'DISMISSED.md'}")
        return 1
    film.out.mkdir(parents=True, exist_ok=True)
    if film.drawn:
        import drawn_road
        now, was = film.prints(), ((film.load().get("film") or {}).get("prints") if film.final.exists() and "--fresh" not in more else None)
        code = drawn_road.make(film, m, None if was is None else [i for i in now if was.get(i) != now[i]])
        return _filmed(film, m, code, say)
    tl = jload(film.build / "timeline.json", {}) or {}
    lk = film.style / "look.json"
    args = ["fast_render.py", film.project, "--out", film.project / "renders", "--audio", m, "--final", film.final, "--send", film.held, "--fade", tl.get("fade", 0), "--black", tl.get("black", 0),
            *(["--look", lk] if lk.exists() else []), *more]
    r = subprocess.run([sys.executable, "-X", "utf8", str(S / args[0]), *map(str, args[1:])], cwd=film.d, stdin=subprocess.DEVNULL, creationflags=NOWIN, env=dict(os.environ, PYTHONPATH=os.pathsep.join([str(S), str(HERE)])))
    return _filmed(film, m, r.returncode, say)


def listened(film, say):
    """the sounds of the film beside its pictures (hear.py film): a page for whoever looks at it. It warns and never stops anything, whatever happens to it"""
    try:
        c = cues_of(film)
        key = c and [print_of(film.final), print_of(c)]
        if not c or film.load().get("heard") == key and (film.review / "HEARD.md").exists():
            return
        say("listening to every sound beside its picture (a minute or two, it stops nothing) ...")
        stems = next((d for d in (film.build / "stems", film.d / "audio" / "stems") if (d / "sfx.wav").exists()), None)
        code, text, _ = run(film, "heard", ["hear.py", "film", film.final, "--cues", c, "--sounds", film.d / "audio" / "sfx", *(["--stems", stems] if stems else []), "--out", film.review, "--most", 200], 480)
        L = [x for x in text.splitlines() if x.startswith(("HEARD:", "the listening models")) or "sounds were listened to in" in x]
        say("\n".join(L) if L and not code else f"HEARD: nobody listened this time ({(text.strip().splitlines() or ['no answer'])[-1][:160]}). Nothing depends on it")
        if L and not code and not any("goes on there" in x for x in L):
            film.save(heard=key)
    except Exception as e:                                                       # noqa: BLE001
        say(f"HEARD: nobody listened this time ({type(e).__name__}: {e}). Nothing depends on it")


def _filmed(film, m, code, say):
    if code or not film.final.exists():
        return code or 1
    if not film.held.exists() or film.held.stat().st_mtime < film.final.stat().st_mtime - 1:
        film.held.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(film.final, film.held)
    film.save(film=dict(at=time.time(), prints=film.prints(), size=film.final.stat().st_size, mix=m.stat().st_mtime))
    listened(film, say)
    say(f"FILMED: {film.final}. Next: run.py review --dir . (it is not to be shown yet)")
    return 0


# ---------------------------------------------------------------------------------------------------- review
def print_of(f):
    s = f.stat()
    return f"{s.st_size}:{int(s.st_mtime)}"


def review(film, say=print, everything=False):
    """-> number of open stops of the programs + open findings of the reviewer"""
    if not film.final.exists():
        say(f"no film yet ({film.final}): run.py film --dir .")
        return 1
    g, now, pf = film.load(), film.prints(), print_of(film.final)
    if (g.get("film") or {}).get("prints") != now:
        say("the scenes changed after the film was made: run.py film --dir . first")
        return 1
    old = {} if everything else g.get("review") or {}
    new = [i for i in now if (old.get("prints") or {}).get(i) != now[i]]
    rows = old.get("rows") or []
    if old.get("film") != pf:
        few = bool(old) and len(new) <= len(now) // 3
        say(f"review: {len(new)} scenes to look at" + (", the others are as they were reviewed" if few else ""))
        ask = new if few else list(now)
        if few and not seen_all(film):                                            # the page before this one was never answered: its scenes are asked again
            ask = [i for i in now if i in set(new) | set(old.get("ask") or [])]
        J = judged(film)
        if J and not everything:                                                 # somebody has read the finished film: from now on only what somebody can see to be another picture, and what was asked for
            wanted = {x["scene"] for x in found_before(film)}
            ask = [i for i in now if i not in J or i in wanted and J[i] != now[i] or J[i] != now[i] and looks_other(film, i, J[i])]
        again = old.get("tried") == [pf, now]                                    # only its checks are run once more: the page and the answers stay
        # somebody still reads the stills: they keep their page, the checks run beside them, and the page of the film comes after the repairs
        a = g.get("asked") or {}
        reads = bool(a.get("still") and not seen_all(film) and (film.review / "ASK.md").exists() and time.time() - a.get("at", 0) < 1200)
        if ask and not again and not reads:
            (film.review / "ASK.md").unlink(missing_ok=True)                      # the page of the film before: while the checks run nobody may give it to a reviewer
        rows = [r for r in rows if few and r.get("by") == "motion" and r["id"] in now and r["id"] not in new] + all_of(film, review_tools(film, new, few), say)
        whole = not any(r.get("lost") for r in rows)                              # a check that was stopped half way: the next `review` runs them again
        if reads:
            stop, hints, off = sort_out(film, rows)
            tell(film, "REVIEW", stop, hints, say, len(off))
            say(f"\nThe reader of the stills has not answered yet ({film.review / 'ANSWERS.md'}). Repair what they find together with the list above, once, then run.py look, film, review: the page of the finished film comes then")
            return len(stop) + 1
        g = film.save(review=dict(at=time.time(), film=pf if whole else None, prints=now if whole else old.get("prints") or {}, rows=rows, ask=old["ask"] if again else ask, tried=[pf, now]))
        if ask and not again:
            page(film, ask, say, control=all(i in J for i in ask))
            film.save(rounds=g.get("rounds", 0) + 1)
        elif not ask and J:
            say("No reader is needed: nothing that changed can be seen, and nothing was asked for")
    stop, hints, off = sort_out(film, rows)
    tell(film, "REVIEW", stop, hints, say, len(off))
    if g := re.search(r"(?ms)^REMARK common ground: .*?(?=^\S|\Z)", read(film.review / "checks" / "fingerprint.txt")):
        say("\n" + g[0].rstrip())
    miss = answers(film)
    if miss:
        say("\nTHE REVIEWER\n  " + "\n  ".join(miss[:30]))
        if musts(film):
            say("Repair them in one round, then run.py look, film, review. One that is wrong: `- no-fault SCENE: why (picture.jpg)` in DISMISSED.md\n"
                "Leave the lines marked small, and every scene that nobody named: each scene you touch is read again" +
                (f". {film.load().get('rounds', 0)} readers have seen the finished film: what is true, small and not worth another round may stay in {STAY} scenes, `- known-fault SCENE: what and why`" if film.load().get("rounds", 0) >= ROUNDS else ""))
    if not stop and not miss:
        say("Nothing is open. Next: run.py release --dir .")
    return len(stop) + len(miss)


def said(film):
    """what the reviewer wrote: [{scene, t, must, what, todo}]"""
    return [dict(scene=i, t=t, must=lv.upper() == "MUST", what=what, todo=todo) for i, t, lv, what, todo in
            re.findall(r"^\W*(\w+)\s*\|\s*([\d:.]+|-)\s*\|\s*(MUST|small)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*$", read(film.review / "ANSWERS.md"), re.M | re.I)]


def small_ones(film, take=True):
    """what readers called `small`, which nobody has to repair: kept over all rounds, so that `release` can say it. [(the finding, was its scene changed after it?)]"""
    g, now = film.load(), film.prints()
    kept = g.get("small") or []
    if take and seen_all(film):
        was, have = (g.get("asked") or {}).get("prints") or {}, {(x["scene"], x["t"], x["what"]) for x in kept}
        new = [dict(x, print=was.get(x["scene"])) for x in said(film) if not x["must"] and (x["scene"], x["t"], x["what"]) not in have]
        if new:
            kept = kept + new
            film.save(small=kept)
    return [(x, x["scene"] in now and now[x["scene"]] != x.get("print")) for x in kept if x["scene"] in now or x["scene"].lower() == "film"]


def small_told(film, say):
    """for `release`: the user hears of them from us, not from the film"""
    L = small_ones(film)
    if L:
        say("A reader noticed this too and called it small. Look at each picture now: what is still so, say it with the film, or repair it first:\n  " +
            "\n  ".join(f"{x['scene']} {x['t']}: {x['what'][:200]}" + ("   (its scene was changed since: perhaps gone)" if changed else "") for x, changed in L[:20]) + (f"\n  ... and {len(L) - 20} more in {film.state}" if len(L) > 20 else ""))


def seen_all(film):
    ask = film.load().get("asked") or {}
    m = re.search(r"SEEN\s+(\d+)\s+sheets?,\s*(\d+)\s+scenes?", read(film.review / "ANSWERS.md"), re.I)
    return bool(ask and m and int(m[1]) >= ask["sheets"] and int(m[2]) >= ask["scenes"])


EYE = (.08, .35, .65, .93)                             # of a scene: the pictures by which it is known again


def eye_of(film, print_):
    return film.review / "eye" / f"{print_}.npy"


def eyes(film, ids):
    """{scene: four tiny pictures of it in the finished film}"""
    import numpy as np
    at = {i: (a, b) for i, a, b in film.shots()}
    P = pictures_at(film.final, [at[i][0] + (at[i][1] - at[i][0]) * k for i in ids for k in EYE], 96, 54)
    return {i: np.stack([np.asarray(p if p is not None else np.zeros((54, 96, 3), np.uint8), np.uint8) for p in P[n * len(EYE):(n + 1) * len(EYE)]]) for n, i in enumerate(ids)}


def judged(film):
    """{scene: its print} of what a fresh reader has seen in the finished film and answered to the end"""
    g = film.load()
    ask, J = g.get("asked") or {}, g.get("judged") or {}
    if ask and not ask.get("still") and seen_all(film) and any(J.get(i) != p for i, p in (ask.get("prints") or {}).items()):
        J = J | ask["prints"]
        film.save(judged=J)
    return J


def looks_other(film, i, print_):
    """is the scene another picture than the one that was judged? A new page, a file made again or a set that was touched can leave every picture as it was (47 of 53 scenes were read again for one table)"""
    import numpy as np
    f = eye_of(film, print_)
    if not f.exists():
        return True
    d = np.abs(np.load(f).astype(int) - eyes(film, [i])[i].astype(int)).max(-1)
    return bool((d > 16).mean((1, 2)).max() > .004)


def musts(film):
    """every MUST that is not judged wrong: of the last answers, and of earlier ones whose scene has not changed since"""
    st = film.load()
    all_ = [*(st.get("left") or []), *(x for x in said(film) if x["must"])]
    used, gone = dict(st.get("no_fault") or {}), set()
    for d, ok in dismissed(film):                             # a line answers what was found when it was written: what a later reader finds in the same scene needs its own
        if ok is True and (m := re.search(r"-\s*no-fault\s+(\w+)", d, re.I)):
            its = {_key(x["what"]) for x in all_ if x["scene"].lower() == m[1].lower()}
            if its:
                gone |= {(m[1].lower(), k) for k in its & set(used.setdefault(_key(d), sorted(its)))}
    if used != (st.get("no_fault") or {}):
        film.save(no_fault=used)
    stay = known_scenes(film) if st.get("rounds", 0) >= ROUNDS else []
    return [x for x in all_ if (x["scene"].lower(), _key(x["what"])) not in gone and x["scene"].lower() not in stay]


ROUNDS, STAY = 2, 3


def known_scenes(film):
    """every fresh reader finds something: after the second one that saw the finished film, three scenes at most may keep what is true and is not repaired. `release` says it with the film"""
    L = [m[1].lower() for x in known_faults(film) if (m := re.match(r"(\w+)\s*:\s*\S+(?:\s+\S+){3}", x))]
    ids = {i.lower() for i, *_ in film.shots()} | {"film"}
    return list(dict.fromkeys(i for i in L if i in ids))[:STAY]


def _key(text):
    return hashlib.sha1(" ".join(str(text).lower().split()).encode()).hexdigest()[:10]


def found_before(film):
    """what the next page has to ask again: every open MUST, and what the last page asked about when nobody answered it"""
    before, last = musts(film), film.load().get("asked") or {}
    return before + ([x for x in last.get("again") or [] if x not in before] if last and not seen_all(film) else [])


def pictures_at(video, times, w, h, fps=30):
    """the pictures of a film at these seconds, small: one short read each, six side by side (one long read of neighbours was seven times slower)"""
    from PIL import Image

    def one(t):
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{max(0, round(t * fps) - .5) / fps:.4f}", "-i", str(video), "-frames:v", "1", "-an",
                            "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdin=subprocess.DEVNULL, capture_output=True, creationflags=NOWIN)
        return Image.frombytes("RGB", (w, h), r.stdout[:w * h * 3]) if len(r.stdout) >= w * h * 3 else None
    with ThreadPoolExecutor(6) as ex:
        return list(ex.map(one, times))


def stills_at(film, pics, w, h):
    """pictures of the scenes without a film: [(scene, its start, film second)] -> small pictures"""
    if film.drawn:
        import drawn_road
        return drawn_road.stills(film, [t for _, _, t in pics], w, h)
    from PIL import Image
    want, out = {}, []
    for i, a, t in pics:
        want.setdefault(i, []).append(round(t - a, 2))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        r = subprocess.run([sys.executable, "-X", "utf8", str(S / "look.py"), "stills", str(film.project), *(f"{i}@{','.join(f'{t:g}' for t in ts)}" for i, ts in want.items()), "--out", str(Path(tmp) / "all.jpg"), "--full", tmp, "--jpg"],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
        for i, a, t in pics:
            f = Path(tmp) / f"{i}_{round(t - a, 2):g}.jpg"
            out.append(Image.open(f).convert("RGB").resize((w, h), Image.LANCZOS) if f.exists() else None)
    if not any(out):
        raise RuntimeError(f"no stills for the reviewer: {(r.stdout + r.stderr).strip()[-300:]}")
    return out


ONLY = """This film has been read from end to end by somebody like you, and repaired. You are asked two things and no third:

- **Gone?** Is every fault that is listed below really gone?
- **Broken by the repair?** Does one of these scenes now show something cut off, floating, covered, empty, unreadable, doubled or flickering, a picture that contradicts its words, or a seam to the scene before or after it?"""


def page(film, ids, say=print, still=False, control=False):
    """review/ASK.md and its sheets: pictures of the scenes that nobody has seen as they are now, with their words, and the questions. still: before the film is made. control: all of them were
    judged in the finished film before: only whether the repair worked is asked. Without that every fresh pair of eyes found six new things, nine times in a row"""
    from PIL import Image, ImageDraw
    import look as look_
    small_ones(film)                                                             # the answers of before are moved away below
    before, scenes, now = found_before(film), {i for i, *_ in film.shots()}, film.prints()
    known = {} if still or film.drawn else {i for i, p in seen_still(film).items() if p == now.get(i)}         # judged as stills: of these only how they begin and end
    heard = {}
    for n, t, *_ in jload(cues_of(film), []) if cues_of(film) else []:
        i = next((i for i, a, b in film.shots() if a - .05 <= t < b - .05), None)
        heard.setdefault(i, []).append(f"{clock(t)} {str(n).replace('_', ' ')}")
    again, left = [x for x in before if x["scene"] in set(ids) or x["scene"] not in scenes], [x for x in before if x["scene"] in scenes and x["scene"] not in set(ids)]
    tl = {str(x.get("id")): x for x in (jload(film.build / "timeline.json", {}) or {}).get("shots", [])}
    S_, w, h = [x for x in film.shots() if x[0] in set(ids)], 480, 270
    fold = film.review / "ask"
    shutil.rmtree(fold, ignore_errors=True)
    fold.mkdir(parents=True)
    pics = []
    for i, a, b in S_:
        n = max(2, min(8, round((b - a) * 1.5)))
        pics += [(i, a, a + .04), (i, a, b - .07)] if i in known else [(i, a, a + .12 + (b - a - .3) * k / max(1, n - 1)) for k in range(n)]

    if film.drawn:
        import drawn_road
    sheets, cols, per, say_at = [], 4, 24, drawn_road.spoken(film) if film.drawn else look_.spoken(film.project)
    if film.drawn and not still:                                                 # acting is judged on four pictures a second: the sheets of drawn.py motion
        sheets, pics = drawn_road.sheets(film, [i for i, *_ in S_]), []
        if not sheets:
            raise RuntimeError(f"no sheets in {film.review / 'motion'}: drawn.py motion {film.d}")
    films = [] if not pics else stills_at(film, pics, w, h) if still else pictures_at(film.final, [p[2] for p in pics], w, h)
    row = h + 24 + 22                                                            # the picture, its numbers above, the words of its second below
    for k in range(0, len(pics), per):
        part = list(zip(pics, films))[k:k + per]
        im = Image.new("RGB", (cols * w, -(-len(part) // cols) * row), "#222")
        d = ImageDraw.Draw(im)
        for n, ((i, a, t), f) in enumerate(part):
            x, y = n % cols * w, n // cols * row
            if f is not None:
                im.paste(look_.under(f, say_at(i, t - a), 14), (x, y + 24))
            d.text((x + 6, y + 3), f"{i}   {clock(t)}   +{t - a:.1f}", fill="#fff", font=look_._font(16))
        out = fold / f"sheet_{len(sheets) + 1:02d}.jpg"
        im.save(out, quality=88)
        sheets.append((out, list(dict.fromkeys(p[0] for p, _ in part))))
    beside, vids = "", [] if control else channel_videos(film)
    if vids:
        try:
            import empty_share
            beside = fold / "beside.jpg"
            Path(drawn_road.beside(film, [str(v) for v in vids], still) if film.drawn else empty_share.beside(film.project, [str(v) for v in vids], [(i, 0) for i, *_ in film.shots()], **({} if still else {"video": str(film.final)}))).replace(beside)
            if still and not film.drawn:                                         # `look` has just named that file: it stays where it was too
                shutil.copy2(beside, film.project / "audit" / "beside.jpg")
        except Exception as e:                                                   # noqa: BLE001
            beside = ""
            say(f"note: the channel could not be laid beside it ({type(e).__name__}: {str(e)[:120]})")
    try:
        import rulebook
        Q = rulebook.questions()
    except Exception:                                                            # noqa: BLE001
        Q = [("R41", "You see one frame for one second: do you know what the sentence says?"), ("R39", "Does anything that stands still lean to one side?")]
    if film.drawn:
        Q = [q for q in Q if q[0] in drawn_road.ASK] + drawn_road.QUESTIONS
    g, rel = film.load(), lambda f: Path(f).relative_to(film.d).as_posix()
    hints = [r for r in (g.get("look") or {}).get("rows", []) + (g.get("review") or {}).get("rows", []) if r["id"] in set(ids) and r["check"] not in MAKERS]
    L = ["# What a viewer sees", "",
         "You have not seen how this film was made. Judge what somebody sees at normal speed. Open every sheet below; over each picture stand its scene, its second in the film and its second in the scene; under it what the voice says at that second, the present word yellow."
         " Open only what this page names: the other files of the folder hold what the maker and people before you think, and you are here because you do not know it."
         + (" These are stills: the film itself is not made yet." if still else ""),
         f"Made {time.strftime('%H:%M')}" + (" from the scenes as they stood then." if still else f" from the film of {time.strftime('%H:%M', time.localtime(film.final.stat().st_mtime))}."),
         *([f"{len([i for i, *_ in S_ if i in known])} scenes stand here with their first and their last picture only; somebody has judged the rest of them. Does each one begin whole and end finished? Look at the finished film (`{rel(film.final)}`) wherever you doubt."] if known else []),
         *([f"`{rel(beside)}`: ten pictures of the channel (left) beside ten of this film (right). The right side has to look as if the same people had made it, and as well."] if beside else []),
         *([f"`{'`, `'.join(rel(f) for f in blind)}`: pictures of one channel, says the maker. One that does not belong there by the way it is made is a finding (another subject is no reason): `film | - | MUST | picture 4 of kit_blind_1.jpg: ... | ...`."]
           if not known and not control and (blind := sorted(film.review.glob("kit_blind_*.jpg"))) else []),
         *(["", "## What you are asked", "", ONLY] if control else
           ["", "## Ask of every scene. To the first one the answer has to be yes, to all others no; everything else is a finding", ""] + [f"- **{k}** {q}" for k, q in Q]), "", "## The sheets", ""] + \
        [f"- `{rel(f)}`: {', '.join(i)}" for f, i in sheets] + \
        (["", "## Here the maker says a check is wrong. Is it? A bad excuse is a MUST", ""] + [f"- **{i}** {x}" for i, x in excuses] if (excuses := excused(film, [i for i, *_ in S_])) else []) + \
        (["", "## Found the last time: is it gone?", "", "Somebody before you asked for these changes. Say it when one is still wrong; do not ask for the opposite because you would have done it another way.", ""] + [f"- {x['scene']} {x['t']}: {x['what']}" for x in again] if again else []) + ["", "## What is said, and what is heard", ""] + \
        (["Behind `heard` stand the sounds and their seconds. A crash where nothing breaks, a pen where nobody writes, a sound with nothing to see at its second: a finding.", ""] if heard else []) + \
        [f"- **{i}** {clock(a)}-{clock(b)}: {' '.join(str(tl.get(i, {}).get('line') or tl.get(i, {}).get('text') or '').split())}" + (f"  heard: {', '.join(heard[i])}" if i in heard else "") + "".join(list(dict.fromkeys(f"  [a program asks you to look: {clock(r['t']) + ' ' if r['t'] is not None else ''}{r['what'][:120] if r['check'] in LOOK_AT else r['check'] + ', ' + r['what'][:90]}]" for r in hints if r["id"] == i))[:3]) for i, a, b in S_] + \
        ["", "## Your answer", "", f"Write `{rel(film.review / 'ANSWERS.md')}`, nothing else. One line for each thing a viewer notices, worst first:", "",
         "    scene | film second | MUST or small | what a viewer sees | what to do", "",
         "MUST = a fault of the list that is still there, or something the repair broke. Anything else you notice is `small`, three lines at most, and stays as it is. Nothing to say is a good answer." if control else
         "MUST = it is seen at normal speed. small = you had to look twice (six at most). No praise, no taste, nothing that is not in the picture at that second. Something about the whole film: `film | - | MUST | ...`.",
         f"The last line, always: `SEEN {len(sheets)} sheets, {len(S_)} scenes`, when you have opened every one of them."]
    (film.review / "ASK.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    a = film.review / "ANSWERS.md"
    if a.exists():
        (film.review / "before").mkdir(exist_ok=True)
        a.replace(film.review / "before" / f"ANSWERS_{time.strftime('%m%d_%H%M%S', time.localtime(a.stat().st_mtime))}.md")
    if not still:
        import numpy as np
        (film.review / "eye").mkdir(exist_ok=True)
        for i, e in eyes(film, [i for i, *_ in S_]).items():
            np.save(eye_of(film, now[i]), e)
    film.save(asked=dict(sheets=len(sheets), scenes=len(S_), at=time.time(), again=again, still=still, prints={i: now[i] for i, *_ in S_}), left=left)
    say(f"FOR A FRESH REVIEWER (somebody who built nothing here), this one sentence and nothing else:\n  Read {film.review / 'ASK.md'} and do what it says.      ({len(sheets)} sheets, {len(S_)} scenes)")


def answers(film):
    """what the reviewer said that is still open: a MUST is closed when its scene is made again and seen again, or by `- no-fault SCENE: why (picture.jpg)` in DISMISSED.md"""
    ask = film.load().get("asked")
    if not ask:
        return ["no page for the reviewer yet: run.py review"]
    out = [] if seen_all(film) else [f"{film.review / 'ASK.md'} is not answered to the end (ANSWERS.md, last line `SEEN {ask['sheets']} sheets, {ask['scenes']} scenes`): a fresh reviewer gets it"]
    return out + [f"MUST {x['scene']} {x['t']}: {x['what']} -> {x['todo']}" for x in musts(film)]


# ---------------------------------------------------------------------------------------------------- release
def why_not(film):
    """[] = the film may go to the user"""
    g = film.load()
    if not film.final.exists() or not film.held.exists():
        return ["no finished film in out/held/: run.py film"]
    out = look_open(film)
    f, r = g.get("film") or {}, g.get("review") or {}
    if f.get("prints") != film.prints():
        out.append("the film is older than its scenes: run.py film")
    m, why = mix_of(film)
    if why:
        out.append(why)
    elif f.get("mix") and m.stat().st_mtime > f["mix"] + 1:
        out.append("the sound was mixed again after the film was joined: run.py film")
    if r.get("film") != print_of(film.final):
        out.append("nobody has reviewed the film as it is now: run.py review")
        return out
    stop, _, _ = sort_out(film, r.get("rows") or [])
    out += [f"{x['id'] or '-'} {clock(x['t'])} {x['check']}: {x['what'][:160]}" for x in stop]
    return out + answers(film)


def release(film, say=print, as_is=None, more=()):
    """`more`: what run.py itself found open. as_is: the user's own words that they want the film with what is open"""
    miss = why_not(film) + list(more)
    gone = [m for m in miss if m.startswith("no finished film")] or [] if film.held.exists() else ["no film"]
    if miss and (gone or not as_is):
        say(f"NOT RELEASED, {len(miss)} open:\n  " + "\n  ".join(miss[:30]) + "\nThe film stays in out/held/ and is not shown. The user wants it as it is, all the same: run.py release --as-is \"their words\" (theirs, never yours. Nobody there to ask: steps/5, `known-fault`)")
        return 1
    to = film.out / SEND / f"{film.name}_1080p.mp4"
    to.parent.mkdir(parents=True, exist_ok=True)
    for f in to.parent.glob("*.mp4"):
        f.unlink()
    shutil.copy2(film.held, to)
    h = hashlib.md5(to.read_bytes()).hexdigest()
    film.save(released=dict(at=time.time(), file=str(to), md5=h, size=to.stat().st_size, as_is=as_is or "", open=miss))
    say(f"RELEASED: {to}  ({to.stat().st_size / 1e6:.0f} MB, md5 {h})")
    if miss:
        say("Say this with it, it is still open:\n  " + "\n  ".join(miss[:20]))
    if known := known_faults(film):
        say("Say this with it, it is true and was left:\n  " + "\n  ".join(known))
    small_told(film, say)
    return 0


def line(film):
    """one line for run.py status"""
    g = film.load()
    r = g.get("released")
    if r and Path(r["file"]).exists() and not why_not(film):
        return f"The film may be shown: {r['file']}"
    if film.held.exists():
        return "A film is there, it is held back: only a file in out/send/ may be shown (run.py release puts it there)"
    return ""
