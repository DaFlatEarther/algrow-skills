"""clock.py - which work the minutes of a job went to, written by the scripts themselves.

Every script of the skill adds two short lines to CLOCK.jsonl in the job folder (the one with RUN.json): one when it starts, one when it ends.
priority.apply() starts it, so no script has to do anything; one that does several kinds of work names them:

    import clock
    clock.auto("filming")                               # the whole run of this script is this kind
    with clock.span("downloads", "6 videos"): ...       # a part of it

Kinds: downloads, looking, building, pictures, filming, checks, waiting. `run.py status` and RUN_REPORT.md show the table. The folder is found from the
paths on the command line, then from the working folder upwards, or from VSR_JOB. Nothing here ever stops a script or prints.
A start without an end is a run that was cut off (a time limit, a closed window): the table names those too."""
import atexit
import contextlib
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path

FILE = "CLOCK.jsonl"
KINDS = ("downloads", "looking", "building", "pictures", "filming", "checks", "waiting")
# script -> kind, or {first words of its command: kind, "": the rest}
WHAT = {
    "analyze.py": {"channel start": "downloads", "channel pick": "downloads", "channel fetch": "downloads", "channel sweep": "downloads", "channel all": "downloads",
                   "pack init": "building", "pack sync": "building", "pack merge": "building", "pack starter": "building", "pack waves": "building", "pack groups": "looking",
                   "pack reel": "filming", "pack material": "pictures", "pack sheet": "checks", "done": "checks", "": "looking"},
    "source.py": {"yt": "downloads", "": "pictures"}, "source_queue.py": "pictures", "normalize_clips.py": "pictures", "reframe.py": "pictures", "asset_check.py": "pictures",
    "picture_check.py": "pictures", "library.py": "pictures", "web_capture.py": "pictures", "real_assets.py": "pictures", "real_posts.py": "pictures", "material_set.py": "pictures",
    "cutout.py": "pictures", "yt_fast.py": "downloads", "reap_channel.py": "downloads", "fingerprint.py": "looking", "transitions_find.py": "looking", "transitions_pairs.py": "looking",
    "look.py": {"strips": "looking", "": "filming"}, "prove.py": "filming", "fast_render.py": "filming", "local_render.py": "filming", "finish_film.py": "filming", "motion_blur.py": "filming",
    "pod_pipeline.py": "filming", "render_edl.py": "filming", "copies.py": "filming", "compare.py": {"prove": "filming", "device": "filming", "": "checks"}, "shotbook.py": "building", "hf_build.py": "building",
    "build_timeline.py": "building", "mix_audio.py": "building", "sfx_vary.py": "building", "sounds.py": {"find": "downloads", "": "building"}, "run.py": {"wait": None, "": "checks"},
}
_run = {}


def kind_of(argv):
    name = Path(argv[0]).name if argv else ""
    k = WHAT.get(name)
    if isinstance(k, dict):
        two = " ".join(argv[1:3])
        k = next((v for w, v in k.items() if w and (two == w or two.startswith(w + " "))), k[""])
        if k is None:
            return None
    return k or ("checks" if "check" in name or "gate" in name else None)


def job(argv=()):
    """the job folder this run belongs to, or None"""
    if os.environ.get("VSR_JOB"):
        return Path(os.environ["VSR_JOB"])
    seen = set()
    for a in [*argv, "."]:
        try:
            p = Path(str(a).split("=", 1)[-1] if a != "." and "=" in str(a) else a)
            if a != "." and not p.exists() and not p.parent.is_dir():
                continue
            if a != "." and str(p.parent) == "." and not p.exists():
                continue                                                   # a word, not a path
            for d in [p.resolve(), *list(p.resolve().parents)[:7]]:
                if d in seen:
                    break
                seen.add(d)
                if (d / "RUN.json").is_file():
                    if a != "." and '"finished"' in (d / "RUN.json").read_text(encoding="utf-8", errors="replace"):
                        break                                                  # a finished kit or film that is only read: its clock stands still
                    return d
        except (OSError, ValueError):
            continue
    return None


def put(d, row):
    try:
        with open(Path(d) / FILE, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass


def auto(kind=None):
    """the run of this script, from now to its end. Only the script somebody started counts, not the helpers it starts itself"""
    try:
        if _run:
            if kind and kind != _run["kind"]:
                _run["kind"] = kind
                put(_run["dir"], dict(i=_run["i"], kind=kind))
            return
        if os.environ.get("VSR_CLOCK"):
            return
        k, d = kind or kind_of(sys.argv), job(sys.argv[1:])
        if not k or not d:
            return
        what = " ".join([Path(sys.argv[0]).name] + [Path(x).name if "/" in x or "\\" in x else x for x in sys.argv[1:]])[:400]
        _run.update(i=uuid.uuid4().hex[:8], kind=k, dir=d)
        os.environ["VSR_CLOCK"] = _run["i"]
        put(d, dict(i=_run["i"], kind=k, what=what, a=round(time.time(), 1)))
        atexit.register(lambda: put(d, dict(i=_run["i"], b=round(time.time(), 1))))
    except Exception:                                                      # noqa: BLE001
        pass


@contextlib.contextmanager
def span(kind, what=""):
    """a part of a script that is another kind of work than the rest"""
    t = time.time()
    try:
        yield
    finally:
        note(kind, what, t)


def note(kind, what, a, b=None):
    """a stretch of time that is over: from a (seconds since 1970) until now, or until b"""
    try:
        d, b = _run.get("dir") or job(sys.argv[1:]), b or time.time()
        if d and b - a > .5:
            put(d, dict(i=uuid.uuid4().hex[:8], kind=kind, what=str(what)[:400], a=round(a, 1), b=round(b, 1)))
    except Exception:                                                      # noqa: BLE001
        pass


def rows(d):
    """[{kind, what, a, b (None: it never ended)}]"""
    out = {}
    f = Path(d) / FILE
    for x in f.read_text(encoding="utf-8", errors="replace").splitlines() if f.exists() else []:
        try:
            r = json.loads(x)
            out.setdefault(r["i"], {}).update(r)
        except (ValueError, KeyError, TypeError):
            continue
    return sorted((r for r in out.values() if "a" in r and "kind" in r), key=lambda r: r["a"])


def together(spans):
    """seconds covered by at least one of the spans"""
    n, end = 0.0, float("-inf")
    for a, b in sorted(spans):
        n, end = n + max(0.0, b - max(a, end)), max(end, b)
    return n


def table(d, start, stop=None):
    """[(kind, minutes on the clock, minutes added up over all agents, runs, the longest run)] from the first second of the job to `stop`,
    with the time in which no script ran as `thinking and writing`; and the runs that never ended"""
    stop = stop or time.time()
    R, by, cut = rows(d), {}, []
    for r in R:
        if r.get("b") is None:
            if stop - r["a"] > 3600 or r["kind"] == "checks":
                cut.append(r)
            continue
        a, b = max(start, r["a"]), min(stop, r["b"])
        if b > a:
            by.setdefault(r["kind"], []).append((a, b, r))
    out = []
    for k in sorted(by, key=lambda k: KINDS.index(k) if k in KINDS else 99):
        top = max(by[k], key=lambda q: q[1] - q[0])
        out.append((k, together([q[:2] for q in by[k]]) / 60, sum(q[1] - q[0] for q in by[k]) / 60, len(by[k]), f"{top[2].get('what', '')[:90]} ({(top[1] - top[0]) / 60:.1f})"))
    if out:
        busy = together([q[:2] for v in by.values() for q in v]) / 60
        out.append(("thinking and writing", max(0.0, (stop - start) / 60 - busy), None, None, "no script of the skill was running"))
    return out, cut


def films(d):
    """[(time, {effect ids})] of every run that filmed effects by name"""
    return [(r.get("b") or r["a"], set(re.findall(r"\b[A-Z]{1,3}\d{1,3}[a-z]?\b", r.get("what", "")))) for r in rows(d) if r.get("kind") == "filming"]


def split(d, a, b):
    """one stretch of the job in a line: `building 12, filming 20, checks 3, thinking and writing 41`"""
    t = table(d, a, b)[0]
    return ", ".join(f"{k} {m:.0f}" for k, m, *_ in t if m >= .5)


def lines(d, start, stop=None):
    """the table as markdown lines"""
    t, cut = table(d, start, stop)
    if not t:
        return []
    L = ["| kind of work | minutes on the clock | added up over all agents | runs | the longest run (min) |", "|---|---|---|---|---|"]
    L += [f"| {k} | {m:.1f} | {'' if s is None else f'{s:.1f}'} | {'' if n is None else n} | {w} |" for k, m, s, n, w in t]
    if cut:
        L += ["", f"{len(cut)} runs never ended (a time limit, a closed window, or still running): " + "; ".join(r.get("what", "?")[:60] for r in cut[-6:])]
    return L
