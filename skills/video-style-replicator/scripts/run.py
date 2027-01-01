#!/usr/bin/env python3
"""run.py - the checklist that drives a job from start to finish and proves every step was done.

The agent does not decide when a step is done: this script checks the files each step must leave behind, every
time it runs, and a job is finished only when `run.py finish` says FINISHED. A step that is not checked here does not
count. Nothing is trusted from memory or from a summary: delete a file and its step goes back to open.

    python run.py start --dir work/<slug> --job pack|film|both --ref URL_OR_FILE [--content ...] [--output 16:9,8min] [--effects 40|all]
                        [--music yes|no|FILES] [--no-awake] [--awake-hours 6]  # start also keeps the computer from sleeping (lib/awake.py) until finish
                        [--unattended]              # nobody is there to answer: the first-use questions (onboard.py) are not asked, their recommended answers hold and are noted
    python run.py look | film | review | release [--dir work/<slug>]   # a film, in this order (lib/gatekeeper.py): every check before filming, side by side | film what changed, only after a clean look |
                                                        # every check of the filmed film and the page for a fresh reviewer | nothing open: the film goes to out/send/, the only folder that may be shown
    python run.py rules [STEP|R12]                      # the rules: status prints those of the open step by itself (RULES.md)
    python run.py status  [--dir work/<slug>]          # every step: DONE / OPEN / WAIT, the minutes each took, the next thing to do.
                                                        # Never starts a browser: it shows the last browser check and its age
    python run.py check STEP [--dir ...]                # that step only, in detail: what is missing and the commands to run
    python run.py wait --minutes 6 --why "..."          # time in which nobody could work (a download, a queue): counted apart
    python run.py review [--dir ...] [--only D07,D12]   # pack: sheets for a reviewer who did not build the effects (lib/pack_verdicts.py)
    python run.py confirm STEP --how "..."              # steps that need the user (feasibility): how they were told
    python run.py waive STEP --user-said "..."          # skip a step ONLY when the user said so (their words, quoted)
    python run.py finish  [--dir ...]                   # names everything open in one pass; exit 0 only when every step is DONE. RUN_REPORT.md has it all
    python run.py more [--dir KIT_OR_FILM]              # a finished kit: what it holds, what waits, what films added. Then, when the user wants more of the channel:
                 --effects 10|all|D41 D45|F2:d07        # opens it for the next effects only; the finished ones are not filmed or reviewed again
                 --no "their words" | --undo            # the user does not want more (nobody asks again) | give up an update: the kit as it was before
    python run.py idea [--dir KIT_OR_FILM] "the user's words" [--like D07 D31] [--picture FILE] | --from LINK [--take X03 X07]     # an effect the channel never made, in the look of
                 --show D46 a.jpg b.jpg | --said D46 "their words" [--yes] | --drop D46 "why"     # the kit (lib/own_effects.py, references/new-effects.md). Alone: what is open
    python run.py music [--dir KIT_OR_FILM] [yes|no|FILES --said "their words"] [--this-film]     # does the user want music? For every film with the kit, or this one
                                                        # alone; can be changed at any time. Without an answer it shows the one that holds

Jobs
  pack  a channel or video -> a reusable HyperFrames style pack: every recurring device rebuilt as a composition,
        filmed beside its original, a review by somebody who did not build them, a reel. Guide: steps/1-pack.md
  film  a reference + new content -> a finished video that passed the check before the render, the gate and
        the by-eye review. Guides: steps/2-plan.md to steps/6-deliver.md. Eight steps; what each one asks for in detail still answers to `check NAME`
  both  the two at once: DIR/pack and DIR/film, the film already pointed at the pack. `status --dir DIR` shows both, with the
        minutes of each half. Plan, sources and sound of the film can start with the first device list; its scenes are built when the
        pack's main devices are proven (`main` in the list, `"priority": "main"` in the part).
  start --effects 40|all is the size of a pack: the most used ones, the rarer ones stay in BACKLOG.md. 40 is a setting, not a limit, and a finished
  kit can grow: it counts its films (style/films.json), and after the second one finish and status say to ask the user (lib/more_effects.py). Before the first film with a kit, start and status say to
  ask whether the user wants music (style/music.json, lib/music_answer.py). With music, finish writes out/DESCRIPTION.txt: the credits, ready for the
  video's description, and refuses a track without author, address or licence, or one that forbids a monetised video. The eight steps of a pack are
  lib/pack_gates.py; the older, finer questions (look, categories, proof scores, fidelity ...) still answer to `check NAME` as information.

Paths (relative to --dir unless absolute; change them with `start --set key=path`): reap, style, build, project,
audit, out, final, qa, review. `run.py status` prints them.

What the agent writes by hand (the script checks it, so it cannot be skipped):
  reap/effects.md       the list: `D07 | post_opener | VIDEO_ID@0:12.0-0:23.0 | 11.0 | what it is | main`, the most used first
  style/DNA.md          the channel as a whole, on one page
  style/parts/<ID>.json one file per effect: moment, box, trigger, needs, not when, call, look, assets (lib/pack_parts.py). `pack merge` makes
                        style.json, STYLE.md, BREAKDOWN.md, PROOF.md, ASSETS.md, COMPARE.md, BACKLOG.md and the README from them; status and finish run it
  style/sfx_map.json    the sound design ({"events": {sfx id: {...}}, "music_bed": {...}})
  style/review/round-N/ANSWERS.md   the reviewer's line per sheet: `run.py review` writes the sheets and the file
  style/proof/DISMISSED.md          a false alarm of the page check: `- D10 text-cut: why it is right`
  a film made without such a kit: reap/inventory/LABELS.md and CATEGORIES.md (lib/inventory_labels.py has the grammar)
  review/DISMISSED.md   one line per automatic flag judged false, with the image that was looked at:
                        `- halo 16.03: card fade-in, not a glow (look/chk_misc.jpg)` or `- part2 B3: ... (audit/part2/x.jpg)`
  review/ANSWERS.md     written by somebody who built nothing, from review/ASK.md (`run.py review` writes that page and its sheets): one line a finding; a MUST stays open until its
                        scene is made again and seen again
"""
import argparse
import builtins
import contextlib
import datetime as dt
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS / "lib"))
import awake
import clock
import computer
import drawn_mode
import engines
import film_fidelity
import first_use
import host
import more_effects
import own_effects
import music_answer
import pack_gates
import pack_parts
import recorded_audio
import voice_over
import pack_review
import pack_verdicts
import profile_file
import inventory_labels as IL  # noqa: E402
from computer import GET_HF, hyperframes_here
try:
    import priority
    priority.apply()
except Exception:
    pass

PY = sys.executable
S = 'python "$S"'   # $S = this scripts folder (printed by status), between quotes: its path can hold a space
_ROOTS = []         # the job folder this run speaks about


def plain(t):
    """commands are copied into a shell: the job's folder with / (Git Bash eats \\), and between quotes when it holds a space"""
    for d in _ROOTS:
        p = Path(d).as_posix()
        t = re.sub(re.escape(p) + r"[^\s\"',;:)\]]*", lambda m: m[0].replace("\\", "/"), t.replace(d, p))
        if " " in p:
            t = re.sub(r"(?<![\"'\w/])" + re.escape(p) + r"[^\s\"',;:)\]]*", lambda m: f'"{m[0]}"', t)
    return t


def print(*a, **k):                                                # noqa: A001
    builtins.print(*(plain(x) if isinstance(x, str) else x for x in a), **k)


DEFAULT_PATHS = {"reap": "reap", "style": "style", "build": "build", "project": "project", "audit": "project/audit",
                 "out": "out", "final": "out/final.mp4", "qa": "out/qa_gate/qa_gate.json", "review": "review"}
PLACEHOLDER = ("rebuild THAT look here", ">Main text<")



# ----------------------------------------------------------------------------------------------------------- state
def load(d):
    p = Path(d) / "RUN.json"
    if not p.exists():
        sys.exit(f"no {p}: start the job first -> python run.py start --dir {d} --job pack|film --ref ...")
    st = json.loads(p.read_text(encoding="utf-8"))
    st["dir"] = str(Path(d).resolve())      # the folder given now, never a stale or relative one from start
    _ROOTS[:] = [st["dir"]]
    profile_file.adopt(st)                  # a job that began before the first-use questions were answered takes the answers now
    return st


def save(d, st):
    p = Path(d) / "RUN.json"
    tmp = p.with_suffix(f".{os.getpid()}.tmp")                  # two agents may run run.py at once: never a half-written file
    tmp.write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8")
    for k in range(20):
        try:
            return tmp.replace(p)
        except PermissionError:                                 # Windows: somebody is reading it
            time.sleep(0.05)
    tmp.unlink(missing_ok=True)
    sys.exit(f"{p} cannot be written: is it open in another program?")


def P(st, key):
    p = Path(st["paths"][key])
    if key == "audit" and st["paths"][key] == DEFAULT_PATHS[key]:      # the audit folder follows `--set project=...`
        p = Path(st["paths"].get("project") or DEFAULT_PATHS["project"]) / "audit"
    return p if p.is_absolute() else Path(st["dir"]) / p


def mtime(p):
    return p.stat().st_mtime if p.exists() else 0.0


def newest(paths):
    return max((mtime(p) for p in paths), default=0.0)


def read(p):
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def jload(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def duration(p):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                             capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL).stdout.strip()
        return float(out)
    except Exception:
        return None


def changed_at(st, p):
    """when the CONTENT of a text file last changed. A script that writes the same page again gives it a new time, not a new content:
    RUN.json remembers the content's hash and the time it was first seen."""
    if not p.exists():
        return 0.0
    if p.suffix.lower() not in (".html", ".css", ".js", ".json", ".py"):
        return mtime(p)
    seen, now = st.setdefault("cache", {}).setdefault("content", {}), mtime(p)
    old = seen.get(str(p))
    if not old or old["mtime"] != now:
        sha = hashlib.sha1(p.read_bytes()).hexdigest()
        seen[str(p)] = old = dict(sha1=sha, mtime=now, since=min(old["since"], now) if old and old["sha1"] == sha else now)
    return old["since"]


def proof_is_current(st, dj, diff, comp):
    """the proof was made on this composition: by content when compare.py wrote it down, else by the time of the last change"""
    if not comp.is_file():
        return True
    if dj.get("scene_sha1"):
        return dj["scene_sha1"] == hashlib.sha1(comp.read_bytes()).hexdigest()
    return mtime(diff) >= changed_at(st, comp) - 1


def inv_state(st):
    """the inventory: (inventory.json, labels {gid: text}, entries, errors, outputs {device|preset|sfx: {id: [gids]}})"""
    inv = P(st, "reap") / "inventory"
    ij = jload(inv / "inventory.json")
    if not ij:
        return None, {}, {}, {}, {"device": {}, "preset": {}, "sfx": {}}
    labels = IL.parse_labels(read(inv / "LABELS.md"))
    ents, errs, outs = IL.resolve(labels, {g["id"]: g["n"] for g in ij["groups"]})
    return ij, labels, ents, errs, outs


CORE_MAX = "6 to 10"    # per BUILDER batch (parallel builders, 8 at most); the pack itself has no device cap: it covers every
                # distinct recurring device of the inventory, built in parallel batches, each proven against its reference


def proven(st, style, d):
    """a device whose proof was made on the composition as it is now: the clip and its strip (prove.py), or diff.json and side by side (compare.py)"""
    k = kit_of(st)
    if d["id"] in k.done:
        return True
    if d["id"] in k.page and k.page[d["id"]].is_file() and not k.filmed(d["id"]):
        return True
    f = style / "proof" / d["id"]
    dj = jload(f / "diff.json")
    return bool(dj) and (f / "side_by_side.mp4").exists() and proof_is_current(st, dj, f / "diff.json", style / "pack" / d.get("template", ""))


def no_music(st):
    """the user wants no music in any video (the answers of the first use), and nobody said otherwise for this kit"""
    return music_answer.holds(P(st, "style"), st)[0].get("answer") == "no"


def kit_of(st):
    """the files of the kit, read once in a run"""
    k = _KIT.get(st["dir"])
    if not k:
        k = _KIT[st["dir"]] = pack_gates.Kit(P(st, "style"), P(st, "reap"), st.setdefault("cache", {}), lambda p: changed_at(st, p), st.get("effects", "all"),
                                                *((lambda eff: more_effects.wanted(st, eff), more_effects.untouched(st, P(st, "style"))) if st.get("more") else ()))
        k.no_music = no_music(st)
    return k


_KIT = {}


def from_list(st):
    """a kit made from a list of effects (reap/effects.md, parts): the sweep, the inventory and the categories are not needed"""
    return pack_parts.list_file(P(st, "reap")).exists() or any((P(st, "style") / "parts").glob("*.json"))


def main_wave(st):
    """(ids of the devices that carry the channel, those of them not proven yet, ids of the rest not proven yet).
    A kit without `"priority": "main"` in style.json has one wave: ([], [], [...])"""
    style = P(st, "style")
    devs = (jload(style / "style.json") or {}).get("devices", [])
    todo = [d["id"] for d in devs if not proven(st, style, d)]
    main = [d["id"] for d in devs if str(d.get("priority", "")).lower() == "main"]
    return main, [i for i in todo if i in main], [i for i in todo if i not in main]


def c_backlog(st):
    """every device found is built at the same level: the parked ones are built too, until none is left"""
    if not (jload(P(st, "style") / "style.json") or {}).get("devices"):
        return ["waits for pack-init: no device list yet"], []
    built = {d["id"] for d in (jload(P(st, "style") / "style.json") or {}).get("devices", [])}
    left = sorted(backlog(st) - built)
    if not left or str(st.get("effects", "all")).isdigit() and len(built) >= int(st["effects"]):
        return [], []
    return [f"{len(left)} devices still parked in BACKLOG.md: {', '.join(left[:15])}{' ...' if len(left) > 15 else ''}. "
            f"Build them the same way (look, real content, proof, compare): the pack is finished only without them"], \
        [f"move the ids from BACKLOG.md into style.json in batches of {CORE_MAX} per parallel builder (pack sync), then run.py status: the rebuild / proof / reel / "
         f"compare steps open again for them",
         "only the user can stop early: run.py waive backlog --user-said \"<their words>\""]


def backlog(st):
    """device ids parked for a later round: `- ID: why later` lines in style/BACKLOG.md"""
    return set(re.findall(r"(?m)^\s*[-*]\s*([A-Za-z0-9_.-]+)\s*:\s*\S", read(P(st, "style") / "BACKLOG.md")))


def devices_of(st):
    """device ids: the pack's style.json first, else the devices step's style_report.json; plus every device the
    inventory labels name (a labelled device missing from style.json is still a device to build)"""
    sj = jload(P(st, "style") / "style.json")
    if sj and sj.get("devices"):
        ids, devs = [d["id"] for d in sj["devices"]], list(sj["devices"])
    else:
        rep = jload(P(st, "reap") / "style_report.json")
        ids = [d.get("id") for d in (rep or {}).get("devices", []) if d.get("id")]
        devs = (rep or {}).get("devices", [])
    later = backlog(st)
    for i, gs in inv_state(st)[4]["device"].items():
        if i not in ids and i not in later:
            ids.append(i)
            devs.append({"id": i, "groups": gs, "source": "inventory label"})
    return ids, devs


def sections(text, level="###"):
    """{heading first word: body} for markdown sections of one level"""
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(rf"^{level}\s+(\S+)", line)
        if m:
            cur = m.group(1).strip(":").upper()
            out[cur] = ""
        elif re.match(r"^#{1,%d}\s" % len(level), line):
            cur = None
        elif cur:
            out[cur] += line + "\n"
    return out


def dismissed(st):
    """lines of review/DISMISSED.md -> list of (text, evidence_ok)"""
    p = P(st, "review") / "DISMISSED.md"
    rows = []
    for line in read(p).splitlines():
        if not line.strip().startswith("-"):
            continue
        ev = __import__('gatekeeper').pictures_named(line)
        ok = any((Path(e) if Path(e).is_absolute() else Path(st["dir"]) / e).exists() or
                 (P(st, "review") / e).exists() for e in ev)
        rows.append((line, ok))
    return rows


def is_dismissed(rows, check, t=None, tag=None):
    for line, ok in rows:
        low = line.lower()
        if tag and tag.lower() not in low:
            continue
        if check and check.lower() not in low:
            continue
        if t is not None:
            nums = [float(x) for x in re.findall(r"(?<![\d.])(\d+\.\d+|\d+)(?![\d.])", line)]
            if not any(abs(n - t) <= 0.35 for n in nums):
                continue
        return ok
    return None


# ------------------------------------------------------------------------------ finish rules (RULES.md)
# measured by stills_check.py (rules / check / pack), judged by eye in the byeye sheet
def rules_left(text, dis, tags=lambda row: []):
    """the open blockers of a finish-rules table: a row is closed by a line `- <check> <seconds>: why (image)` (or a tag of
    the row: its number, its device) that names an existing image"""
    out = []
    for line in text.splitlines():
        m = re.match(r"^\|\s*(B\d+)\s*\|\s*(\d+):([\d.]+)\s*\|\s*([\w-]+)\s*\|\s*(.*?)\s*\|\s*$", line)
        if not m:
            continue
        n, t, check, detail = m.group(1), int(m.group(2)) * 60 + float(m.group(3)), m.group(4), m.group(5)
        got = [is_dismissed(dis, check, t=t)] + [is_dismissed(dis, check, tag=g) for g in tags((n, t, check, detail))]
        if True in got:
            continue
        out.append((n, t, check, detail, False in got))
    return out


def c_finish_pack(st):
    """every device obeys the finish rules on its own proof, before any film uses it: style/proof/FINISH.md"""
    style = P(st, "style")
    f, t = style / "proof" / "FINISH.md", read(style / "proof" / "FINISH.md")
    run = f"{S}/stills_check.py pack {style}"
    if not t:
        return [f"no {f}: {run}"]
    src = list((style / "pack" / "compositions").glob("*.html")) + list((style / "pack").rglob("*.py")) + \
        [style / "pack" / "theme.css"] + [h for r in (style, style / "pack") for h in r.glob("proof*/*/project/compositions/*.html")]
    late = sorted({p.stem for p in src if changed_at(st, p) > mtime(f) + 1})
    miss = [f"changed after proof/FINISH.md: {', '.join(late[:8])}{' ...' if len(late) > 8 else ''}: {run}"] if late else []
    m = re.search(r"finish rules: (\d+) of (\d+) devices measured", t)
    if not m or m.group(1) != m.group(2):
        n = re.search(r"NOT MEASURED: (.*)", t)
        miss.append(f"proof/FINISH.md: not every device was measured ({n.group(1)[:200] if n else 'run it again'})")
    dis = [(line, any((style / "proof" / e).exists() or (Path(st["dir"]) / e).exists() for e in __import__('gatekeeper').pictures_named(line)))
           for line in read(style / "proof" / "DISMISSED.md").splitlines() if line.strip().startswith("-")]
    for n, _, check, detail, bad in rules_left(t, dis, lambda q: [q[3].split(":")[0] + " "]):
        miss.append(f"{check} | {detail[:170]}" + (" | its dismissal names no existing image" if bad else
                    f" | fix the device, or `- {detail.split(':')[0]} {check}: why (image)` in proof/DISMISSED.md"))
    return miss


def c_finish_eyes(st):
    """the by-eye sheet: an answer for every shot and every rule no check can judge, nothing left OPEN"""
    f = P(st, "review") / "FINISH_BYEYE.md"
    run = f"{S}/stills_check.py byeye {P(st, 'project')} --out {f}"
    if not f.exists():
        return [f"{f} missing: {run}, then answer every cell while looking at the pair sheets"]
    head, blank, open_, low, ids = None, [], [], [], set()
    for line in read(f).splitlines():
        c = [x.strip() for x in line.strip().strip("|").split("|")] if line.strip().startswith("|") else []
        if c and c[0] == "shot":
            head = c
        elif head and len(c) >= len(head) - 1 and re.match(r"\d+:\d\d", c[1]):
            ids.add(c[0])
            for h, v in zip(head[4:], c[4:]):
                if h == "note":
                    continue
                if not v:
                    blank.append(c[0])
                elif v.upper().startswith("OPEN"):
                    open_.append(f"{c[0]} {h}: {v[:90]}")
                elif h.startswith("R11") and (not re.match(r"[1-5]\b", v) or int(v[0]) < 4):
                    low.append(f"{c[0]} {h} = {v[:20]}: fix it or replace the device")
    miss = [f"FINISH_BYEYE.md: {len(set(blank))} shots not fully answered ({', '.join(sorted(set(blank))[:8])}...)"] if blank else []
    want = {r["id"] for r in (jload(P(st, "project") / "shots.json") or {}).get("shots", []) if r.get("id")}
    if want - ids:
        miss.append(f"FINISH_BYEYE.md lacks {len(want - ids)} shots ({', '.join(sorted(want - ids)[:8])}): {run} (it keeps the answers)")
    return miss + [f"open in FINISH_BYEYE.md: {x}" for x in open_ + low]


# ----------------------------------------------------------------------------------------------------------- checks
# every check returns (missing: list[str], todo: list[str]) - missing empty = DONE

def c_setup(st):
    miss = [f"{t} not on PATH" for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]
    for mod in ("cv2", "numpy"):
        try:
            __import__(mod)
        except Exception:
            miss.append(f"python package {mod} missing")
    if st["job"] == "pack" and not shutil.which("npx"):
        miss.append("npx (Node.js) missing: the style pack is a HyperFrames project and must be checked and rendered")
    elif st["job"] == "pack" and not hyperframes_here():
        miss.append(f"HyperFrames itself is not on this computer (npx is, its store is empty): the page checks would not run. Once, a minute: {GET_HF}")
    return miss, [f"{S}/doctor.py", f"{computer.python()} -m pip install -r \"$S\"/requirements.txt"]


def c_reference(st):
    reap = P(st, "reap")
    wins = list((reap / "windows").glob("*.mp4")) if (reap / "windows").exists() else []
    miss = []
    if not wins:
        miss.append(f"no reference windows in {reap / 'windows'}")
    elif len({w.name.split('_')[0] for w in wins}) < 2 and not st.get("single_ref_ok"):
        miss.append("only one reference video studied: a style is what repeats - study 2-3 videos "
                    "(or `run.py waive reference --user-said ...` if the user has only one)")
    todo = [f'{S}/analyze.py channel pick "{st.get("ref")}" --out {reap} --n 6',
            f"{S}/analyze.py channel fetch --out {reap} --audio",
            f"(files on disk) {S}/analyze.py channel local FILE... --out {reap}"]
    return miss, todo


def c_sweep(st):
    if st["job"] == "film" and from_list(st):
        return [], []
    reap = P(st, "reap")
    sw = jload(reap / "sweep.json")
    todo = [f"{S}/analyze.py channel sweep --out {reap} --plan-only    (then without --plan-only)",
            f"(files on disk) {S}/analyze.py channel sweep --out {reap} FILE..."]
    if not sw:
        return [f"{reap / 'sweep.json'} missing: the inventory studies whole videos (low resolution), not 75 s windows"], todo
    vids = sw.get("videos") or []
    miss = []
    if sw.get("stopped"):
        miss.append(f"the sweep stopped: {sw['stopped']}")
    gone = [s["file"] for v in vids for s in v.get("spans") or [] if not Path(s["file"]).exists()]
    if gone and not (reap / "inventory" / "inventory.json").exists():      # deleted after the inventory: fine
        miss.append(f"{len(gone)} sweep file(s) missing, e.g. {gone[0]}")
    if sw.get("source") == "youtube":
        want = min(8, sw.get("eligible") or 8)
        if len(vids) < want:
            miss.append(f"{len(vids)} videos swept, {want} needed (the 3 most watched + the picks + the bench)")
        tot, got = sw.get("total_min") or 0, sw.get("studied_min") or 0
        if got < min(60, 0.9 * tot):
            miss.append(f"{got} of {tot} min studied: study whole videos (--cover 1), or at least 60 min spread over them")
    elif not vids:
        miss.append("sweep.json lists no video")
    return miss, todo


def c_inventory(st):
    if st["job"] == "film" and from_list(st):
        return [], []
    reap = P(st, "reap")
    inv = reap / "inventory"
    ij, labels, ents, errs, outs = inv_state(st)
    todo = [f"{S}/analyze.py channel inventory --out {reap}",
            f"view {inv}/INDEX_*.jpg and every {inv}/groups/*.jpg, then label every line of {inv / 'LABELS.md'}"]
    if not ij:
        return [f"{inv / 'inventory.json'} missing"], todo
    miss = []
    if mtime(inv / "inventory.json") < mtime(reap / "sweep.json"):
        miss.append("inventory.json is older than sweep.json: run the inventory again (labels are kept)")
    # Labelling is required for the RECURRING groups: seen in >= 40 % of the swept videos (at least 3) and >= 10 times.
    # Rarer groups stay listed in LABELS.md (label them when they matter); the categories step catches rare devices.
    nvid = len({v for g in ij["groups"] for v in g.get("videos", [])}) or 1
    need_v, need_n = max(3, round(0.4 * nvid)), 10
    req = {g["id"] for g in ij["groups"] if len(g.get("videos", [])) >= need_v and g.get("n", 0) >= need_n}
    unl = [g for g, e in errs.items() if e == ["unlabelled"] and g in req]
    if unl:
        miss.append(f"{len(unl)} of the {len(req)} recurring groups (in >= {need_v} videos, >= {need_n} times) unlabelled: "
                    f"{', '.join(sorted(unl)[:20])}{' ...' if len(unl) > 20 else ''}")
    for g, e in sorted(errs.items()):
        if e != ["unlabelled"]:
            miss += [f"{g}: {x}" for x in e if x != "unlabelled"]
    if not unl and not any(outs["device"].values()) and not miss:
        miss.append("no group is labelled as a device: a style with no device is not a style (look again at the sheets)")
    return miss, todo


def style_outputs(st):
    """the concrete pack outputs the categories name: camera presets, type roles (+ theme vars), sfx ids"""
    style = P(st, "style")
    cj = jload(style / "camera.json") or {}
    pr = cj.get("presets") if isinstance(cj, dict) else None
    presets = {p.get("id"): p for p in pr} if isinstance(pr, list) else (pr or {})
    sj = jload(style / "style.json") or {}
    roles = sj.get("type_roles") or (jload(style / "type_roles.json") or {})
    theme = read(style / "pack" / "theme.css")
    sm = jload(style / "sfx_map.json") or {}
    return presets, roles, theme, sm


def c_categories(st):
    if st["job"] == "film" and from_list(st):
        return [], []
    reap, style = P(st, "reap"), P(st, "style")
    inv = reap / "inventory"
    cm = inv / "CATEGORIES.md"
    todo = [f"answer every `answer:` line of {cm} (yes | VID@MM:SS, ... | device ID / preset ID / role NAME / sfx ID, or no | why)",
            f"camera presets in {style / 'camera.json'}, font roles in style.json type_roles + theme.css --font-<role>, "
            f"the SFX map + music bed in {style / 'sfx_map.json'}  (analyze.py pack sync writes stubs)"]
    if not cm.exists():
        return [f"{cm} missing (analyze.py channel inventory writes it)"], todo
    answers = IL.parse_categories(read(cm))
    sw = jload(reap / "sweep.json") or {}
    spans = {v["id"]: (float(v.get("duration") or 0), [(float(s["start"]), float(s["len"])) for s in v.get("spans") or []])
             for v in sw.get("videos") or []}
    ij, labels, ents, errs, outs = inv_state(st)
    devs = set(devices_of(st)[0]) | backlog(st)   # a device parked in BACKLOG.md still answers its category
    presets, roles, theme, sm = style_outputs(st)
    sfx = set((sm.get("events") or {}).keys())
    miss = []
    for key, kind, title, look, _ in IL.CATEGORIES:
        a = IL.parse_answer(answers.get(key))
        miss += [f"{key}: {e}" for e in a["errors"]]
        if a["state"] != "yes":
            continue
        for vid, t in a["examples"]:
            if vid not in spans:
                miss.append(f"{key}: {vid} is not a swept video ({', '.join(list(spans)[:4])} ...)")
            elif not any(s - 0.5 <= t <= s + l + 0.5 for s, l in spans[vid][1]) or (spans[vid][0] and t > spans[vid][0] + 1):
                miss.append(f"{key}: {vid}@{int(t // 60)}:{t % 60:04.1f} is outside what the sweep studied")
        kinds = {k for k, _ in a["outputs"]}
        need = {"camera": "preset", "type": "role", "sound": "sfx"}.get(kind)
        if need and need not in kinds:
            miss.append(f"{key}: name the {need}s that rebuild it (`{need} ID`)")
        for k, i in a["outputs"]:
            if k == "device" and i not in devs:
                miss.append(f"{key}: device {i} is neither labelled in LABELS.md, in style.json nor parked in BACKLOG.md")
            elif k == "preset" and i not in presets:
                miss.append(f"{key}: preset {i} is not in {style / 'camera.json'}")
            elif k == "role":
                if i not in roles:
                    miss.append(f"{key}: role {i} is not in style.json type_roles")
                elif st["job"] == "pack" and f"--font-{i}" not in theme:
                    miss.append(f"{key}: role {i} has no --font-{i} in pack/theme.css")
            elif k == "sfx" and i not in sfx:
                miss.append(f"{key}: sfx {i} is not in {style / 'sfx_map.json'} events")
        if kind == "sound" and not sm.get("music_bed"):
            miss.append(f"sound: {style / 'sfx_map.json'} has no music_bed")
    for i, gs in outs["preset"].items():
        if i not in presets:
            miss.append(f"preset {i} (labelled on {', '.join(gs[:4])}) is not in camera.json")
    for i, gs in outs["sfx"].items():
        if i not in sfx:
            miss.append(f"sfx {i} (labelled on {', '.join(gs[:4])}) is not in sfx_map.json")
    for name, obj in (("camera.json", presets), ("type_roles", roles), ("sfx_map.json", sm)):
        if obj and "TODO" in json.dumps(obj):
            miss.append(f"{name} still has TODO")
    for r, v in (roles or {}).items():
        if not isinstance(v, dict) or not v.get("font"):
            miss.append(f"type_roles {r}: no font")
    return miss, todo


def c_measure(st):
    reap = P(st, "reap")
    need = [reap / "merged.json", reap / "style_report.json", reap / "style" / "CHANNEL_STYLE.md"]
    miss = [f"{p} missing" for p in need if not p.exists()]
    if not miss and mtime(reap / "style_report.json") < newest(list((reap / "windows").glob("*.mp4"))):
        miss.append("style_report.json is older than the reference windows: re-run the devices step")
    return miss, [f"{S}/analyze.py channel analyze --out {reap}", f"{S}/analyze.py channel devices --out {reap}",
                  f"{S}/analyze.py channel style --out {reap}"]


def c_dna(st):
    style = P(st, "style")
    fp, t, miss = jload(style / "fingerprint.json"), read(style / "DNA.md"), []
    if not isinstance(fp, dict) or not fp.get("range"):
        miss.append(f"{style / 'fingerprint.json'} missing: measure whole videos of the one era you copy")
    if not t:
        miss.append(f"{style / 'DNA.md'} missing: the channel as a whole (era, worlds, pace, type, camera, never), before any device")
    else:
        for h in ("Era", "Worlds", "Pace", "Type", "Finish", "Camera", "Scenes", "Never", "Voice and script"):
            if not re.search(rf"^##\s+{h}", t, re.M | re.I):
                miss.append(f"DNA.md has no `## {h}` section")
        n = len(re.findall(r"^###\s+\S+.*@\s*\d", t, re.M))
        if n < 6:
            miss.append(f"DNA.md storyboards {n} real scenes (`### name VIDEO@m:ss-m:ss`): at least 6, 8 to 12 is better")
        if "TODO" in t:
            miss.append("DNA.md still has TODO")
    return miss, [f"{S}/fingerprint.py measure VIDEO... --out {style / 'fingerprint.json'}", f"{S}/fingerprint.py sheet VIDEO --out ... (the whole film as one timeline)",
                  "steps/1-pack.md, section 2: the channel as a whole"]


def c_motion(st):
    f, rv = P(st, "final"), P(st, "review")
    if not f.exists():
        return ["waits for render: every arrival and scene end is looked at in the film"], []
    m = rv / "motion" / "MOTION.md"
    if not m.exists():
        return [f"{m} missing: what goes wrong only while things move"], [f"{S}/motion_check.py {f} --project {P(st, 'project')} --scenes {P(st, 'project') / 'shots.json'} --words {P(st, 'build') / 'words.json'} --out {rv / 'motion'}"]
    miss = []
    if mtime(m) < mtime(f):
        miss.append("MOTION.md is older than the film: it takes under a minute, run it on every render")
    dis = dismissed(st)
    for t, sid, chk in re.findall(r"^\|\s*(\d+:[\d.]+)\s*\|\s*(\S+)\s*\|\s*([\w-]+)\s*\|", read(m), re.M):
        s = int(t.split(":")[0]) * 60 + float(t.split(":")[1])
        if not is_dismissed(dis, chk, t=s):
            miss.append(f"{chk} at {t} ({sid}): fix it, or dismiss it in review/DISMISSED.md as `- {chk} {s:.2f}: why (sheet looked at)`")
    seen = re.search(r"^##\s*Motion\b(.*?)(?=^##\s|\Z)", read(rv / "BYEYE.md"), re.M | re.S | re.I)
    for p in sorted((rv / "motion").glob("*.jpg")):
        if not seen or p.stem.rsplit("_", 1)[0] not in seen.group(1):
            miss.append(f"BYEYE.md `## Motion` says nothing about {p.name}: look at the sheet, write what you saw")
            if len(miss) > 12:
                break
    return miss, ["look at every sheet of review/motion: a row per event, 0.1 s before it to 1.1 s after it. steps/5-check-and-render.md"]


def c_feel(st):
    f, rv, style = P(st, "final"), P(st, "review"), P(st, "style")
    if not f.exists():
        return ["waits for render: the film as a whole is measured"], []
    j, b, miss = jload(rv / "fingerprint.json"), read(rv / "BLIND.md"), []
    dis = dismissed(st)
    if not isinstance(j, dict):
        miss.append(f"{rv / 'fingerprint.json'} missing: is the film as a whole inside the channel's range?")
    else:
        if mtime(rv / "fingerprint.json") < mtime(f) and not fix_pass(st):
            miss.append("fingerprint.json is older than the film")
        for k in [x for x in j.get("out", []) if not (drawn(st) and x in drawn_mode.own_colours(style, P(st, "project")))]:
            if not is_dismissed(dis, "fingerprint", tag=k) and not re.search(rf"^-\s*fingerprint\s+{k}\s*:\s*(\S+\s+){{4,}}", read(rv / "DISMISSED.md"), re.M):
                miss.append(f"fingerprint {k} is out of the channel's range: fix the scenes behind it, or `- fingerprint {k}: why` in DISMISSED.md")
    if not re.search(r"verdict\s*:", b, re.I):
        miss.append(f"{rv / 'BLIND.md'} missing or without a `Verdict:` line: a fresh reviewer sorts unlabelled strips, ours and theirs")
    return miss, [f"{S}/fingerprint.py gate {f} --ref {style / 'fingerprint.json'} --out {rv / 'fingerprint.json'}", f"{S}/fingerprint.py blind {f} --ref REFERENCE.mp4 --out {rv / 'blind'}"]


def c_look(st):
    style = P(st, "style")
    bd = style / "BREAKDOWN.md"
    ids, _ = devices_of(st)
    miss = []
    if not bd.exists():
        miss.append(f"{bd} missing: write it BY EYE after viewing every sheet, montage and zoomed strip")
    else:
        secs = sections(read(bd))
        for i in ids:
            body = secs.get(i.upper())
            if body is None:
                miss.append(f"BREAKDOWN.md has no `### {i}` section")
                continue
            low = body.lower()
            lack = [w for w in ("trigger", "entrance", "exit") if w not in low]
            if lack:
                miss.append(f"BREAKDOWN.md {i}: no {', '.join(lack)} (every section uses the English words trigger, entrance and exit, whatever "
                            "language the rest is in, and 25 words or more)")
            if len(body.split()) < 25:
                miss.append(f"BREAKDOWN.md {i}: {len(body.split())} words - describe layout, colours, font, motion in frames")
        if not ids:
            miss.append("no device list yet (style.json / style_report.json): finish the measure step first")
    reap = P(st, "reap")
    strips = [p for d in ("seq", "zoom", "motion", "font") for p in (reap / "style" / d).rglob("*.jpg")] if (reap / "style").exists() else []
    if ids and len(strips) < len(ids):
        miss.append(f"{len(strips)} zoomed strips / frames for {len(ids)} devices: zoom on every device "
                    f"(analyze.py seq / zoom / motion / text font) before describing it")
    return miss, [f"{S}/analyze.py seq {reap} v1_w1 NAME:START:DUR --out {reap}/style/seq",
                  f"{S}/analyze.py zoom {reap} v1_w1 T --out {reap}/style/zoom",
                  f"then write {bd}: one `### ID` section per device, 25 words or more, with the words trigger, entrance and exit in it (say so "
                  "to the builders before they write), and its usage entry (needs, not when). steps/1-pack.md"]


def c_pack_init(st):
    style = P(st, "style")
    sj = jload(style / "style.json")
    miss = []
    if not sj:
        miss.append(f"{style / 'style.json'} missing")
    if not (style / "pack" / "index.html").exists():
        miss.append(f"{style / 'pack/index.html'} (the demo reel) missing")
    if sj:
        for d in sj.get("devices", []):
            if not (style / "pack" / d["template"]).exists():
                miss.append(f"composition {d['template']} for {d['id']} missing")
        if not sj.get("devices"):
            miss.append("style.json lists no device: a style pack with no device is not a style pack - add them by hand from the sheets")
    have = {d["id"] for d in (sj or {}).get("devices", [])}
    parked = backlog(st)   # quality first: devices parked in BACKLOG.md wait for a later round, they are not missing
    for i, gs in inv_state(st)[4]["device"].items():
        if i not in have and i not in parked:
            miss.append(f"labelled device {i} ({', '.join(gs[:4])}) has no composition in style.json: pack init / pack sync, "
                        f"or park it in BACKLOG.md (`- {i}: why later`)")
    return miss, [f"{S}/analyze.py pack init {P(st, 'reap')} --out {style}",
                  f"(pack already made) {S}/analyze.py pack sync {style} --reap {P(st, 'reap')}   # adds labelled devices, keeps your work"]


def c_spec(st):
    style = P(st, "style")
    sm = style / "STYLE.md"
    t = read(sm)
    miss = []
    if not t:
        miss.append(f"{sm} missing")
    else:
        n = t.count("TODO")
        if n:
            miss.append(f"STYLE.md still has {n} TODO")
        if not re.search(r"^#+\s*.*feasibility", t, re.I | re.M):
            miss.append("STYLE.md has no Feasibility section (references/feasibility.md: tier per device, substitutes)")
        ids, _ = devices_of(st)
        for i in ids:
            if not re.search(rf"^###\s+{re.escape(i)}\b", t, re.M):
                miss.append(f"STYLE.md has no section for device {i}")
    sj = read(style / "style.json")
    if "TODO" in sj:
        miss.append("style.json still has TODO (fonts, triggers)")
    if not st.get("confirmed", {}).get("spec"):
        miss.append(TELL + "tell them, then `run.py confirm spec --how \"...\"` (the steps after this one do not wait for it; a helper leaves it to the lead)")
    return miss, [f"steps/1-pack.md; fill {sm} from references/style-spec-template.md + references/feasibility.md",
                  "tell the user which devices match, which are substitutes, which cannot be made",
                  f"{S}/run.py confirm spec --how \"told the user in chat: ...\""]


# what only the lead can close, by telling the user: the step stays open, the steps after it go on
TELL = "the user has not been told the feasibility: "


def ago(iso):
    m = (dt.datetime.now() - dt.datetime.fromisoformat(iso)).total_seconds() / 60
    return f"{m:.0f} min ago" if m < 90 else f"{m / 60:.1f} h ago"


def browser_check(st, pack, comps):
    """the browser check of the kit takes minutes, so only `check rebuild` and `finish` start it. Status shows the last result and its age."""
    now = {f.name: hashlib.sha1(read(f).encode()).hexdigest() for f in comps}
    looked = overlaps_looked_at(pack.parent)
    if looked:
        now["proof/DISMISSED.md"] = " ".join(sorted(looked))
    cache = st.setdefault("cache", {})
    last = cache.get("hfcheck")
    last = last if isinstance(last, dict) else None
    if (not last or last["files"] != now) and st.get("browser"):
        t0 = time.time()
        err = hf_check(pack, looked)
        last = cache["hfcheck"] = dict(files=now, err=err, at=dt.datetime.now().isoformat(timespec="seconds"), seconds=round(time.time() - t0))
    if not last:
        return ["the browser check never ran on this kit: run.py check rebuild (status does not start it)"]
    late = sorted(n for n in now if last["files"].get(n) != now[n])
    if last["err"]:
        return [f"{last['err']}  (checked {ago(last['at'])}" + (f", {len(late)} compositions changed since: run.py check rebuild)" if late else ")")]
    if late:
        return [f"the browser check passed {ago(last['at'])}, {len(late)} compositions changed since ({', '.join(late[:5])}{' ...' if len(late) > 5 else ''}): "
                "run.py check rebuild, once the builders have stopped"]
    return []


def one_word(f):
    """two letters of one typed line, side by side: their upright boxes cross as soon as the page is tilted, the letters do not."""
    a, b = (re.sub(r" > [^>]+$", "", f.get(k) or "") for k in ("selector", "containerSelector"))
    return f.get("code") == "content_overlap" and len((f.get("text") or "").strip()) <= 1 and bool(a) and a == b


def overlaps_looked_at(style):
    """`- D24 overlap: why (image)` in proof/DISMISSED.md -> the page names of these devices"""
    ids = {m.upper() for m in re.findall(r"^\s*-\s*(\w+)\s+overlap\s*:\s*\S+\s+\S+", read(style / "proof" / "DISMISSED.md"), re.M)}
    return {Path(d["template"]).name for d in (jload(style / "style.json") or {}).get("devices", []) if d["id"].upper() in ids and d.get("template")}


def hf_check(pack, looked=()):
    if not shutil.which("npx"):
        return "npx missing: cannot check the pack"
    try:
        r = subprocess.run("npx hyperframes@0.8.162 check --json", shell=True, cwd=str(pack), capture_output=True, text=True,
                           timeout=240, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "npx hyperframes@0.8.162 check timed out"
    try:
        rep = json.loads(r.stdout[r.stdout.index("{"):])
    except Exception:
        rep = None
    if r.returncode != 0 or (rep is not None and not rep.get("ok", False)):
        errs, letters = [], 0
        for part, body in (rep or {}).items():
            for f in (body.get("findings") or []) if isinstance(body, dict) else []:
                if f.get("severity") != "error":
                    continue
                if one_word(f) or (f.get("code") == "content_overlap" and Path(f.get("sourceFile") or "").name in looked):
                    letters += 1
                else:
                    errs.append(f"{part}: {Path(f.get('sourceFile') or '').name} {f.get('selector', '')} {f.get('message', '')[:100]}"
                                + (" (two texts that only seem to cross on a tilted page: `- D07 overlap: why (image)` in proof/DISMISSED.md)" if f.get("code") == "content_overlap" and not errs else ""))
        if letters and not errs:
            return None
        tail = errs[:5] or (r.stdout + r.stderr).strip().splitlines()[-6:]
        return "npx hyperframes@0.8.162 check failed: " + " | ".join(tail)
    return None


def c_rebuild(st):
    style = P(st, "style")
    pack = style / "pack"
    sj = jload(style / "style.json") or {}
    if not sj.get("devices"):
        return ["waits for pack-init: style.json lists no device yet"], []
    miss = []
    comps = [pack / d["template"] for d in sj.get("devices", [])]
    have = {d["id"] for d in sj.get("devices", [])}
    # quality first: at most CORE_MAX devices IN PROGRESS (no passing proof yet) per round; proven ones stay in style.json
    # no cap on the pack size: every recurring device is built (parallel batches of CORE_MAX per builder), each proven
    for i in devices_of(st)[0]:
        if i not in have:
            miss.append(f"device {i} has no composition yet: build it, or park it in BACKLOG.md (`- {i}: why later`)")
    for f in comps:
        t = read(f)
        if not t:
            miss.append(f"{f.name} missing")
        elif any(p in t for p in PLACEHOLDER):
            miss.append(f"{f.name} is still the generated placeholder: rebuild it until it looks like ref/{f.stem.split('_')[0].upper()}.jpg")
    for device, path in zip(sj.get("devices", []), comps):
        miss.extend(pack_review.scaffold(device["id"], read(path)))
    if comps and not miss:
        miss += browser_check(st, pack, comps)
    return miss, [f"build every device from its ref/<id>.jpg (layout, colours, font, entrance/hold/exit) into {pack}/compositions/. steps/1-pack.md",
                  f"cd {pack} && npx hyperframes@0.8.162 check --json"]


def c_proof(st):
    """the old method that worked: every device rebuilt against ITS reference moment, scored, side by side, by eye"""
    style = P(st, "style")
    sj = jload(style / "style.json") or {}
    if not sj.get("devices"):
        return ["waits for pack-init: style.json lists no device yet, so there is nothing to prove"], []
    pm = read(style / "proof" / "PROOF.md")
    miss = []
    for d in sj.get("devices", []):
        i = d["id"]
        f = style / "proof" / i
        dj = jload(f / "diff.json")
        comp = style / "pack" / d.get("template", "")
        if not dj:
            miss.append(f"{i}: no proof/{i}/diff.json (compare.py device + compare.py diff --mode device against its reference moment)")
            continue
        if not (f / "side_by_side.mp4").exists():
            miss.append(f"{i}: proof/{i}/side_by_side.mp4 missing")
        if not proof_is_current(st, dj, f / "diff.json", comp):
            miss.append(f"{i}: the composition changed after its proof: score it again")
        row = re.findall(r"(?im)^\s*[-*]?\s*" + re.escape(i) + r"\s*:\s*(.*)$", pm)
        off = [k for k, v in (dj.get("verdicts") or {}).items() if v == "OFF"]
        if off:
            ok = [k for k in off if row and re.search(rf"off-ok\s*:\s*{re.escape(k)}\s*:\s*(\S+\s+){{5,}}", row[0], re.I)]
            bad = [k for k in off if k not in ok]
            if bad:
                miss.append(f"{i}: {', '.join(bad)} OFF ({dj.get('fix_first', '')}). Fix and score again, or explain in PROOF.md "
                            f"`off-ok: {bad[0]}: <why this bar does not apply, 6+ words>`")
        if len(row) != 1 or not re.match(r"(match|close)\b", row[0].strip(), re.I) or len(row[0].split("|")) < 3:
            miss.append(f"{i}: PROOF.md needs one line `- {i}: match|close | what matches (content, layout, motion) | "
                        f"what still differs` written after watching side_by_side.mp4 and worst.jpg")
    miss.extend(asset_rows(style / "ASSETS.md"))
    miss.extend(c_finish_pack(st))
    main, first, rest = main_wave(st)
    wave = [f"look: main wave {len(main) - len(first)} of {len(main)} proven" + (f", left: {', '.join(first)}" if first else ": the film's scenes can be built")
            + (f"; {len(rest)} devices of the second wave left" if rest else "")] if main else []
    return miss, wave + [f"{S}/stills_check.py pack {style}  (finish rules on every device)", f"{S}/compare.py device {style / 'pack'} --scene compositions/<id>.html --out {style / 'proof' / '<ID>' / 'ours'}",
                  f"{S}/compare.py diff <reference video> --ref-from S --ref-to S <ours>/clip.mp4 --mode device --box x,y,w,h "
                  f"--out {style / 'proof' / '<ID>'}",
                  "LOOK at side_by_side.mp4 + worst.jpg; one fix pass on the biggest differences, then refresh the score once. steps/1-pack.md, references/comparing.md"]


def c_reel(st):
    style = P(st, "style")
    pack = style / "pack"
    comps = list((pack / "compositions").glob("*.html"))
    if not comps and not (pack / "renders").exists():
        return ["waits for rebuild: no composition yet"], []
    inputs = comps + [pack / "index.html", pack / "theme.css"]
    inputs.extend(p for p in (pack / "assets").rglob("*") if p.is_file())
    renders = sorted((pack / "renders").glob("*.mp4"), key=mtime)
    miss = []
    if not renders or mtime(renders[-1]) < max(changed_at(st, p) for p in inputs) - 1:
        miss.append("render a video (or join the proof clips) after the last composition, theme or asset edit. Stills cannot prove motion")
    elif (duration(renders[-1]) or 0) < 1:
        miss.append(f"{renders[-1].name} is not a playable video")
    elif (jload(style / "sfx_map.json") or {}).get("events") and not read(style / "SILENT.md").strip() and not pack_review.audio(renders[-1]):
        miss.append("mapped sound events but no audio stream. Mix the cues or record the user request in style/SILENT.md")
    if not any(style.glob("*reel*.jpg")):
        miss.append(f"no reel sheet: {S}/analyze.py reel <render> --out {style / 'reel_sheet.jpg'} - then LOOK at it")
    return miss, [f"{S}/analyze.py pack reel {style} [--audio-sources FILE]   (joins the proof clips, writes reel_marks.json and the reel sheet: no second render)",
                  f"(or) npx hyperframes@0.8.162 render {pack} -o {style / 'reel_picture.mp4'}, then add the sounds  (steps/1-pack.md section 5)",
                  f"{S}/analyze.py reel {pack / 'renders' / 'reel.mp4'} --out {style / 'reel_sheet.jpg'}"]


def c_recordings(st):
    style=P(st,"style")
    pack=st["job"]=="pack"
    target=(max((style/"pack"/"renders").glob("*.mp4"),key=mtime,default=None)
            if pack else P(st,"final"))
    todo=["references/recorded-audio.md: every sound is a credited recording; mix again if needed, then check the receipt"]
    if not pack:
        todo.append(music_answer.line(style,st))
    if not target or not target.is_file():
        return [f"waits for {'reel' if pack else 'render'}: the audio sources are verified on the finished video"],todo
    try:
        # A silent proof has no effects to trace. Mapped cues are checked by c_reel.
        rows=recorded_audio.verify(target,allow_silent=True)
    except (ValueError,KeyError,OSError,subprocess.SubprocessError) as exc:
        return [str(exc)],todo
    return [] if pack else music_answer.stops(rows,style,st),todo


def c_reel_fidelity(st):
    style, reap = P(st, "style"), P(st, "reap")
    latest = max((style / "pack" / "renders").glob("*.mp4"), key=mtime, default=None)
    todo = ["mark each device interval in style/reel_marks.json and compare the current proof",
            "references/comparing.md: what the comparison reads and what it cannot tell"]
    if not latest:
        return ["waits for reel: every device interval of the reel is compared with its reference"], todo
    marks = jload(style / "reel_marks.json")
    if not isinstance(marks,dict):
        return ["style/reel_marks.json missing or unreadable"],todo
    try:
        jobs = film_fidelity.pack_targets(jload(style/"style.json") or {},
                    read(reap/"inventory"/"CATEGORIES.md"), marks, duration(latest) or 0)
    except (ValueError, KeyError) as exc:
        return [str(exc)],todo
    if read(style / "SILENT.md").strip():
        for job in jobs:
            job["silent_by_request"] = True
    pack_review.reference_frames(style, reap, [job["device"] for job in jobs], Path(st["dir"]))
    # reading every interval takes a while: the answer is kept until the reel, the marks or the reference frames change
    zoom = [p for job in jobs for p in sorted((reap / "style" / "zoom" / job["device"]).glob("frame_*.jpg"))]
    key = hashlib.sha1(json.dumps([jobs, latest.name, mtime(latest), len(zoom), newest(zoom)], default=str).encode()).hexdigest()
    cache = st.setdefault("cache", {})
    if (cache.get("fidelity") or {}).get("key") != key or not (P(st, "review") / "fidelity" / "comparison.json").exists():
        cache["fidelity"] = dict(key=key, errors=film_fidelity.compare(jobs,reap,latest,P(st,"review")/"fidelity"))
    return list(cache["fidelity"]["errors"]),todo


def kit_notes(style, st=None):
    """two things a film stumbles over later, told at the finish of the kit, never blocking: a device whose own film goes full white for some frames (the user of a film sees a flash), and no music in the kit"""
    memo, out, till = style / "proof" / "white.json", [], time.time() + 8
    old = jload(memo) or {}

    def frames(f):
        key = f"{f.stat().st_size} {f.stat().st_mtime_ns}"
        if (old.get(f.parts[-3]) or {}).get("key") == key:
            return old[f.parts[-3]]
        if time.time() > till:                       # a busy machine: the next finish measures the rest
            return {"key": "", "white": []}
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", str(f), "-vf", "fps=30,scale=32:18:flags=area,format=gray", "-f", "rawvideo", "-"], capture_output=True,
                           stdin=subprocess.DEVNULL, creationflags=0x08000000 if os.name == "nt" else 0)
        return {"key": key, "white": [k // 576 for k in range(0, len(r.stdout) - 575, 576) if min(r.stdout[k:k + 576]) >= 228]}
    clips = sorted((style / "proof").glob("*/ours/clip.mp4"))
    if clips:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(4) as ex:
            now = dict(zip([f.parts[-3] for f in clips], ex.map(frames, clips)))
        memo.write_text(json.dumps(now), encoding="utf-8")
        out += [f"{i}: its film is white from edge to edge at {', '.join(f'{k / 30:.2f}' for k in v['white'][:5])} s: a white flash. A light keeps its colour at the peak and lets the picture through; an empty page gets its words earlier" for i, v in now.items() if v["white"]]
    n = len([f for f in (style / "music").glob("*") if f.suffix.lower() in (".mp3", ".wav", ".m4a", ".flac", ".ogg")]) if (style / "music").is_dir() else 0
    if n < 3 and music_answer.holds(style, st)[0].get("answer") not in ("no", "own"):
        out.append(f"style/music has {n} pieces: choose 3 to 5 now (steps/1-pack.md, section 3), else every film searches its music again")
    return out


def c_compare(st):
    style = P(st, "style")
    ids, _ = devices_of(st)
    miss = []
    reel_t = newest(list((style / "pack" / "renders").glob("*.mp4")) if (style / "pack" / "renders").exists() else [])
    if not reel_t and not (style / "COMPARE.md").exists():
        return [f"waits for proof: {len(ids)} devices to compare side by side ({S}/analyze.py pack sheet {style})"], []
    for i in ids:
        cj = style / "compare" / f"{i}.jpg"
        if not cj.exists():
            miss.append(f"compare/{i}.jpg missing (pack sheet)")
        elif reel_t and mtime(cj) < reel_t - 1:
            miss.append(f"compare/{i}.jpg is older than the last reel render")
    cm = style / "COMPARE.md"
    latest = max((style / "pack" / "renders").glob("*.mp4"), key=mtime, default=None)
    if mtime(cm) < reel_t:
        miss.append("review the latest render before signing off COMPARE.md")
    miss.extend(pack_review.rounds(read(cm), ids, duration(latest) if latest else None))
    return miss, [f"{S}/analyze.py pack sheet {style}   (six moments of the reference above six of ours, same size, from the proof or the reel)",
                  f"{S}/analyze.py pair <ref frames> <reel render> --out {style / 'pair.jpg'}",
                  f"write {cm}: ## Round 1 = the review, one fix pass, ## Round 2 = the verdicts after it (steps/1-pack.md)"]


def c_done_gate(st):
    style, reap = P(st, "style"), P(st, "reap")
    if not (style / "style.json").exists():
        return ["waits for pack-init: there is no pack to judge yet"], []
    if not list((style / "pack" / "renders").glob("*.mp4")) and not (style / "snapshots").exists():
        return ["waits for reel: the last gate reads the finished pack"], []
    args = [PY, str(SCRIPTS / "analyze.py"), "done", str(style), "--reap", str(reap)]
    snaps = style / "snapshots"
    if not (style / "pack" / "renders").exists() and snaps.exists():
        args += ["--snapshots", str(snaps)]
    r = subprocess.run(args, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
    if r.returncode == 0:
        return [], []
    lines = [l.strip("- ").strip() for l in (r.stdout + r.stderr).splitlines() if l.strip().startswith("-")]
    return lines or ["analyze.py done failed: " + (r.stdout + r.stderr).strip()[-300:]], [" ".join(args[1:])]


# ---- the eight steps of a kit: lib/pack_gates.py asks the questions, here is what to run for them
def c_ref(st):
    reap, d = P(st, "reap"), Path(st["dir"])
    if any(p.suffix.lower() in (".mp4", ".mkv", ".webm") for r in (reap, d / "ref") if r.is_dir() for q in ("*", "*/*") for p in r.glob(q)):
        s = jload(reap / "start.json") or {}
        lack = sorted({x.split()[0] for x in s.get("missing") or []})
        if not lack or s.get("enough"):
            return [], []
        return [f"{len(lack)} of the {len(s.get('videos') or lack)} chosen videos are missing ({', '.join(lack)}): {s['missing'][0].split(': ', 1)[-1]}"], \
            [f"{S}/analyze.py channel start --out {reap} --wait", f"(only when the user says that the others are enough) {S}/analyze.py channel start --out {reap} --enough"]
    return [f"no video of the channel in {reap} or {d / 'ref'}"], [f'{S}/analyze.py channel start "{st.get("ref")}" --out {reap}', f"(files on disk) {S}/analyze.py channel local FILE... --out {reap}"]


def k_list(st):
    seen, get = c_ref(st)
    if updating(st):                                             # a finished kit that grows: only the new effects need their moments
        k, left = kit_of(st), more_effects.still_to_find(st, kit_of(st).effects)
        gone = [i for i in k.need if i not in k.done and not k.page[i].is_file() and not more_effects.have_clip(k.style, k.reap, k.effects[i]) and not own_effects.is_own(k.effects[i])]
        return ([f"{left} more effects are asked for and not in the list yet"] if left else []) + ([f"{', '.join(gone)}: no clip of its moment in {k.reap / 'hd'}"] if gone else []) + pack_gates.c_list(k, grows=True), \
            more_effects.steps(st, k.style, k.reap, S)
    if drawn(st):
        k, miss = kit_of(st), pack_gates.c_list(kit_of(st))
        return seen + miss, get * bool(seen) + drawn_mode.list_steps(k.style, k.reap, S, k.effects, miss)
    return seen + pack_gates.c_list(kit_of(st), grows=bool(st.get("finished"))), get * bool(seen) + [f"write {pack_parts.list_file(P(st, 'reap'))}, one line per effect: `D07 | post_opener | VIDEO_ID@0:12.0 | 11.0 | what it is | main`",
                                           f"{S}/analyze.py pack init {P(st, 'reap')} --out {P(st, 'style')} --name \"a name of your own\""]


def k_build(st):
    if drawn(st):
        s, cam = P(st, "style"), drawn_mode.camera(P(st, "style"), S)
        return more_effects.guard(st, s) + pack_gates.c_build(kit_of(st), bool(st.get("waived", {}).get("backlog"))), \
            [f"L01 and the hero first, everybody looks at that picture; then up to four builders with {s / 'BUILDER.md'}: cast, sets and props, moves and jokes, transitions with camera and signs",
             f"each entry: {s.name}/toon/shots/<name>.js (`{cam} still {s / 'toon'} 1,3` while drawing), {s.name}/parts/<ID>.json, then `{S}/drawn.py demo {s} <ID>,<ID>` and `{S}/compare.py prove {s} --only <ID>,<ID>`"]
    return more_effects.guard(st, P(st, "style")) + pack_gates.c_build(kit_of(st), bool(st.get("waived", {}).get("backlog"))), \
        [f"build the page from its reference with real pictures, and fill {P(st, 'style').name}/parts/<ID>.json (steps/1-pack.md). No other file is written by hand"]


def k_film(st):
    main, first, rest = main_wave(st)
    look = [f"look: main effects {len(main) - len(first)} of {len(main)} filmed" + (f", left: {', '.join(first)}" if first else ": the film's scenes can be built")] if main else []
    return pack_gates.c_film(kit_of(st)), look + [f"{S}/compare.py prove {P(st, 'style')} --only <ID>,<ID>   (without --only: all that changed)"]


def k_faults(st):
    return pack_gates.c_faults(kit_of(st)), [f"{S}/compare.py prove {P(st, 'style')} --only <ID>,<ID>   after the repair",
                                             "a false alarm: `- D10 text-cut: why it is right` in style/proof/DISMISSED.md"]


def k_review(st):
    return pack_gates.c_review(kit_of(st)), [f"{S}/run.py review --dir {Path(st['dir']).as_posix()}   (sheets of what has no verdict yet)",
                                             "give the folder it names to an agent that built nothing here and knows nothing of your opinion. Alone: answer the sheets yourself, from the pictures only"]


def k_kit(st):
    return pack_gates.c_kit(kit_of(st)), [f"{S}/analyze.py pack reel {P(st, 'style')} [--audio-sources FILE]"]


# ---- film
def c_intake(st):
    miss = [f"{k} not recorded (start --{k} ...)" for k in ("ref", "content", "output") if not st.get(k)]
    return miss, [f"{S}/run.py start --dir {st['dir']} --job film --ref ... --content SCRIPT.txt|VOICE.mp3 --output {st.get('output') or profile_file.usual(profile_file.read() or profile_file.DEFAULTS)}"]


def c_analyse(st):
    reap = P(st, "reap")
    cands = [reap / "merged.json", Path(st["dir"]) / "analysis" / "merged.json"] + list((Path(st["dir"]) / "analysis").glob("*/analysis.json"))
    if any(p.exists() for p in cands) or (from_list(st) and (P(st, "style") / "fingerprint.json").exists()):
        return [], []
    return ["no measured analysis (reap/merged.json or analysis/*/analysis.json)"], \
        [f"{S}/analyze.py channel all URL --out {reap}", f"{S}/analyze.py REF.mp4 --out {st['dir']}/analysis/<id>"]


def c_film_spec(st):
    sm = next((p for p in (Path(st["dir"]) / "STYLE.md", P(st, "style") / "STYLE.md") if p.exists()), None)
    miss = []
    if not sm:
        miss.append("STYLE.md missing")
    else:
        t = read(sm)
        if "TODO" in t:
            miss.append(f"{sm.name} still has TODO")
        if not re.search(r"feasibility", t, re.I):
            miss.append("STYLE.md has no Feasibility table")
        bd = read(P(st, "style") / "BREAKDOWN.md") + read(Path(st["dir"]) / "BREAKDOWN.md")
        for i in inv_state(st)[4]["device"]:
            if not re.search(rf"^###\s+{re.escape(i)}\b", t + "\n" + bd, re.M):
                miss.append(f"labelled device {i}: no `### {i}` section in STYLE.md / BREAKDOWN.md")
    if not st.get("confirmed", {}).get("spec"):
        miss.append(TELL + "`run.py confirm spec --how ...` (the steps after this one do not wait for it)")
    return miss, ["steps/2-plan.md; references/style-spec-template.md, references/feasibility.md", f"{S}/run.py confirm spec --how \"...\""]


def c_plan(st):
    b = P(st, "build")
    miss = []
    spoken = [] if any((b / n).exists() for n in ("words.json", "transcript.json")) else voice_over.todo(st, f"{S}/voice.py", f"{S}/onboard.py")
    if not any((b / n).exists() for n in ("words.json", "transcript.json")):
        miss.append(f"no word timings in {b} (words.json / transcript.json)" + (": the voice-over is not made yet" if spoken else ""))
    for n in ("plan.json", "timeline.json"):
        if not (b / n).exists():
            miss.append(f"{b / n} missing")
    if not miss:
        try:
            jobs=fidelity_targets(st,save_map=True)
            if not jobs and jload(P(st,"style")/"style.json").get("devices"):
                miss.append("no reference beats assigned. Inspect the shot plan and measured examples before sourcing")
        except (ValueError,TypeError,KeyError) as exc:
            miss.append(f"reference mapping: {exc}")
    look = []
    if (b / "plan.json").exists():                           # before any shot is built: how the cards and devices add up
        import shotbook
        stop, warn = shotbook.plan_check(b / "plan.json", P(st, "style") / "style.json", b / "timeline.json", P(st, "style") / "DNA.md", Path(st["dir"]))
        todo_kit = set(main_wave(st)[2]) if main_wave(st)[0] else set()
        late = [f"{r['id']} {d}" for r in shotbook.plan_rows(b / "plan.json", b / "timeline.json")[0] for d in shotbook.devices_named(r) if d in todo_kit]
        if late:
            warn.append(f"these use devices of the second wave, not proven yet: {', '.join(late[:12])}. Build them first")
        shotbook.save(b / "PLAN_CHECK.md", "# The plan before any shot is built\n\n" + "\n".join([f"- STOP {x}" for x in stop] + [f"- look {x}" for x in warn] or ["Nothing to say."]) + "\n")
        miss += stop
        look = [f"look: {x}" for x in warn]
        if not miss and not P(st, "final").exists():          # last: somebody who did not write it reads it, before anything is built
            import plan_reader
            miss += plan_reader.open_rows(Path(st["dir"]), b, P(st, "style"), P(st, "project"))
    heard, timed = any((b / n).exists() for n in ("words.json", "transcript.json")) or (Path(st["dir"]) / "analysis" / "voice" / "transcript.json").exists(), (b / "timeline.json").exists()
    order = [] if heard else [f"{S}/analyze.py input/voice.mp3 --transcribe --out analysis/voice   (in the background)"]
    order += [] if (b / "plan.json").exists() else ["write build/SCENES.md, then build/plan.json (steps/2-plan.md, 4 to 7)"]
    order += [] if timed else [f"{S}/build_timeline.py {b / 'plan.json'} --words analysis/voice/transcript.json --out {b / 'timeline.json'}"]
    return miss, spoken + look + order + [f"{S}/shotbook.py plan {b / 'plan.json'} --style {P(st, 'style') / 'style.json'}   (black cards, repeated devices, share of real pictures: all of it free to change now)",
                  "steps/2-plan.md: devices are chosen from their usage entries (trigger, needs, not when)",
                  "a line that names real things (features, places, products, changes) shows those things; a list card only "
                  "where the reference uses one for that kind of line (RULES.md, R13)"]


def fidelity_targets(st, save_map=False):
    build = P(st, "build")
    timeline, plan = jload(build / "timeline.json"), jload(build / "plan.json")
    style = jload(P(st, "style") / "style.json")
    if not isinstance(timeline, dict) or not timeline.get("shots") or not isinstance(plan, (dict, list)):
        raise ValueError("need plan.json and a timed shots list in timeline.json")
    if not isinstance(style, dict):
        raise ValueError("style.json missing or unreadable")
    jobs = film_fidelity.targets(timeline, plan, style, read(P(st,"reap")/"inventory"/"CATEGORIES.md"))
    if save_map:
        (build / "reference-beats.json").write_text(json.dumps(jobs, indent=2), encoding="utf-8")
    return jobs


def fix_pass(st):
    """route C: ONE end review (gate + pair sheet + fresh reviewer) and ONE fix pass. After the fix pass the film is newer
    than the review; that is complete when review/BYEYE.md has a `## Fix pass` section naming the fixed shots' stills
    (existing image files, newer than the reviewed render's gate). No gate re-run, no second review."""
    if not shotbook_route(st):
        return False
    t = read(P(st, "review") / "BYEYE.md")
    m = re.search(r"^##\s*Fix pass\s*$(.*?)(?=^##\s|\Z)", t, re.M | re.S | re.I)
    if not m:
        return False
    rv = P(st, "review")
    imgs = [rv / x for x in re.findall(r"([\w./-]+\.(?:jpg|png))", m.group(1))]
    imgs = [x for x in imgs if x.is_file()]
    return bool(imgs) and min(mtime(x) for x in imgs) >= mtime(P(st, "qa")) - 1


def c_fidelity(st):
    if not P(st, "final").is_file():
        return ["waits for render: the planned reference beats are compared with the final frames"], []
    if shotbook_route(st):
        fold, movie = P(st, "review") / "fidelity", P(st, "final")
        sheets = sorted(fold.glob("pairs_*.jpg")) if fold.exists() else []
        if not sheets:
            return [f"no pair sheet of the final film ({fold}/pairs_*.jpg)"], [
                f"{S}/stills_check.py check {P(st, 'project')} --video {movie} --out {fold}  (ours vs reference, "
                "every shot, from the final frames)"]
        if min(mtime(x) for x in sheets) < mtime(movie) and not fix_pass(st):
            return ["the final pair sheet is older than the film: make it again from the final render (or list the "
                    "fixed shots' stills in BYEYE.md `## Fix pass`: one review + one fix pass is complete)"], []
        return [], []
    todo = ["check build/reference-beats.json against the narration and the measured sequences",
            "references/comparing.md: restore the missing content and motion in the one fix pass, inspect the pairs"]
    try:
        jobs = fidelity_targets(st, save_map=True)
    except ValueError as exc:
        return [str(exc)], todo
    if not jobs:
        style = jload(P(st,"style")/"style.json")
        if style.get("devices"):
            return ["no reference beats assigned despite measured devices. Map a representative shot or supply a source-specific base treatment"],todo
        return [], todo
    movie = P(st, "final")
    folder = P(st, "review") / "fidelity"
    errors = film_fidelity.compare(jobs, P(st, "reap"), movie, folder)
    return errors, todo


def c_sourcing(st):
    d, b = Path(st["dir"]), P(st, "build")
    miss = []
    cr = d / "CREDITS.md"
    if not cr.exists() or len(read(cr).strip().splitlines()) < 3:
        miss.append("CREDITS.md missing or empty")
    if not any((b / n).exists() for n in ("selection.json", "picks.json")):
        miss.append(f"no picks ({b}/selection.json)")
    miss.extend(asset_rows(d / "ASSETS.md"))
    clean, seen = P(st, "review") / "CLEAN.md", set(re.findall(r"^\s*-\s*asset\s+(\S+?)\s*:\s*\S", read(P(st, "review") / "DISMISSED.md"), re.M))
    if not clean.exists():
        miss.append(f"{clean} missing: {S}/asset_check.py {P(st, 'project') / 'assets'} --kit {P(st, 'style') / 'pack' / 'assets'} --out {P(st, 'review')}")
    miss.extend(f"{n}: {w}" for n, w in re.findall(r"^- look (\S+?): (.*)$", read(clean), re.M) if n not in seen)
    if (d / "ASSETS.md").exists() and (b / "plan.json").exists():
        import filler_check
        miss.extend(f"{i}: {why} | line: {line[:90]} | picture: {shown[:90]} (the subject itself, or `- filler {i}: why` in review/DISMISSED.md)"
                    for i, line, shown, why in filler_check.check(d, plan=b / "plan.json")[0])
    return miss, [f"{S}/source.py capture {"" if host.YOUTUBE else "yt|"}page|pdf / library / cut / verdicts / real / posts / stock / vision / pick",
                  "ASSETS.md: one line per visual, `- SHOT: real|capture|alt|drawn|procedural | URL or file | what it "
                  "shows` (nothing real is redrawn: no picture found = another shot). steps/3-source.md"]


ASSET_KINDS = ("real", "capture", "alt", "drawn", "procedural")


def asset_rows(path):
    """the asset manifest: where every visual comes from, and why a drawn one could not be the real thing"""
    t = read(path)
    if not t.strip():
        return [f"{path.name} missing: list every visual with its source ({' / '.join(ASSET_KINDS)})"]
    miss, n = [], 0
    for line in t.splitlines():
        m = re.match(r"^\s*[-*]\s*([^:|]+):\s*([A-Za-z-]+)\s*\|(.*)$", line)
        if not m:
            continue
        n += 1
        shot, kind, rest = m.group(1).strip(), m.group(2).lower(), m.group(3)
        if kind not in ASSET_KINDS:
            miss.append(f"ASSETS.md {shot}: '{kind}' is not one of {', '.join(ASSET_KINDS)}")
        elif kind in ("real", "capture", "alt") and not re.search(r"https?://|[\w-]+\.(png|jpe?g|webp|mp4|mov|webm|pdf|svg)\b", rest, re.I):
            miss.append(f"ASSETS.md {shot}: {kind} without a source URL or file")
        elif kind == "drawn" and not re.search(r"\bas in\s+[\w-]{4,}@\d|\basked\s*:\s*\S+", rest, re.I):
            miss.append(f"ASSETS.md {shot}: a drawn picture is only for what the channel itself draws (`as in VIDEO@9:32`) or what the user asked "
                        f"for (`asked: their words`). Find the real one (source.py capture / real / posts) or change what the shot shows")
        elif kind == "procedural" and not re.search(r"\b(map|chart|graph|diagram|arrow|line|counter|number|timeline|route|title|caption|text|type|"
                                                    r"transition|motion graphic|background|ground|light|explanation|environment)", rest, re.I):
            miss.append(f"ASSETS.md {shot}: procedural is for maps, charts, arrows, type and grounds, never for a picture of a real thing")
    if n < 3:
        miss.append(f"ASSETS.md has {n} asset lines: one per visual (`- SHOT: kind | source | what it shows`)")
    return miss


def c_build(st):
    pr = P(st, "project")
    first = main_wave(st)[1]
    if first and not built(st):                              # only for a kit that names its main devices
        return [f"waits for the pack's main devices ({', '.join(first)}): plan, sources and sound go on meanwhile, and scenes can be written on the devices' "
                "arguments; the second wave may still be in work"], []
    rep = jload(pr / "build_report.json")
    miss = []
    if rep is None:
        miss.append(f"{pr / 'build_report.json'} missing (hf_build.py, or shotbook.py book for route C)")
    elif rep.get("blocking"):
        miss.append(f"build_report.json has blockers: {', '.join(list(rep['blocking'])[:6])}")
    if not (pr / "parts.json").exists() and not (pr / "index.html").exists():
        miss.append("no built project (parts.json / index.html)")
    return miss, camera_ahead(st) + [f"{S}/shotbook.py book ...  (exit 0 = no blocker), steps/4-build.md; route B: hf_build.py, references/other-routes.md"]


def camera_ahead(st):
    """scenes are written and nothing is filmed meanwhile: the one job that costs a film its hour when it starts late"""
    pr, tl = P(st, "project"), jload(P(st, "build") / "timeline.json")
    n = len(list((pr / "build" / "shots").glob("*.json")))
    if n < 3 or P(st, "final").exists() or (pr / "renders" / "pieces" / "watching").exists():
        return []
    tl = tl if isinstance(tl, dict) else {}
    end = tl.get("total") or max((float(s.get("end") or 0) for s in tl.get("shots", [])), default=0)
    return [f"{n} scenes are written and no camera films them: start it now, in the background: {S}/fast_render.py {pr} --out {pr / 'renders'} --watch --stay --total {end or 'SECONDS'} "
            f"--theme {P(st, 'style') / 'pack' / 'theme.css'} --look {P(st, 'style') / 'look.json'} --fade {tl.get('fade', 0)} --black {tl.get('black', 0)}"]


def parts_of(st):
    pr = P(st, "project")
    pj = jload(pr / "parts.json")
    if pj and pj.get("parts"):
        return [pr / f"part{i + 1}.html" for i in range(len(pj["parts"]))]
    return [pr / "index.html"]


def shotbook_route(st):
    """route C (shotbook.py): one hand-built sub-composition per shot, each paired with its reference moment"""
    rep = jload(P(st, "project") / "build_report.json") or {}
    return rep.get("route") == "shotbook"


def built(st):
    return (P(st, "project") / "build_report.json").exists()


def c_audit(st):
    if not built(st) and not any(p.exists() for p in parts_of(st)):
        return ["waits for build: there is no project to audit"], []
    rows = dismissed(st)
    au = P(st, "audit")
    miss = []
    parts = parts_of(st)
    route_c = shotbook_route(st)
    for i, ph in enumerate(parts, 1):
        # route C: the stills check (stills_check.py, one snapshot pass) replaces the Chrome audit
        names = ((au / "STILLS.md",) if route_c else ()) + (au / f"part{i}" / "FINISH_AUDIT.md", au / "FINISH_AUDIT.md")
        md = next((p for p in names if p.exists()), None)
        if not md:
            miss.append(f"no audit for {ph.name} ({au}/STILLS.md: stills_check.py check)" if route_c
                        else f"no audit for {ph.name} ({au}/part{i}/FINISH_AUDIT.md)")
            continue
        if route_c and md.name == "STILLS.md":
            t = read(md)
            m = re.search(r"finish rules: (\d+) of (\d+) shots measured", t)
            if not m or m.group(1) != m.group(2):
                miss.append("STILLS.md: the finish rules were not measured on every shot: run stills_check.py check again")
            if "MISSING stills" in t:
                miss.append("STILLS.md: stills missing, snapshot every time of `stills_check.py times`")
            for sheet in sorted(au.glob("pairs_*.jpg")):
                if mtime(sheet) < mtime(ph):
                    miss.append(f"{sheet.name} is older than the project: run stills_check.py again")
                    break
        if mtime(md) < mtime(ph):
            miss.append(f"{ph.name} changed after its audit: audit it again")
        for line in read(md).splitlines():
            tilt = re.match(r"^\|\s*([BW]\d+)\s*\|\s*([\d:.]+)\s*\|\s*tilt\s*\|", line, re.I)
            if tilt:
                miss.append(f"part{i} {tilt.group(1)} tilt at {tilt.group(2)}: align the text and its parent "
                            "throughout the shot, then repeat the audit. A dismissal cannot clear tilt.")
                continue
            m = re.match(r"^\|\s*(B\d+)\s*\|\s*([\d:.]+)\s*\|\s*([\w-]+)\s*\|", line)
            if m:
                ok = is_dismissed(rows, m.group(3), tag=f"part{i} {m.group(1)}")
                if ok is None:                              # by check and time: a row's number changes at each run
                    mi, _, se = m.group(2).rpartition(":")
                    ok = is_dismissed(rows, m.group(3), t=int(mi or 0) * 60 + float(se))
                if ok is None:
                    miss.append(f"part{i} {m.group(1)} {m.group(3)} at {m.group(2)}: fix it, or dismiss it in review/DISMISSED.md "
                                f"as `- {m.group(3)} <seconds>: why (image looked at)`")
                elif not ok:
                    miss.append(f"part{i} {m.group(1)}: the dismissal names no existing image - look at the frame and cite it")
    if route_c:
        return miss, [f"{S}/stills_check.py rules {P(st, 'project')}  (finish rules, no stills needed: fix these first)",
                      f"{S}/stills_check.py times {P(st, 'project')}  -> snapshot those times (steps/5-check-and-render.md) -> "
                      f"{S}/stills_check.py check {P(st, 'project')} --stills DIR; look at audit/pairs_*.jpg"]
    return miss, [f"{S}/qa_gate.py audit {P(st, 'project')} --out {au} [--part N]  (route B, references/other-routes.md)"]


def c_origin(st):
    if not built(st):
        return ["waits for build: no scene to look at yet"], []
    if not shotbook_route(st):
        return [], []
    import origin_check
    d, rv = Path(st["dir"]), P(st, "review")
    miss = [f"{s} {r}: {w}" for s, r, stop, w in origin_check.check(d) if stop] + origin_check.seen(rv, P(st, "project"))
    return miss, [f"{S}/origin_check.py check .  (references/other-routes.md)", f"{S}/origin_check.py sheet .  then the reviewer's {rv / 'REAL.md'}"]


def c_kit(st):
    """R29: every scene is a device, footage or a remix of devices, and a fresh reviewer could not pick the remixes out"""
    if not built(st):
        return ["waits for build: no scene to compare with the kit yet"], []
    if not shotbook_route(st):
        return [], []
    import kit_check
    rv, pr = P(st, "review"), P(st, "project")
    todo = [f"{S}/kit_check.py check {pr} --style {P(st, 'style')} --stills {pr / 'stills'} --out {rv}  (references/other-routes.md)",
            f"{S}/kit_check.py judge {pr} --out {rv}  (after the reviewer's KITBLIND.md)"]
    if not (rv / "KIT.md").exists() or mtime(rv / "KIT.md") < mtime(pr / "build_report.json"):
        return [f"{rv / 'KIT.md'} missing or older than the project: scenes not compared with the kit"], todo
    miss = [ln[8:] for ln in read(rv / "KIT.md").splitlines() if ln.startswith("- BLOCK ")]
    gone, known, _ = kit_check.verdict(rv)
    return miss + gone + [f"{s}: the reviewer saw that it is not from the channel: {why}" for s, why in known.items()], todo


def c_render(st):
    f = P(st, "final")
    miss = []
    if not f.exists():
        return [f"{f} missing"], ["steps/5-check-and-render.md: render, then finish_film.py (or pod_pipeline.py render)"]
    if mtime(f) < newest(parts_of(st)):
        miss.append("the film is older than the project: re-render")
    tl = jload(P(st, "project") / "timeline.json") or jload(P(st, "build") / "timeline.json") or {}
    want = tl.get("duration") or tl.get("total") or (tl.get("meta") or {}).get("duration")
    got = duration(f)
    if got is None:
        miss.append(f"{f.name} is not playable")
    elif want and abs(float(want) - got) > 0.2:
        miss.append(f"{f.name} is {got:.2f} s, the timeline is {float(want):.2f} s")
    return miss, ["steps/5-check-and-render.md: render, then finish_film.py"]


def c_gate(st):
    q, f = P(st, "qa"), P(st, "final")
    if not f.exists():
        return ["waits for render: the gate reads the finished film"], []
    j = jload(q)
    if not j:
        return [f"{q} missing"], [f"{S}/qa_gate.py {f} --project {P(st, 'project')} --timeline ... --voice ... --music build/stems/music_ducked.wav  (also when the film has no music: the stem is silent then)"]
    miss = []
    if mtime(q) < mtime(f) and not fix_pass(st):
        miss.append("qa_gate.json is older than the film: run the gate again (route C: or list the fixed shots' stills "
                    "in BYEYE.md `## Fix pass`; no gate re-run after the one fix pass)")
    if not j.get("complete", True) or j.get("errors"):
        miss.append(f"the gate did not complete: {j.get('errors')}")
    rows = dismissed(st)
    for c in j.get("checks", []):
        if not c.get("blocker") or not c.get("count"):
            continue
        for h in c.get("hits", []):
            t = h.get("t") if isinstance(h, dict) else h
            ok = is_dismissed(rows, c["check"], t=float(t) if t is not None else None)
            if ok is None:
                miss.append(f"{c['check']} at {float(t):.2f} s: fix it in the builder, or dismiss it in review/DISMISSED.md "
                            f"as `- {c['check']} {float(t):.2f}: why (image looked at)`")
            elif not ok:
                miss.append(f"{c['check']} at {float(t):.2f}: the dismissal names no existing image")
    return miss, ["look at every hit (frames around it): the real ones go into the one fix pass, the false ones into review/DISMISSED.md with an image. steps/5-check-and-render.md, references/editing-qa.md"]


def c_byeye(st):
    rv, q = P(st, "review"), P(st, "qa")
    if not P(st, "final").exists():
        return ["waits for render: the review is of the finished film"], []
    by = rv / "BYEYE.md"
    t = read(by)
    miss = []
    if not t:
        return [f"{by} missing: the by-eye pass of steps/5-check-and-render.md"], ["view every cut sheet, the shot sheet, part starts; listen"]
    if mtime(by) < mtime(P(st, "final")):
        miss.append("BYEYE.md is older than the film")
    sheets = sorted((q.parent / "cut_strips").glob("*.jpg")) if (q.parent / "cut_strips").exists() else []
    for s in sheets:
        if s.name not in t and s.stem not in t:
            miss.append(f"BYEYE.md does not mention {s.name}: view it")
    if shotbook_route(st):
        fold = rv / "fidelity"
        for sh in sorted(fold.glob("pairs_*.jpg")) if fold.exists() else []:
            if sh.name not in t:
                miss.append(f"BYEYE.md does not mention fidelity/{sh.name}: compare ours with the reference, shot by shot")
        fr = rv / "FRESH_REVIEW.md"
        ft = read(fr)
        if not ft:
            miss.append(f"{fr} missing: one fresh reviewer (a new agent that never saw the build) watches the final "
                        "film's frames and the pair sheet, and lists what a viewer would notice")
        else:
            if mtime(fr) < mtime(P(st, "final")) and not fix_pass(st):
                miss.append("FRESH_REVIEW.md is older than the film: the fresh review is of the delivered render "
                            "(or one fix pass after it, its stills listed in BYEYE.md `## Fix pass`)")
            for line in ft.splitlines():
                if re.search(r"\bOPEN\b", line):
                    miss.append(f"open fresh-review finding: {line.strip()[:120]}")
    else:
        for i, job in enumerate(fidelity_targets(st)):
            name = f"{i:03d}-{job['device']}.jpg"
            if name not in t:
                miss.append(f"compare review/fidelity/{name} by eye for content, timing and emphasis, name it in BYEYE.md")
    if shotbook_route(st):
        miss.extend(c_finish_eyes(st))
    if not re.search(r"^##\s*Findings", t, re.M | re.I):
        miss.append("BYEYE.md has no `## Findings` section")
    for line in t.splitlines():
        if re.search(r"\bOPEN\b", line):
            miss.append(f"open finding: {line.strip()[:120]}")
    return miss, [f"write {by}", f"{S}/stills_check.py byeye {P(st, 'project')} --out {rv / 'FINISH_BYEYE.md'}  (one row per shot to answer)"]


def c_deliver(st):
    d = Path(st["dir"])
    need = [P(st, "final"), d / "CREDITS.md"]
    miss = [f"{p} missing" for p in need if not p.exists()]
    if not any(p.exists() for p in (d / "STYLE.md", P(st, "style") / "STYLE.md")):
        miss.append("STYLE.md missing")
    return miss, []


# ---- a film in eight steps: what the gatekeeper found, read from its file; nothing is measured here
def other_route(st):
    """a project of hf_build.py: whole pages, no file for each scene"""
    rep = jload(P(st, "project") / "build_report.json") or {} if st.get("paths") else {}
    return bool(rep) and rep.get("route") != "shotbook"


def film_of(st):
    import gatekeeper
    return gatekeeper.Film(st["dir"], st["paths"])


def kit_given(st):
    """a kit that is there: its effects, its page on the channel and its numbers. Then the film studies nothing again"""
    s = P(st, "style")
    return bool((jload(s / "style.json") or {}).get("devices")) and (s / "DNA.md").exists() and (s / "fingerprint.json").exists()


def kit_next_door(st):
    """the folder of the kit that is being made at the same time (start --job both, --with), as the user would write it; None when it is finished or there is none"""
    d = Path(st["dir"]) / st["with"] if st.get("with") else None
    pk = jload(d / "RUN.json") if d else None
    return st["with"] if (pk or {}).get("job") == "pack" and not pk.get("finished") else None


def f_start(st):
    miss, todo = [], []
    if (near := kit_next_door(st)) and not kit_given(st):
        for fn in (c_setup, f_intake):
            m, t = fn(st)
            miss, todo = miss + m, todo + (t if m else [])
        return miss or [f"waits for the kit that is being made in {near}: nothing of the channel is studied twice. Meanwhile: facts, script, voice and material (steps 2 and 3)"], todo
    for fn in (c_setup, f_intake) if kit_given(st) else (c_setup, c_intake, c_analyse, c_sweep, c_inventory, c_categories, c_film_spec):
        m, t = fn(st)
        miss, todo = miss + m, todo + (t if m else [])
    return miss, todo


def f_intake(st):
    """with a kit the channel is known: only what the film is about, and its form"""
    miss, todo = c_intake(st)
    return [m for m in miss if not m.startswith("ref ")], todo


def f_material(st):
    import filler_check
    import origin_check
    d, b, miss = Path(st["dir"]), P(st, "build"), []
    if not (b / "plan.json").exists():
        return ["waits for plan: it says which pictures are needed"], []
    if len(read(d / "CREDITS.md").strip().splitlines()) < 3:
        miss.append(f"CREDITS.md missing or empty: {S}/credits.py . writes it from the lists in mat/ and names what has no address")
    if (d / "ASSETS.md").exists() or not any((d / "mat").glob("*.md")):
        miss += asset_rows(d / "ASSETS.md")
    if (P(st, "project") / "compositions").is_dir():
        miss += [f"{s}: {w}" for s, _, stop, w in origin_check.sources(d) if stop]
    if (d / "ASSETS.md").exists():
        miss += [f"{i}: {why} | line: {line[:90]} | picture: {shown[:90]} (the subject itself, or `- filler {i}: why` in review/DISMISSED.md)"
                 for i, line, shown, why in filler_check.check(d, plan=b / "plan.json")[0]]
    return miss, [f"{S}/source.py capture {"" if host.YOUTUBE else "yt|"}page|pdf / library / cut / verdicts / real / posts / stock / vision / pick",
                  "ASSETS.md or mat/*.md: one line for each visual, `- SCENE: real|capture|alt|drawn|procedural | address or file | what it shows`. steps/3-source.md"]


def f_build(st):
    first = main_wave(st)[1]
    film = film_of(st)
    if first and not film.shots():
        return [f"waits for the kit's main effects ({', '.join(first)}): plan, material and sound go on meanwhile"], []
    want = [str(x.get("id")) for x in (jload(P(st, "build") / "timeline.json") or {}).get("shots", []) if x.get("id")]
    if not want:
        return ["waits for plan: no scene has its time yet"], []
    have = {i for i, *_ in film.shots() if (film.project / "compositions" / f"{i}.html").exists()}
    gone = [i for i in want if i not in have]
    miss = [f"{len(gone)} of {len(want)} scenes are not written: {', '.join(gone[:20])}{' ...' if len(gone) > 20 else ''}"] if gone else []
    import gatekeeper
    m, why = gatekeeper.mix_of(film)
    return miss + ([why] if why else []), ["writers side by side, 5 to 8 scenes each: python shots/film.py tables (steps/4-build.md)", f"{S}/mix_audio.py mix ...   (the sound goes on beside the scenes)"]


def f_look(st):
    import gatekeeper
    film = film_of(st)
    if not film.shots():
        return ["waits for build: no scene is written yet"], []
    return gatekeeper.look_open(film), [f"{S}/run.py look --dir {Path(st['dir']).as_posix()}"]


def f_film(st):
    f, film = P(st, "final"), film_of(st)
    todo = [f"{S}/run.py film --dir {Path(st['dir']).as_posix()}"]
    if not f.exists():
        return ["waits for look: nothing is filmed for good before it is clean"] if f_look(st)[0] else [f"{f} missing"], todo
    miss = [] if (film.load().get("film") or {}).get("prints") == film.prints() else ["the film is older than its scenes, or was not made by run.py film"]
    want, got = (jload(P(st, "build" if film.drawn else "project") / "timeline.json") or {}).get("total"), duration(f)
    if got is None:
        miss.append(f"{f.name} is not playable")
    elif want and abs(float(want) - got) > 0.2:
        miss.append(f"{f.name} is {got:.2f} s, the timeline is {float(want):.2f} s")
    m, t = c_recordings(st)
    return miss + m, todo + (t if m else [])


def f_review(st):
    import gatekeeper
    film = film_of(st)
    if not P(st, "final").exists():
        return ["waits for film: the review is of the filmed film"], []
    return [m for m in gatekeeper.why_not(film) if m not in gatekeeper.look_open(film)], [f"{S}/run.py review --dir {Path(st['dir']).as_posix()}", f"give {film.review / 'ASK.md'} to one agent that built nothing here; then one round of repairs"]


def f_deliver(st):
    import gatekeeper
    film = film_of(st)
    r = film.load().get("released")
    if not P(st, "final").exists():
        return ["waits for review"], []
    ok = r and Path(r["file"]).exists() and (r.get("as_is") or not gatekeeper.why_not(film))
    miss = [] if ok else [f"not released: only a file in {film.out / 'send'} may be shown"]
    return miss + ([] if (Path(st["dir"]) / "CREDITS.md").exists() else ["CREDITS.md missing"]), [f"{S}/run.py release --dir {Path(st['dir']).as_posix()}"]


# ---- film of a drawn channel (lib/drawn_mode.py says what is right, drawn.py does the work)
def d_analyse(st):
    miss, _ = c_analyse(st)
    style = P(st, "style")
    return ([f"{style / 'fingerprint.json'} missing: the numbers this film is held against"] if miss else []), [f"{S}/fingerprint.py measure {P(st, 'reap')}/full/*.mp4 --out {style / 'fingerprint.json'}"]


def d_start(st):
    if kit_next_door(st) and not kit_given(st):
        return f_start(st)
    miss, todo = [], []
    for fn in (c_setup, f_intake, d_analyse) if kit_given(st) else (c_setup, c_intake, d_analyse, c_film_spec):
        m, t = fn(st)
        miss, todo = miss + m, todo + (t if m else [])
    return miss, todo


def d_plan(st):
    b = P(st, "build")
    miss = [f"no word timings in {b} (words.json / transcript.json)"] if not any((b / n).exists() for n in ("words.json", "transcript.json")) else []
    spoken = voice_over.todo(st, f"{S}/voice.py", f"{S}/onboard.py") if miss else []
    miss += [f"{b / n} missing" for n in ("plan.json", "timeline.json") if not (b / n).exists()]
    todo = spoken + ["steps/2-plan.md, the row for channels made in code; references/drawn-animation.md, 4: place, who, action, joke, camera, what comes back",
            f"{S}/analyze.py VOICE --transcribe", f"{S}/build_timeline.py ...", f"{S}/drawn.py plan {st['dir']}"]
    plan = jload(b / "plan.json")
    if plan is None:
        return miss or [f"{b / 'plan.json'} is no valid JSON"], todo
    stop, look = drawn_mode.check_plan(plan, jload(b / "timeline.json"), P(st, "style"))
    beats = [dict(id=str(s.get("id")), device=k) for s in drawn_mode.plan_rows(plan) for k in drawn_mode.as_list(s.get("kit"))]
    if not stop and jload(b / "reference-beats.json") != beats:  # what this film used of the kit: the kit notes it when the film is finished
        drawn_mode.dump(b / "reference-beats.json", beats)
    return miss + stop, [f"look: {x}" for x in look] + todo


def d_cast(st):
    pr, plan = P(st, "project"), jload(P(st, "build") / "plan.json")
    if not plan:
        return ["waits for plan: it says who and what is needed"], []
    miss = drawn_mode.toon_rows(pr, read(P(st, "style") / "DNA.md"), drawn_mode.built(P(st, "style")), drawn_mode.technique(P(st, "style")))
    if miss:
        return miss, [f"{S}/drawn.py start {st['dir']}"]
    return drawn_mode.cast_rows(plan, pr, P(st, "review") / "CAST.md"), \
        [f"{drawn_mode.camera(P(st, 'style'), S)} still {pr} 1,3,5   (a sheet of all people side by side, one picture of each place)",
         "review/CAST.md: `- hero: what you saw, front, side and from behind (cast_1.jpg)`, one line for each person and each place"]


def d_build(st):
    pr, tl = P(st, "project"), jload(P(st, "build") / "timeline.json") or {}
    ids = [str(s.get("id")) for s in tl.get("shots", []) if s.get("id")]
    if not ids:
        return ["waits for plan: no timed shots yet"], []
    import gatekeeper
    m, why = gatekeeper.mix_of(film_of(st))
    return drawn_mode.build_rows(ids, pr) + ([why] if why else []), [f"{S}/mix_audio.py mix ...   (steps/4-build.md, the sound; it goes on beside the shots)", f"{S}/drawn.py start {st['dir']}   (the seconds of the shots, after every change of the timeline)",
                                            "writers in parallel, one file shots/NN_name.js each (assets/drawn_starter/WRITER.md)", f"{drawn_mode.camera(P(st, 'style'), S)} strip {pr} 3-6   (look at every action like this)"]


STEPS = {
    "pack": [("setup", "Setup: tools present", c_setup),
             ("list", "The channel's videos, the list of effects, the channel on one page (DNA.md), the kit made", k_list),
             ("build", "Every effect has its page with real pictures, and its part", k_build),
             ("film", "Every effect is filmed as it is now, beside its reference", k_film),
             ("faults", "Nothing a viewer sees as a mistake", k_faults),
             ("review", "Second opinion: every effect compared with its original by a reviewer who did not build it", k_review),
             ("kit", "The reel, the map of music and sounds", k_kit),
             ("recordings", "Every sound of the reel is a credited recording", c_recordings)],
    # a film has eight steps; each asks for the finer checks by itself (lib/gatekeeper.py runs them). The finer questions stay in DETAILS
    "film": [("start", "Start: the kit, the content, the output", f_start),
             ("plan", "Script, voice, words with their times, a picture idea for every sentence", c_plan),
             ("material", "The real pictures and clips, each with its source", f_material),
             ("build", "Every scene is written, and the sound", f_build),
             ("look", "Looked at before filming: run.py look, nothing open", f_look),
             ("film", "Filmed: run.py film (it stays in out/held/)", f_film),
             ("review", "Looked at in motion, by the programs and by somebody fresh: run.py review", f_review),
             ("deliver", "Handed over: run.py release (out/send/), credits", f_deliver)],
    # a film whose kit is of a channel made in code (lib/drawn_mode.py, lib/drawn_road.py): the same eight steps, other contents: no footage to find, people and places to draw
    "drawn": [("start", "Start: the kit, the content, the output", d_start),
              ("plan", "Script, voice, words with their times, a drawn idea for every sentence", d_plan),
              ("material", "The people and places of this film, drawn and looked at before any shot; facts and sounds", d_cast),
              ("build", "Every shot is written, and the sound", d_build),
              ("look", "Looked at before filming: run.py look, nothing open", f_look),
              ("film", "Filmed: run.py film (it stays in out/held/)", f_film),
              ("review", "Looked at in motion, by the programs and by somebody fresh: run.py review", f_review),
              ("deliver", "Handed over: run.py release (out/send/), credits", f_deliver)],
}


def drawn(st):
    return bool(st.get("paths")) and drawn_mode.of(P(st, "style")) == "drawn"


def steps_of(st):
    """the steps of this job. A film whose kit is of a drawn channel has its own list; every other job keeps the one it always had"""
    if st["job"] == "film" and drawn(st):
        return STEPS["drawn"]
    return DETAILS["film"] if st["job"] == "film" and other_route(st) else STEPS[st["job"]]


# the finer questions a kit was once stopped by. `run.py check NAME` still answers each of them; none keeps a kit open any more
DETAILS = {"pack": [("reference", "Reference: 2-3 videos fetched (windows)", c_reference),
             ("sweep", "Sweep: 8+ whole videos at low resolution (most watched + picks)", c_sweep),
             ("measure", "Measure: analysis, devices, CHANNEL_STYLE.md", c_measure),
             ("dna", "The channel as a whole: one era, fingerprint, worlds, storyboarded scenes (DNA.md)", c_dna),
             ("inventory", "Inventory: every group of moments labelled (LABELS.md)", c_inventory),
             ("pack-init", "Style pack generated (style.json, reel, one composition per device)", c_pack_init),
             ("look", "Look: every device zoomed and described in BREAKDOWN.md", c_look),
             ("categories", "Categories: every catalogue category answered, camera / type / sound as pack outputs", c_categories),
             ("spec", "Spec: STYLE.md complete + feasibility told to the user", c_spec),
             ("rebuild", "Rebuild: every device composition rewritten, hyperframes check passes", c_rebuild),
             ("proof", "Proof per device: scored side by side against its reference moment, judged by eye", c_proof),
             ("reel", "Demo reel rendered after the last edit + reel sheet", c_reel),
             ("fidelity", "Compare every rendered device interval with its reference", c_reel_fidelity),
             ("compare", "Compare: every device side by side, review + verdicts after the fix pass in COMPARE.md", c_compare),
             ("backlog", "Every device found is built: BACKLOG.md empty", c_backlog),
             ("done-gate", "Final gate: analyze.py done passes", c_done_gate)]}


# the finer questions of a film, and the whole list of a project of another route (references/other-routes.md: hf_build.py, no scene files)
DETAILS["film"] = [("setup", "Setup: tools present", c_setup),
                   ("intake", "Intake: reference, content, output recorded", c_intake),
                   ("analyse", "Analyse the reference (measured)", c_analyse),
                   ("sweep", "Sweep: the reference videos whole at low resolution", c_sweep),
                   ("inventory", "Inventory: every group of moments labelled (LABELS.md)", c_inventory),
                   ("categories", "Categories: every catalogue category answered, camera / type / sound as concrete outputs", c_categories),
                   ("spec", "Spec: STYLE.md + feasibility told to the user", c_film_spec),
                   ("plan", "Script, voice-over word timings, plan, timeline", c_plan),
                   ("sourcing", "Sourcing: picks + CREDITS.md", c_sourcing),
                   ("build", "Build: shotbook.py book (or hf_build.py) with no blocker", c_build),
                   ("audit", "Check before the render: stills + pair sheet (route B: browser audit)", c_audit),
                   ("origin", "No placeholder filling the frame (R20)", c_origin),
                   ("kit", "Nothing outside the kit: every scene a device, footage or a remix nobody can pick out (R29)", c_kit),
                   ("render", "Render: final film, newer than the project, right length", c_render),
                   ("recordings", "Verify music and effects against source recordings", c_recordings),
                   ("fidelity", "Compare planned reference beats with the final frames", c_fidelity),
                   ("gate", "Post-render gate: every blocker fixed or dismissed with evidence", c_gate),
                   ("motion", "In motion: every arrival, box and scene end looked at frame by frame", c_motion),
                   ("feel", "Does it feel like the channel: fingerprint in range, blind test", c_feel),
                   ("byeye", "By-eye review: cut sheets, pair sheets, one fresh reviewer, no open finding", c_byeye),
                   ("deliver", "Deliver: film, STYLE.md, CREDITS.md", c_deliver)]
P = host.paths(P)                       # a program with an editor of its own ends a film there
STEPS["film"], STEPS["drawn"], DETAILS["film"] = host.steps("film", STEPS["film"], P), host.steps("drawn", STEPS["drawn"], P), host.steps("other", DETAILS["film"], P)


# ----------------------------------------------------------------------------------------------------------- commands
def state_of(st, key, fn):
    """-> (state, missing, todo, the user's words): one step, judged on its files. WAIT = there is nothing to judge yet"""
    w = None if key in ("recordings", "fidelity") or (st["job"] == "pack" and key in ("list", "film", "faults", "kit")) else st.get("waived", {}).get(key)
    try:
        miss, todo = fn(st)
    except Exception as e:      # a check that crashes is an open step, never a pass
        miss, todo = [f"check crashed: {type(e).__name__}: {e}"], []
    if not miss:
        return "DONE", miss, todo, w
    if w:
        return "WAIVED", miss, todo, w
    return ("WAIT" if all(m.startswith("waits for ") for m in miss) else "OPEN"), miss, todo, w


NOT_DONE = ("OPEN", "WAIT")


def only_to_tell(miss):
    """nothing is missing but telling the user: the steps after this one do not stand on it"""
    return all(m.startswith(TELL) for m in miss)


def evaluate(st):
    res, blocked = [], False
    for key, title, fn in steps_of(st):
        state, miss, todo, w = state_of(st, key, fn)
        if state == "DONE" and blocked:
            state = "DONE*"
        if state in NOT_DONE and not only_to_tell(miss):
            blocked = True
        res.append((key, title, state, miss, todo, w))
    now = dt.datetime.now().isoformat(timespec="seconds")
    passed, early = st.setdefault("passed", {}), set(st.get("early", []))
    # When each step FIRST passed. One that opens again keeps that time, unless it had only passed ahead of its turn
    # (an empty pack has no proof missing).
    for key, _, state, *_ in res:
        if state in NOT_DONE:
            if key in early:
                passed.pop(key, None)
            early.discard(key)
            continue
        if state != "DONE*":
            early.discard(key)
        elif key not in passed:
            early.add(key)
        passed.setdefault(key, now)
    st["early"] = sorted(early)
    return res


def step_minutes(st, res):
    """[(minutes, steps, open?)] in the order the steps passed. A step is seen to pass when run.py runs, so the minutes go from
    one pass to the next, and steps seen together share a row. The last row is the step that is open now."""
    at = lambda s: dt.datetime.fromisoformat(s)
    keys, rows = [r[0] for r in res if r[2] != "DONE*"], []
    prev = at(began(st))
    for t in sorted({v for k, v in st.get("passed", {}).items() if k in keys}):
        rows.append((max(0.0, (at(t) - prev).total_seconds() / 60), [k for k in keys if st["passed"].get(k) == t], False))
        prev = max(prev, at(t))
    now_open = next((r[0] for r in res if r[2] == "OPEN" and not only_to_tell(r[3])), None) or next((r[0] for r in res if r[2] in NOT_DONE), None)
    if now_open:
        rows.append((max(0.0, (dt.datetime.now() - prev).total_seconds() / 60), [now_open], True))
    return rows


# ------------------------------------------------------------------------------ the clock: pack and film, each from the start of the job
def began(st):
    return st.get("began") or st.get("created") or min(st.get("passed", {}).values(), default=dt.datetime.now().isoformat())


def twin(st):
    """the other half of the job (the film's pack, the pack's film), when they were started together or linked"""
    q = st.get("with")
    if not q:
        return None
    q = Path(q) if Path(q).is_absolute() else Path(st["dir"]) / q
    t = load(q) if (q / "RUN.json").exists() else None
    if t and t.get("more"):                                      # the kit grew later: beside this film stand the hours it was first built in
        t.update({k: t["more"]["was"].get(k) for k in ("created", "began", "finished")}, waits=t["more"]["was"].get("waits") or [], passed=t["more"]["was"].get("passed") or {})
    return t


def halves(st):
    """[(name, first minute, last minute, own minutes, waiting, running?)]: minutes counted from the start of the whole job"""
    both, first = [x for x in (st, twin(st)) if x], lambda x: dt.datetime.fromisoformat(x.get("created") or began(x))
    if len(both) == 2 and both[1].get("finished") and first(st) - dt.datetime.fromisoformat(both[1]["finished"]) > dt.timedelta(hours=3):
        both = both[:1]                                          # a film with a kit of last week: its clock starts with itself
    zero = min(dt.datetime.fromisoformat(x.get("created") or began(x)) for x in both)
    rows = []
    for x in sorted(both, key=lambda x: x["job"] != "pack"):
        if x.get("idle"):
            rows.append((x["job"], None, None, 0.0, 0.0, True))
            continue
        a = dt.datetime.fromisoformat(began(x))
        b = dt.datetime.fromisoformat(x["finished"]) if x.get("finished") else dt.datetime.now()
        ms = lambda s: (s - zero).total_seconds() / 60
        idle = sum(float(w["minutes"]) for w in x.get("waits", []))
        rows.append((x["job"], ms(a), ms(b), ms(b) - ms(a), idle, not x.get("finished")))
    return rows


def show_halves(st):
    rows = halves(st)
    for name, a, b, own, idle, open_ in rows:
        if a is None:
            print(f"{name}: not started")
            continue
        print(f"{name}: {own:.0f} min" + (f", {own - idle:.0f} without the {idle:.0f} min of waiting" if idle else "") +
              f"  (minute {a:.0f} to {b:.0f} of the job{', still open' if open_ else ', finished'})")
    if len(rows) == 2 and rows[1][1] is not None:
        same = max(0.0, min(rows[0][2], rows[1][2]) - max(rows[0][1], rows[1][1]))
        print(f"both: {max(r[2] for r in rows):.0f} min since the start, {same:.0f} of them with the two halves side by side")


def kinds_of_work(st):
    """the minutes per kind of work, from what the scripts wrote themselves (CLOCK.jsonl)"""
    end = dt.datetime.fromisoformat(st["finished"]).timestamp() if st.get("finished") else None
    return clock.lines(st["dir"], dt.datetime.fromisoformat(began(st)).timestamp(), end)


def steps_by_kind(st, res):
    """[(minutes, steps, open?, what those minutes were)]: no long step stands there as one word"""
    a, out = dt.datetime.fromisoformat(began(st)).timestamp(), []
    for m, keys, open_ in step_minutes(st, res):
        out.append((m, keys, open_, clock.split(st["dir"], a, a + m * 60) if m >= 1 else ""))
        a += m * 60
    return out


def effect_by_effect(st):
    """how the building went, from the files themselves: when a quarter, half, three quarters and all of the effects had their first clip,
    and which were filmed most often"""
    if st["job"] != "pack":
        return []
    style, a = P(st, "style"), dt.datetime.fromisoformat(began(st)).timestamp()
    seen = clock.films(st["dir"])
    first = sorted((min([t for t, ids in seen if i in ids], default=mtime(f)) - a) / 60 for i, f in
                   ((f.parent.parent.name, f) for f in (style / "proof").glob("*/ours/clip.mp4")))
    first = [m for m in first if m >= 0]
    if len(first) < 4:
        return []
    at = lambda q: f"{first[max(0, math.ceil(len(first) * q) - 1)]:.0f}"
    L = [f"Effects filmed for the first time: the first at minute {first[0]:.0f}, a quarter by {at(.25)}, half by {at(.5)}, three quarters by {at(.75)}, all {len(first)} by {at(1)}"]
    n = Counter(i for _, ids in seen for i in ids)
    again = [(i, k) for i, k in n.most_common(8) if k > 2]
    if again:
        L.append("Filmed most often: " + ", ".join(f"{i} {k} times" for i, k in again))
    return L


def show_minutes(st, res):
    rows = steps_by_kind(st, res)
    print("Time so far")
    show_halves(st)
    print("\n".join(kinds_of_work(st)))
    print("\n".join(effect_by_effect(st)))
    print("   min  step")
    for m, keys, open_, what in rows:
        print(f"  {m:4.0f}  {', '.join(keys)}{'  <- open now' if open_ else ''}{'   (' + what + ')' if what else ''}")
    print()


def how(t):
    """a line of help: a command to run, or something to do"""
    return t if t.startswith("look: ") else f"run: {t}" if re.match(r"(\([^)]*\) )?(python|npx|pip|cd) ", t) else f"do: {t}"


def show(st, res, verbose_key=None, everything=False, rules=True):
    print(f"job: {st['job']}  dir: {st['dir']}  ref: {st.get('ref')}")
    print(f"S={computer.quoted(SCRIPTS)}")
    if mode := drawn_mode.line(P(st, "style"), P(st, "reap")):
        print(mode)
    mark = {"DONE": "[x]", "DONE*": "[x]", "OPEN": "[ ]", "WAIT": "[.]", "WAIVED": "[~]"}
    first_open = next((r for r in res if r[2] == "OPEN" and not only_to_tell(r[3])), None) or next((r for r in res if r[2] in NOT_DONE), None)
    order = [k for k, _, _ in steps_of(st)]
    for key, title, state, miss, todo, w in res:
        if key not in order:
            print(f"{title}: {'nothing missing' if not miss else 'see below'}. This is information: it does not keep the kit open")
            continue
        i = order.index(key) + 1
        tail = "  (passes, but an earlier step is open)" if state == "DONE*" else ""
        tail += f"  ({miss[0]})" if state == "WAIT" else "  (only to tell the user: run.py confirm)" if state == "OPEN" and only_to_tell(miss) else ""
        tail += f"  (waived - user said: \"{w}\")" if state == "WAIVED" else ""
        print(f"{mark[state]} {i:2d}. {key:<10} {title}{tail}")
    print()
    if st["job"] == "pack":
        main, first, rest = main_wave(st)
        if main:
            print(f"Main devices: {len(main) - len(first)} of {len(main)} proven" + (f", left: {', '.join(first)}" if first else ": the film's scenes can be built") +
                  f". Second wave: {len(rest)} left\n")
    if st["job"] == "film" and not verbose_key and not drawn(st):
        try:
            beats = fidelity_targets(st)
        except (ValueError, TypeError, KeyError):
            beats = []
        if beats:
            print("Reference beats (build/reference-beats.json), see references/comparing.md:")
            for beat in beats[:12]:
                print(f"  {beat['shot']} {beat['start']:.2f}-{beat['end']:.2f}s: {beat['device']}  {beat['trigger']}")
    target = next((r for r in res if r[0] == verbose_key), None) if verbose_key else first_open
    if everything:                                            # finish: all that is open, in one pass
        for key, title, state, miss, todo, _ in (r for r in res if r[2] in NOT_DONE):
            print(f"OPEN: {key} - {title}")
            for m in miss[:40]:
                print(f"  - {m}")
            if len(miss) > 40:
                print(f"  ... and {len(miss) - 40} more in RUN_REPORT.md")
            for q in todo if state == "OPEN" else []:
                print(f"  {how(q)}")
    elif target:
        key, title, state, miss, todo, _ = target
        print(f"{'NEXT' if target is first_open else 'STEP'}: {key} - {title}  [{state}]")
        for m in miss[:60]:
            print(f"  missing: {m}")
        if len(miss) > 60:
            print(f"  ... and {len(miss) - 60} more (run.py check {key})")
        for t in todo:
            print(f"  {how(t)}")
        if state in NOT_DONE:
            if rules:
                rules_now(st, key)
            else:
                has_rules(key) and print("\nTHE RULES OF THIS STEP: `run.py status` hands them out. Read them before you begin it.")
            print("\nDo this step, then run `run.py status` again. You are not done until `run.py finish` prints FINISHED.")
    else:
        print("Every step is DONE. Run `run.py finish`.")


def has_rules(step):
    import rulebook
    return any(step in r["when"] for r in rulebook.load().values())


def rules_now(st, step):
    """the rules of the step that is open, and of no other: nobody has to remember a page read an hour ago"""
    try:
        import rulebook
        card = rulebook.card(step, drawn=drawn_mode.of(P(st, "style")) == "drawn")
    except (ImportError, OSError, ValueError) as e:
        card = f"the rules could not be read ({e})"
    if card:
        print(f"\nTHE RULES OF THIS STEP (all of one: run.py rules R12)\n{card}")


def cmd_rules(a):
    import rulebook
    print(rulebook.page(a.what))


def gate_film(a):
    st = load(a.dir)
    if st["job"] != "film":
        sys.exit("this is a kit: its checks are run.py review and run.py finish")
    note_began(st)
    save(a.dir, st)
    return st, film_of(st)


def flat(st, *keys):
    """what the named steps of a film of a drawn channel still miss"""
    return [f"{k}: {m}" for k, _, fn in steps_of(st) if k in keys for m in fn(st)[0]]


def say(x):
    print(x, flush=True)


def cmd_look(a):
    import gatekeeper
    st, film = gate_film(a)
    if other_route(st):
        sys.exit("this film is looked at with references/other-routes.md")
    sys.exit(1 if gatekeeper.look(film, say, a.all) else 0)


def cmd_film(a):
    import gatekeeper
    st, film = gate_film(a)
    if other_route(st):
        sys.exit("this film is made with references/other-routes.md")
    code = host.film(film, say)
    if code is not None:
        sys.exit(code)
    sys.exit(gatekeeper.film_it(film, say, ["--fresh"] if a.fresh else []))


def cmd_release(a):
    import gatekeeper
    st, film = gate_film(a)
    more = flat(st, "audit", "render", "recordings", "fidelity", "gate", "motion", "feel", "byeye") if other_route(st) and not film.drawn else \
        [f"recordings: {m}" for m in c_recordings(st)[0]]
    if a.as_is and len(a.as_is.split()) < 3:
        sys.exit("quote the user's own words: run.py release --as-is \"...\"")
    if a.as_is and (st.get("profile") or {}).get("unattended"):
        sys.exit("this job was started with nobody there (--unattended): no user can have said that. Repair what is open; the film waits in out/held/ until they are back")
    code = host.release(film, say, a.as_is, more)
    sys.exit(gatekeeper.release(film, say, a.as_is, more) if code is None else code)


def cmd_both(a):
    """one job, two halves in one folder: DIR/pack and DIR/film, started together so that both clocks have the same zero"""
    d, now = Path(a.dir), dt.datetime.now().isoformat(timespec="seconds")
    user = {k.partition("=")[0]: k for k in a.set or []}
    for job, other in (("pack", "film"), ("film", "pack")):
        sub = argparse.Namespace(**{**vars(a), "music": getattr(a, "music", None) if job == "film" else None, "dir": str(d / job), "job": job, "no_awake": a.no_awake or job == "film", "with_": f"../{other}", "at": now,
                                    "set": [v for k, v in user.items() if (k in ("reap", "style")) == (job == "pack")]})
        if job == "film":
            pk = load(d / "pack")
            sub.set += [f"{k}={v if Path(v).is_absolute() else '../pack/' + v}" for k, v in ((k, pk["paths"][k]) for k in ("reap", "style"))]
        print(f"\n=== {job}")
        cmd_start(sub)


def cmd_start(a):
    if a.job == "both":
        return cmd_both(a)
    d = Path(a.dir)
    if getattr(a, "music", None):
        music_answer.read(a.music, "", d)                        # a wrong file name stops before anything is written
    d.mkdir(parents=True, exist_ok=True)
    p = d / "RUN.json"
    st = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    new = not st
    if st and a.job and st.get("job") != a.job:
        sys.exit(f"{p} is a {st['job']} job; use another --dir for a {a.job} job")
    st.setdefault("created", getattr(a, "at", None) or dt.datetime.now().isoformat(timespec="seconds"))
    if getattr(a, "with_", None):
        st["with"] = a.with_
        if a.job == "film" and not st.get("passed"):
            st["idle"] = True                                # made together with the pack: its own clock starts with the first work in it
    st.update({"dir": str(d.resolve()), "job": a.job or st.get("job") or "film"})
    _ROOTS[:] = [st["dir"]]
    if new:
        st["profile"] = {"open": True, **({"unattended": True} if getattr(a, "unattended", False) or profile_file.unattended() else {})}
    st.setdefault("paths", dict(DEFAULT_PATHS))
    if st["job"] == "pack" and new:
        st.setdefault("effects", "40")
    for k in ("ref", "content", "output", "effects"):
        if getattr(a, k, None):
            st[k] = getattr(a, k)
    if getattr(a, "output", None):
        st.get("profile", {}).pop("filled", None)                # named for this film: the usual shape does not come back
    profile_file.adopt(st)
    if getattr(a, "voice", None):
        st.setdefault("profile", {}).update(voice_id=a.voice, voice="make")
    for kv in a.set or []:
        k, _, v = kv.partition("=")
        if k not in DEFAULT_PATHS:
            sys.exit(f"unknown path {k}: one of {', '.join(DEFAULT_PATHS)}")
        st["paths"][k] = v
    pk = P(st, "style").parent
    if st["job"] == "film" and not st.get("with") and (jload(pk / "RUN.json") or {}).get("job") == "pack":
        st["with"] = str(pk)                                 # a film pointed at a pack's folder: the two clocks are shown together
    save(d, st)
    if getattr(a, "music", None):
        alone = getattr(a, "this_film", False) or st.get("profile", {}).get("unattended")      # nobody spoke for the later films: the kit stays as it is
        set_music(P(st, "style"), a.music, getattr(a, "said", None), st if st["job"] == "film" and (alone or music_answer.each_time(st)) else None)
    print(f"{p} written. Paths: " + ", ".join(f"{k}={v}" for k, v in st["paths"].items()))
    res = evaluate(st)
    st["awake"] = not a.no_awake
    save(d, st)
    if a.no_awake:
        if (d / awake.FILE).exists():
            print(awake.stop(d))
    elif any(r[2] in NOT_DONE for r in res):
        print(awake.start(d, a.awake_hours))
    shown = io.StringIO()
    with contextlib.redirect_stdout(shown):
        show(st, res, rules=False)             # status, the next command, brings the rules of the step
    print(shown.getvalue(), end="")
    if new and st["job"] == "film" and (late := voice_over.todo(st, computer.script("voice.py"), computer.script("onboard.py"))) and not profile_file.waits(st):
        there = " ".join(shown.getvalue().split())
        late = [x for x in late if " ".join(x.split()) not in there]          # the open step has said it already
        print("\nTHE VOICE COMES FIRST" + (":" if late else ": the lines above") + "".join("\n  " + x for x in late))
    if new and not (st["job"] == "pack" and st.get("with")):     # two halves started together: said once, after the second
        print("\n" + (first_use.block(computer.look(d), None, ["channel"] if st.get("ref") else ()) if profile_file.waits(st) else first_use.of_job(st)))
        if profile_file.waits(st):
            return                                               # the question about music is one of them
    ask_music(st)


def both_dirs(d):
    """DIR holds the two halves (start --job both): their folders"""
    d = Path(d)
    return [d / j for j in ("pack", "film") if (d / j / "RUN.json").exists()] if not (d / "RUN.json").exists() else []


def cmd_status(a):
    two = both_dirs(a.dir)
    if two:
        for k, d in enumerate(two):
            st = load(d)
            papers(st)
            res = evaluate(st)
            save(d, st)
            if not k:
                show_halves(st)
            print(f"\n=== {st['job']}")
            show(st, res)
            ask_music(st)
            ask_for_more(st, res)
        return
    st = load(a.dir)
    note_began(st)
    papers(st)
    res = evaluate(st)
    save(a.dir, st)
    show_minutes(st, res)
    if st.get("more"):
        print(more_effects.line(st, kit_of(st).effects) + "\n")
    line = awake.status(a.dir)
    if not line and st.get("awake") and any(r[2] in NOT_DONE for r in res):
        line = "The computer may go to sleep now: `run.py start --dir DIR` keeps it awake again"
    if line:
        print(line + "\n")
    show(st, res)
    if st["job"] == "film" and (told := gate_line(st)):
        print("\n" + told)
    ask_music(st)
    ask_for_more(st, res)


def gate_line(st):
    import gatekeeper
    told = host.line(film_of(st))
    return gatekeeper.line(film_of(st)) if told is None else told


def ask_music(st):
    """before the first film with a kit, until the user has answered: the block that tells the agent to ask. Afterwards the answer in one line"""
    if profile_file.waits(st):
        if not (st["job"] == "pack" and st.get("with")):
            print("\n" + first_use.still_open())
        return
    if profile_file.is_open(st) and st["job"] == "film" and not st.get("finished"):
        print("\n" + music_answer.line(P(st, "style"), st))      # --unattended: there is nobody to ask
        return
    if st["job"] == "film" and not st.get("finished"):
        print("\n" + (music_answer.question(P(st, "style"), st, computer.script("run.py")) or music_answer.line(P(st, "style"), st)))


def set_music(style, ask, words, film=None):
    """the answer into the kit, or with `film` into the RUN.json of that film alone"""
    a = music_answer.read(ask, words, film["dir"] if film else style)
    if film:
        film["music"] = a
        save(film["dir"], film)
    else:
        why = music_answer.keep(style, a)
        if why:
            sys.exit(f"the answer could not be kept: {why}")
    return a


def describe(st):
    """out/DESCRIPTION.txt of a finished film: the credits the user pastes. -> what finish prints"""
    f, d = P(st, "final"), Path(st["dir"])
    rows = (jload(recorded_audio.receipt(f)) or {}).get("sources") or []
    text, notes = music_answer.description(rows, P(st, "style"), st, read(d / "CREDITS.md"), read(d / "ASSETS.md"))
    p = P(st, "out") / "DESCRIPTION.txt"
    p.parent.mkdir(parents=True, exist_ok=True)
    st["description"] = music_answer.write(p, text, st.get("description") or "")
    save(d, st)
    said = [f"GIVE THE USER THIS TEXT in the message that hands over the film: it has to go into the video's description ({p}). It is ready to copy:", "-----", text, "-----"] if text else \
        ["Nothing in this film asks for a credit: there is no text for the video's description."]
    return "\n".join(said + [f"  {x}" for x in notes])


def music_told(st):
    """the first lines of the report: what was decided about music, and by whom"""
    n = sum(r.get("role") == "music" for r in (jload(recorded_audio.receipt(P(st, "final"))) or {}).get("sources") or [])
    if music_answer.holds(P(st, "style"), st)[0]:
        return music_answer.line(P(st, "style"), st)
    return (f"Music: NOBODY ANSWERED the question about music, so the film {f'was made with music ({n} tracks)' if n else 'was to have music, and there is none in it'}. Tell the user, and that a film without it "
            f"is one new mix away: `run.py music --dir {Path(st['dir']).as_posix()} no`")


def ask_for_more(st, res):
    """after the second film with a kit, until the user has answered: the block that tells the agent to ask. Nothing about the kit ever stops a film"""
    if st["job"] != "film" or not st.get("finished") or any(r[2] in NOT_DONE for r in res):
        return
    try:
        q = more_effects.question(P(st, "style"), P(st, "style").parent / "reap", computer.script("run.py"))
    except Exception as e:                                       # noqa: BLE001
        q = f"the kit could not be read for its films: {type(e).__name__}: {e}"
    if q:
        print("\n" + q)


def kit_can_grow(st):
    """a finished kit, and the first film made with it, tell the user how the kit gets effects its channel never had. After the second film it is part of the question
    (more_effects.question); then never again by itself: whoever asks gets the same words from `run.py idea`"""
    style = P(st, "style")
    try:
        b = more_effects.book(style)
        if st["job"] == "film" and (len(b["films"]) != 1 or b["answers"]) or any(x.get("said") == "own" for x in b["answers"]):
            return
        kit = (Path(st["dir"]) if st["job"] == "pack" else style.resolve().parent).resolve().as_posix()
        print("\n" + "\n".join(own_effects.invite(style, P(st, "reap") if st["job"] == "pack" else style.parent / "reap", computer.script("run.py"), computer.quoted(kit), "kit" if st["job"] == "pack" else "film")))
    except Exception as e:                                       # noqa: BLE001 - a hint never stops a finish
        print(f"\nThe kit could not be read for its ideas: {type(e).__name__}: {e}")


def first_video(st):
    """a kit that has made no film yet is handed over with an open door, not with a duty: the user looks at the effects, and says when a video starts. Only then the script or the voice-over is asked for"""
    if st["job"] != "pack" or st.get("with") or st.get("more"):
        return
    try:
        if more_effects.book(P(st, "style"))["films"]:
            return
    except Exception:                                            # noqa: BLE001 - a kit whose book cannot be read has made no film we know of
        pass
    print("\nSAY THIS TO THE USER, in their language, with the reel and the sheet of the effects. Then wait; start no video by yourself:\n"
          "  \"Your brand kit is done. Check your effects. If there is anything you want to change, let me know. And if you want to start on our first video, let me know.\"\n"
          f"They want a change: repair that effect, prove and review it again (`--only ID`), `run.py finish`. They want the first video: ask for one thing, \"Send me your script, or your finished voice-over (mp3).\", "
          f"then {S}/run.py start --dir FILM --job film --content SCRIPT.txt|VOICE.mp3 --set style={P(st, 'style').as_posix()} --set reap={P(st, 'reap').as_posix()}")


def note_film(st):
    """this film into the kit it points to (style/films.json)"""
    style = P(st, "style")
    if not (style / "style.json").exists():
        return
    try:
        n, why = more_effects.note_film(style, more_effects.film_facts(st["dir"], P(st, "project"), P(st, "build"), style, duration(P(st, "final")), st.get("created")))
        print(f"\nThe kit {'could not note this film: ' + why if why else f'has made {n} film' + 's' * (n != 1)}")
    except Exception as e:                                       # noqa: BLE001
        print(f"\nThe kit could not note this film: {type(e).__name__}: {e}")


def note_began(st):
    """a half started together with the other one begins when somebody first works in it, not when the folder was made"""
    if st.pop("idle", None):
        st["began"] = dt.datetime.now().isoformat(timespec="seconds")


def cmd_check(a):
    """that step and no other: the browser check of `rebuild` starts only here (and in finish). Of a film: one check of look or review alone, by the name it has in review/checks/"""
    st = load(a.dir)
    if st["job"] == "film":
        import gatekeeper
        film = gatekeeper.Film(st["dir"], st["paths"])
        code = gatekeeper.check_one(film, a.step, lambda *x: print(*x, flush=True), [i for i in (a.only or "").split(",") if i]) if film.shots() else None
        if code is not None:
            sys.exit(code)
        if a.step not in [k for k, _, _ in steps_of(st)]:
            sys.exit(f"no check called {a.step}. " + ("Of the shots: plan, drawing, cues; of the film: motion, fingerprint" if film.drawn else "Of the scenes: book, plan, clock, origin, empty, kit, assets, materials, rules, edges, cues, cuesheet; of the film: picture, motion, fingerprint, gate"))
    step = next(((k, t, f) for k, t, f in steps_of(st) + DETAILS.get(st["job"], []) if k == a.step), None)
    if not step:
        sys.exit(f"unknown step {a.step}: {', '.join(k for k, _, _ in steps_of(st))}" +
                 (f". Information only: {', '.join(k for k, _, _ in DETAILS[st['job']])}" if st["job"] in DETAILS else ""))
    note_began(st)
    st["browser"] = True
    state, miss, todo, w = state_of(st, step[0], step[2])
    st.pop("browser")
    new = load(a.dir)                                        # the browser check takes minutes: keep what others wrote meanwhile
    new.setdefault("cache", {}).update(st.get("cache", {}))
    if st.get("began") and new.pop("idle", None):
        new["began"] = st["began"]
    st = new
    order = [k for k, _, _ in steps_of(st)]
    if state in ("DONE", "WAIVED") and a.step in order and a.step not in st.get("early", []):
        if a.step not in st.setdefault("passed", {}) and any(k not in st["passed"] for k in order[:order.index(a.step)]):
            st["early"] = sorted({*st.get("early", []), a.step})        # passed ahead of its turn: the next status decides
        st["passed"].setdefault(a.step, dt.datetime.now().isoformat(timespec="seconds"))
    save(a.dir, st)
    show(st, [(step[0], step[1], state, miss, todo, w)], a.step)


def cmd_wait(a):
    st = load(a.dir)
    st.setdefault("waits", []).append({"minutes": a.minutes, "why": a.why, "at": dt.datetime.now().isoformat(timespec="seconds")})
    save(a.dir, st)
    print(f"{a.minutes:g} min of waiting noted ({a.why}); {sum(w['minutes'] for w in st['waits']):g} in all for the {st['job']}")


def cmd_mode(a):
    """the user's word: are the pictures of this channel made in code or not, and with which tool? Kept in the kit, for every film made with it"""
    st = load(a.dir)
    engine = (getattr(a, "engine", None) or "").lower()
    if engine and engine not in engines.E:
        sys.exit(f"no tool called {engine}. The tools make a technique, none of them a style:\n{engines.table()}")
    if a.mode:
        if len((a.said or "").split()) < 2:
            sys.exit("quote what the user said: run.py mode drawn --said \"...\"")
        drawn_mode.say(P(st, "style"), "drawn" if a.mode == "code" else a.mode, a.said, getattr(a, "sets", None) or "", engine)
        if drawn_mode.of(P(st, "style")) == "drawn" and (P(st, "style") / "style.json").exists():
            drawn_mode.starter(P(st, "style"), P(st, "reap"))
    elif engine:
        sys.exit(f"run.py mode drawn --engine {engine} --said \"what the user said\"")
    print(drawn_mode.line(P(st, "style"), P(st, "reap")) or "Mode: normal (neither the first pictures nor DNA.md say that they are made in code). Are they all the same? The user's word is enough: `run.py mode drawn --engine NAME --said \"...\"`.")
    if not a.mode:
        print(f"The tools:\n{engines.table()}")


def cmd_confirm(a):
    st = load(a.dir)
    st.setdefault("confirmed", {})[a.step] = {"how": a.how, "at": dt.datetime.now().isoformat(timespec="seconds")}
    save(a.dir, st)
    print(f"confirmed {a.step}: {a.how}")


def cmd_waive(a):
    st = load(a.dir)
    keys = [k for k, _, _ in steps_of(st) + [q for q in DETAILS.get(st["job"], []) if q[0] == "backlog"]]
    if a.step not in keys:
        sys.exit(f"unknown step {a.step}: {', '.join(keys)}")
    if (st["job"], a.step) in (("pack", "list"), ("pack", "film"), ("pack", "faults"), ("pack", "kit")) or a.step in ("setup", "start", "build", "look", "film", "review", "deliver", "done-gate", "gate", "audit", "render", "recordings", "fidelity", "dna", "motion", "feel") or drawn(st) and a.step == "material":
        sys.exit(f"{a.step} cannot be waived: it is what proves the result works")
    if len(a.user_said.split()) < 3:
        sys.exit("quote the user's own words (what they said that allows skipping this step)")
    st.setdefault("waived", {})[a.step] = a.user_said
    save(a.dir, st)
    print(f"waived {a.step}. It shows as [~] in every status and in RUN_REPORT.md, with the user's words.")


def cmd_review(a):
    st = load(a.dir)
    if st["job"] == "film":
        import gatekeeper
        film = film_of(st)
        if other_route(st):
            sys.exit("this film is reviewed with references/other-routes.md")
        code = host.review(film, say)
        if code is not None:
            sys.exit(code)
        sys.exit(1 if gatekeeper.review(film, say, a.all) else 0)
    papers(st)
    k = kit_of(st)
    only = [i for x in a.only or [] for i in x.replace(",", " ").split()] or [i for i in pack_gates.fresh(k) if k.done]
    if k.done and not only:
        sys.exit("nothing to review: none of the new effects has its page yet")
    mine = review_own(k, only)
    only = [i for i in only if i.upper() not in {x.upper() for x in k.effects if own_effects.is_own(k.effects[x])}]
    if mine and not only and k.done:
        save(a.dir, st)
        return
    got = pack_verdicts.new_rounds(P(st, "style"), P(st, "reap"), pack_gates.to_review(k), only)
    save(a.dir, st)
    if isinstance(got, str):
        sys.exit(got)
    got, left = got
    for x in left:
        print(f"  left out: {x}")
    print("One reviewer for each line, at the same time if you can. It built nothing here, and gets only this sentence:")
    for folder, n in got:
        print(f"  Read {folder.resolve() / 'ANSWERS.md'} and do what it says.      ({n} sheets)")
    print("Tell it nothing about the devices or what you think of them. Then run.py check review.")


def review_own(k, only):
    """the sheets of the effects the channel never made: do they belong to this kit, do they do what was asked. -> were there any"""
    low = {i.upper() for i in only}
    ids = [i for i in pack_gates.fresh(k) if own_effects.is_own(k.effects[i]) and (not low or i.upper() in low)]
    if not ids:
        return False
    blind = [i for i in ids if not own_effects.print_of(k.style, i)]
    v, open_ = own_effects.verdicts(k.style)
    asked = {i: f for f, _ in open_ for i, pr in ((jload(f / "key.json") or {}).get("prints") or {}).items() if pr == own_effects.print_of(k.style, i)}
    todo = [i for i in ids if i not in blind and i not in asked and (i not in v or v[i][2] != own_effects.print_of(k.style, i))]
    for i in blind:
        print(f"  left out: {i} is not filmed as it is now")
    for f in dict.fromkeys(asked.values()):
        print(f"{', '.join(i for i in asked if asked[i] == f)}: the sheets are there, nobody has answered yet. One reviewer who built nothing here gets only this sentence:")
        print(f"  Read {f.resolve() / 'ANSWERS.md'} and do what it says, then {f.name}/SECOND.md.")
    if not todo:
        if not asked:
            print("the user's own effects: nothing new to look at")
        return True
    got = own_effects.new_round(k.style, k.effects, todo)
    if isinstance(got, str):
        sys.exit(got)
    f, n = got
    print("One reviewer who built nothing here. It gets only this sentence:")
    print(f"  Read {f.resolve() / 'ANSWERS.md'} and do what it says, then {f.name}/SECOND.md.      ({n} sheets, {len(todo)} effects)")
    print("Tell it nothing about the effects or what you think of them. Then run.py check review.")
    return True


def papers(st):
    """the written files of a kit are made from its parts, whenever somebody asks how it stands: nobody has to run a command for them"""
    style = P(st, "style")
    if st["job"] != "pack" or not (style / "style.json").exists() or not any((style / "parts").glob("*.json")):
        return
    try:
        pack_parts.merge(style, P(st, "reap"))
    except (SystemExit, Exception) as e:                         # noqa: BLE001
        print(f"pack merge: {type(e).__name__}: {e}")
    _KIT.pop(st["dir"], None)


def updating(st):
    return bool(st.get("more")) and not st["more"].get("done")


def kit_job(folder):
    """(folder, state) of the kit: given its own folder, a film made with it, or a kit that was handed on without its RUN.json"""
    d, st = Path(folder), {}
    d = d / "pack" if both_dirs(d) and (d / "pack" / "RUN.json").exists() else d
    if (d / "RUN.json").exists():
        st = load(d)
        if st["job"] == "pack":
            return d, st
    style = P(st, "style") if st else next((x for x in (d / "style", d) if (x / "style.json").exists()), d / "style")
    if not (style / "style.json").exists():
        sys.exit(f"no kit in {style}: give --dir the folder of the kit, or of a film made with it")
    d = style.resolve().parent
    if (d / "RUN.json").exists():
        pk = load(d)
        if pk["job"] == "pack":
            return d, pk
        sys.exit(f"the kit lies in the folder of a film ({d}): give it a folder of its own, KIT/style, and use that as --dir")
    t = dt.datetime.now().isoformat(timespec="seconds")
    return d, dict(created=t, dir=str(d), job="pack", paths=dict(DEFAULT_PATHS, style=style.name), effects="all", ref=(jload(style / "style.json") or {}).get("source") or st.get("ref"), finished=t, passed={})


def cmd_music(a):
    two = both_dirs(a.dir)
    d = two[-1] if two else Path(a.dir)
    st = load(d) if (d / "RUN.json").exists() else {}
    film = st if st.get("job") == "film" else None
    style = P(st, "style") if st else next((x for x in (d / "style", d) if (x / "style.json").exists()), None)
    if not style:
        sys.exit(f"no kit and no film in {d}: give --dir the folder of the film or of its kit")
    if a.this_film and not film:
        sys.exit(f"--this-film needs the folder of a film, {d} is a kit")
    if music_answer.each_time(film):
        a.this_film = True                                       # they want to be asked for each video: an answer is for this one
    if a.answer:
        set_music(style, a.answer, a.said, film if a.this_film else None)
    print(music_answer.line(style, film))
    if a.answer and not a.this_film and film and film.get("music"):
        print("The kit has the new answer; this film keeps its own one (change it with --this-film)")
    if a.answer and film and P(film, "final").exists():
        miss = c_recordings(film)[0]
        print("The film that is there does not fit this answer yet:\n" + "\n".join(f"  {x}" for x in miss) if miss else "The film that is there fits this answer")


def cmd_more(a):
    d, st = kit_job(a.dir)
    style, reap = P(st, "style"), P(st, "reap")
    if a.no is not None:
        why = more_effects.answer(style, "no", a.no)
        sys.exit(f"the answer could not be kept: {why}") if why else print("Noted in style/films.json: nobody asks again. More effects can still be added at any time: run.py more --effects 10")
        return
    if a.undo:
        if not st.get("more"):
            sys.exit("no update to undo here")
        if not updating(st):
            sys.exit(f"the update of {st['more']['done'][:10]} is finished and films may use its effects: it is not undone. The copy of before is in {style / st['more']['kept']}")
        kept = st["more"]["kept"]
        back, aside = more_effects.undo(st, style, reap)
        save(d, st)
        print(f"The kit is as it was before the update: {len(back)} files put back, {len(aside)} begun ones moved to {style / kept / 'unfinished'}. New pictures stay in pack/assets, nothing uses them.")
        return
    if not a.effects:
        print("\n".join(more_effects.listing(style, reap)[0]))
        if st.get("more"):
            print(more_effects.line(st, kit_of(st).effects))
        print("Add some: run.py more --effects 10   (a number, all, or the ids and codes above). Nothing that is finished changes.")
        return
    why = more_effects.open_kit(st, style, reap, a.effects)
    if why:
        sys.exit(why)
    save(d, st)
    said = more_effects.answer(style, "more", " ".join(a.effects))
    _KIT.clear()
    papers(st)
    k, m = kit_of(st), st["more"]
    save(d, st)
    print(f"The kit is open for {len(m['ids']) + m['find']} more effects (about {more_effects.minutes(len(m['ids']) + m['find'], m['find'])} minutes, an estimate).")
    print(more_effects.line(st, k.effects))
    for i in m["ids"]:
        print(f"  {i} {more_effects.plain(k.effects[i])}: {more_effects.cut(k.effects[i].get('what'))}")
    if said:
        print(f"  (the answer is not kept: {said})")
    print(f"S={computer.quoted(SCRIPTS)}\nNEXT, from {Path(st['dir']).as_posix()}")
    for x in more_effects.steps(st, style, reap, S):
        print(f"  {how(x)}")
    print(f"Then as for every kit: run.py review (new effects only), pack reel, run.py finish --dir {Path(st['dir']).as_posix()}. It went wrong: run.py more --undo")


def cmd_idea(a):
    """an effect the channel never made: from the user's words, from another channel, from a picture (lib/own_effects.py)"""
    d, st = kit_job(a.dir)
    style, reap = P(st, "style"), P(st, "reap")
    kit = d.resolve().as_posix()
    kit = f'"{kit}"' if " " in kit else kit
    me = f"{computer.script('run.py')} idea --dir {kit}"
    acts = a.show or a.said or a.drop
    for k in ("like", "take"):                                   # words that stand behind the ids belong to the idea
        ids = [x for q in getattr(a, k) or [] for x in ([q] if " " in q.strip() else re.split(r"[ ,]+", q)) if x]
        if ids:
            setattr(a, k, [x for x in ids if re.fullmatch(r"[A-Za-z]\d+", x)])
            a.words = [*a.words, *(x for x in ids if not re.fullmatch(r"[A-Za-z]\d+", x))]
    if acts:
        if not updating(st):
            sys.exit("no new effect is open in this kit. Open one: run.py idea --dir KIT \"what it should show\"")
        ids, wrong = own_effects.ids_of(st, style, [acts[0]] if len(acts) else [])
        if wrong or not ids:
            sys.exit(wrong or "no new effect is open")
        if a.show:
            if len(ids) > 1:
                sys.exit("--show takes one effect at a time")
            got = own_effects.show(style, ids[0], a.show[1:], getattr(a, "raw", False))
            if isinstance(got, str):
                sys.exit(got)
            print("SHOW THE USER NOW, with one question in their own language: " + ("which one, and what should change?" if len(got) > 1 else "is it what you meant, and what should change?"))
            for n, f in got:
                print(f"  {n}: {f}")
            print(f"Their answer, in their own words: {me} --said {ids[0]} \"...\"" + ("" if own_effects.idea(style, ids[0])["shown"][-1]["moving"] else "      (`--yes` comes with the moving clip)"))
        elif a.said:
            for i in ids:
                note = own_effects.said(style, i, " ".join(a.said[1:]), a.yes)
                print(note or f"{i}: noted")
            print("\n".join(own_effects.lines(st, style, S)))
        else:
            for i in ids:
                own_effects.drop(st, style, i, " ".join(a.drop[1:]))
                print(f"{i} is out. What was made for it lies in {(style / 'own' / i / 'dropped').as_posix()}")
            if not st["more"]["ids"] and not st["more"].get("find"):
                more_effects.undo(st, style, reap)
                print("Nothing else was open: the kit is finished, as it was before")
            save(d, st)
        return
    if a.link:
        O = own_effects.other(style, a.link)
        todo = own_effects.other_steps(style, a.link, S)
        if todo:
            print(f"Another channel for this kit: its videos lie in {O.as_posix()}, beside the kit and never in it. Only the ideas come over, the look stays this kit's.")
            print(f"S={computer.quoted(SCRIPTS)}\nNEXT, from {kit}")
            for x in todo:
                print(f"  {how(x)}")
            return
        if not a.take:
            print(f"LET THE USER CHOOSE, in their own language: which of these should this kit get? Send them this one picture, it has all of them with their numbers:\n  {own_effects.choose_sheet(style, a.link).as_posix()}")
            for i, name, what, taken in own_effects.choices(style, a.link):
                print(f"  {i} {name}: {more_effects.cut(what)}" + (f"      (in the kit as {taken})" if taken else ""))
            print(f"Each one as it moves: {(O / 'strips').as_posix()}/<ID>.jpg. Say which three to five you would take, those this kit has nothing like, and why.")
            print(f"Then: {me} --from \"{a.link}\" --take X01 X04      (--like D07 D31: the effects of this kit they are made from; without it the nearest by their words)")
            return
        new, why = own_effects.take(st, style, reap, a.link, [x for q in a.take for x in re.split(r"[ ,]+", q) if x], a.like or (), " ".join(a.words))
        if why:
            sys.exit(why)
    else:
        words = " ".join(a.words).strip()
        if not words:
            got = own_effects.lines(st, style, S) if updating(st) else []
            print("\n".join(["Effects of the user's own that are open:", *got] if got else own_effects.invite(style, reap, computer.script("run.py"), kit, "asked")))
            return
        if not a.like:
            eff, built, _, _ = more_effects.stock(style, reap)
            print(f"\"{words}\"\nWhich two or three effects of this kit is it made from? Look at {own_effects.sheet_of_kit(style)}: the first gives ground, light and type, the second how a thing is shown, the third how it moves.")
            print("Nearest by their words (a proposal, your eyes choose):")
            for i in own_effects.near({k: v for k, v in eff.items() if k in built}, words):
                print(f"  {i} {more_effects.plain(eff[i])}: {more_effects.cut(eff[i].get('what'))}")
            print(f"Then the same line with them: {me} \"{words}\" --like D07 D31")
            return
        i, why = own_effects.from_words(st, style, reap, words, a.like, a.picture or ())
        if why:
            sys.exit(why)
        new = [i]
    save(d, st)
    more_effects.answer(style, "own", " ".join(a.words) or f"{a.link}: {' '.join(a.take)}")
    _KIT.clear()
    papers(st)
    save(d, st)
    print(f"Open in the kit: {', '.join(new)}. Everything finished stays as it is (a copy lies in style/{st['more']['kept']}).")
    for i in new:
        print(f"  {i}: made from {', '.join(own_effects.idea(style, i)['like'])}; read {(style / 'own' / i / 'BRIEF.md').as_posix()}")
    print(f"S={computer.quoted(SCRIPTS)}\nWHERE THEY STAND, from {kit}")
    print("\n".join(how(x) for x in own_effects.lines(st, style, S)))
    print(f"Then as for every kit: run.py review (one who built nothing), pack reel, run.py finish --dir {kit}. The user gives up on one: --drop {new[0]}; all of it: run.py more --undo")


def facts(st):
    try:
        out = pack_gates.info(kit_of(st))
    except Exception as e:                                       # noqa: BLE001
        return [f"the information could not be read: {type(e).__name__}: {e}"]
    last = st.get("cache", {}).get("hfcheck")
    if isinstance(last, dict) and last.get("err"):
        out.append(f"the browser check of {ago(last['at'])}: {last['err'][:300]}")
    return out


def cmd_finish(a):
    two = both_dirs(a.dir)
    if two:
        sys.exit("two jobs here: " + " and ".join(f"run.py finish --dir {d.as_posix()}" for d in two))
    st = load(a.dir)
    papers(st)
    res = evaluate(st)
    open_ = [r for r in res if r[2] in NOT_DONE]
    if updating(st) and not open_:
        st["more"]["done"] = dt.datetime.now().isoformat(timespec="seconds")
    if not open_:
        st.setdefault("finished", dt.datetime.now().isoformat(timespec="seconds"))
    else:
        st.pop("finished", None)
    save(a.dir, st)
    told = ([music_told(st)] if st["job"] == "film" else []) + first_use.told(st)
    lines = [f"# Run report: {st['job']} job", "", *(f"- {x}" for x in told), f"- folder: `{st['dir']}`", f"- reference: {st.get('ref')}",
             f"- checked: {dt.datetime.now().isoformat(timespec='seconds')}", "", "| # | step | state |", "|---|---|---|"]
    for i, (key, title, state, miss, _, w) in enumerate(res, 1):
        lines.append(f"| {i} | {title} | {state.rstrip('*')}{' - user said: ' + w if w else ''} |")
    lines += ["", "| half | from minute | to minute | minutes | of which waiting |", "|---|---|---|---|---|"] + \
        [f"| {n} | {x:.0f} | {y:.0f} | {o:.0f} | {i:.0f} |" for n, x, y, o, i, _ in halves(st) if x is not None]
    lines += ["", "| minutes | step | minutes on the clock, by kind of work |", "|---|---|---|"] + \
        [f"| {m:.0f} | {', '.join(ks)}{' (open)' if o else ''} | {w} |" for m, ks, o, w in steps_by_kind(st, res)]
    work = kinds_of_work(st)
    if work:
        lines += ["", "## Minutes per kind of work", ""] + work + [""] + effect_by_effect(st)
    if open_ and st["job"] == "pack":
        lines += ["", "## Not finished", ""] + [f"- **{k}**: {x}" for k, _, _, m, _, _ in open_ for x in m]
    elif open_:
        lines += ["", "## Not finished", ""] + [f"- **{k}**: " + "; ".join(m[:3]) for k, _, _, m, _, _ in open_]
    tell = pack_gates.told(kit_of(st)) if st["job"] == "pack" and not open_ else []
    if st.get("more"):
        tell += [f"- {more_effects.line(st, kit_of(st).effects)}"] if tell else []
    if tell:
        lines += ["", "## Tell the user this", ""] + tell
    known = kit_notes(P(st, "style"), st) + facts(st) if st["job"] == "pack" else []
    if known:
        lines += ["", "## Information (keeps nothing open)", ""] + [f"- {x}" for x in known]
    (Path(a.dir) / "RUN_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    show(st, res, everything=bool(open_))
    if known:
        print("\nInformation, nothing to do (all of it in RUN_REPORT.md):\n" + "\n".join(f"  {x[:240]}" for x in known[:6]))
    if open_:
        print(f"\nNOT FINISHED: {len(open_)} step(s) open. Do not tell the user the job is done. "
              "If you must stop, paste this status to the user and say what is left.")
        sys.exit(1)
    if (Path(a.dir) / awake.FILE).exists():
        print(awake.stop(a.dir))
    if tell:
        print("\nTell the user this\n" + "\n".join(tell))
    print(f"\nFINISHED. RUN_REPORT.md written. Paste the checklist above in your reply to the user.")
    if st["job"] == "film":
        print("\n" + "\n".join(told) + "\n\n" + describe(st))
        note_film(st)
        ask_for_more(st, res)
        kit_can_grow(st)
    else:
        if told:
            print("\n" + told[0])
        kit_can_grow(st)
        first_video(st)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("--dir", required=True)
    s.add_argument("--job", choices=["pack", "film", "both"])
    s.add_argument("--ref")
    s.add_argument("--content")
    s.add_argument("--output")
    s.add_argument("--effects", help="pack: how many of the most used effects to build, or all (default 40)")
    s.add_argument("--music", nargs="+", metavar="yes|no|FILE", help="does the user want music: yes, no, or their own tracks. Kept in the kit for every later film; `run.py music` changes it")
    s.add_argument("--said", metavar="WORDS", help="the user's words to --music")
    s.add_argument("--this-film", action="store_true", help="--music for this film alone: nothing is written into the kit (always so with --unattended)")
    s.add_argument("--voice", metavar="ID", help="the voice of this film. The voice of every film: onboard.py save")
    s.add_argument("--set", action="append", metavar="KEY=PATH")
    s.add_argument("--no-awake", action="store_true", help="let the computer sleep during the job (start keeps it awake; the screen may turn off)")
    s.add_argument("--unattended", action="store_true", help="nobody is there: the first-use questions are not asked now, the recommended answers hold and are noted (VSR_UNATTENDED=1 does the same)")
    s.add_argument("--awake-hours", type=float, default=awake.HOURS, help="the longest it is kept awake (default %(default)g)")
    for name in ("status", "finish", "review"):
        x = sub.add_parser(name)
        x.add_argument("--dir", default=".")
        if name == "review":
            x.add_argument("--only", nargs="+", metavar="ID", help="sheets of these effects alone: batch after batch while others are still being built")
            x.add_argument("--all", action="store_true", help="a film: measure every scene again")
    m = sub.add_parser("more", help="more effects of the channel in a finished kit")
    m.add_argument("--dir", default=".", help="the kit's folder, or a film made with it")
    g = m.add_mutually_exclusive_group()
    g.add_argument("--effects", nargs="+", metavar="N|all|ID", help="how many more, all that wait, or these ids (F2:d07 = made in film 2 for its shot d07)")
    g.add_argument("--no", nargs="?", const="no", metavar="WORDS", help="the user does not want more: kept, so that nobody asks again")
    g.add_argument("--undo", action="store_true", help="an update that failed: the kit as it was before")
    e = sub.add_parser("idea", help="an effect the channel never made: from the user's words, from another channel, from a picture. In the look of the kit")
    e.add_argument("words", nargs="*", help="what it should show and what happens, in the user's words. Nothing: what is open")
    e.add_argument("--dir", default=".", help="the kit's folder, or a film made with it")
    e.add_argument("--like", nargs="+", metavar="ID", help="the two or three effects of this kit it is made from, the main one first")
    e.add_argument("--picture", nargs="+", metavar="FILE", help="pictures or clips the user gave to show what they mean")
    e.add_argument("--from", dest="link", metavar="LINK", help="another channel or video (or a folder `channel start` made): its effects, in the look of this kit")
    e.add_argument("--take", nargs="+", metavar="X01", help="with --from: the ones the user chose")
    e.add_argument("--show", nargs="+", metavar=("ID", "FILE"), help="drafts or the clip the user is about to see")
    e.add_argument("--raw", action="store_true", help="with --show: stills straight out of a page, lay the kit's finish on them")
    e.add_argument("--said", nargs="+", metavar=("ID|all", "WORDS"), help="what they answered, in their words")
    e.add_argument("--yes", action="store_true", help="with --said: it is what they meant, nothing to change")
    e.add_argument("--drop", nargs="+", metavar=("ID", "WHY"), help="they do not want it after all")
    u = sub.add_parser("music", help="does the user want music in the video")
    u.add_argument("answer", nargs="*", metavar="yes|no|FILE", help="yes, no, or the user's own tracks (files, or their folder). Nothing: show the answer that holds")
    u.add_argument("--dir", default=".", help="the film's folder, or the kit's")
    u.add_argument("--said", metavar="WORDS", help="the user's words")
    u.add_argument("--this-film", action="store_true", help="for this film alone; the kit keeps its answer")
    q = sub.add_parser("mode", help="are the pictures of the channel made in code (drawn, or built in 3D), and with which tool? The user's word wins over the measure and DNA.md")
    q.add_argument("mode", nargs="?", choices=["drawn", "code", "normal"], help="drawn (or code, the same): made in code. Nothing: show the mode that holds, or the tools")
    q.add_argument("--engine", metavar="NAME", help=f"the tool that films: {', '.join(engines.E)}. A technique, never a style (references/code-made-channels.md, 4). DNA.md says it too: `- engine: NAME`")
    q.add_argument("--sets", choices=["3d", "drawn"], help="the older word: 3d = --engine toon3d, drawn = --engine toon")
    q.add_argument("--dir", default=".")
    q.add_argument("--said", metavar="WORDS", help="the user's words")
    c = sub.add_parser("check")
    c.add_argument("step", help="a step of the job, or for a film one check of look or review by the name it has in review/checks/: rules, edges, kit, empty, gate, motion ...")
    c.add_argument("--only", metavar="IDS", help="of a film: these scenes, with commas")
    c.add_argument("--dir", default=".")
    k = sub.add_parser("wait")
    k.add_argument("--minutes", type=float, required=True)
    k.add_argument("--why", required=True)
    k.add_argument("--dir", default=".")
    f = sub.add_parser("confirm")
    f.add_argument("step")
    f.add_argument("--how", required=True)
    f.add_argument("--dir", default=".")
    w = sub.add_parser("waive")
    w.add_argument("step")
    w.add_argument("--user-said", required=True)
    w.add_argument("--dir", default=".")
    for name, text in (("look", "a film before it is filmed: every check of its scenes, side by side"), ("film", "film it: only after a clean look; it lands in out/held/"), ("release", "nothing open: the film goes to out/send/, the only folder that is shown")):
        x = sub.add_parser(name, help=text)
        x.add_argument("--dir", default=".")
        if name == "look":
            x.add_argument("--all", action="store_true", help="measure every scene again")
        if name == "film":
            x.add_argument("--fresh", action="store_true", help="film every scene again")
        if name == "release":
            x.add_argument("--as-is", metavar="WORDS", help="the user wants it with what is open: their own words")
    r = sub.add_parser("rules", help="the rules: of a step (plan, build ...), one of them (R12), or all")
    r.add_argument("what", nargs="?", default="")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    {"start": cmd_start, "status": cmd_status, "check": cmd_check, "finish": cmd_finish, "wait": cmd_wait, "review": cmd_review, "more": cmd_more, "idea": cmd_idea, "music": cmd_music, "mode": cmd_mode,
     "confirm": cmd_confirm, "waive": cmd_waive, "look": cmd_look, "film": cmd_film, "release": cmd_release, "rules": cmd_rules}[a.cmd](a)


if __name__ == "__main__":
    main()
