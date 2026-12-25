#!/usr/bin/env python3
"""run.py - the checklist that drives a job from start to finish and proves every step was done.

The agent does not decide when a step is done: this script checks the files each step must leave behind, every
time it runs, and a job is finished only when `run.py finish` says FINISHED. A step that is not checked here does not
count. Nothing is trusted from memory or from a summary: delete a file and its step goes back to open.

    python run.py start --dir work/<slug> --job pack|film|both --ref URL_OR_FILE [--content ...] [--output 16:9,8min]
                        [--no-awake] [--awake-hours 6]  # start also keeps the computer from sleeping (lib/awake.py) until finish
    python run.py status  [--dir work/<slug>]          # every step: DONE / OPEN / WAIT, the minutes each took, the next thing to do.
                                                        # Never starts a browser: it shows the last browser check and its age
    python run.py check STEP [--dir ...]                # that step only, in detail: what is missing and the commands to run
    python run.py wait --minutes 6 --why "..."          # time in which nobody could work (a download, a queue): counted apart
    python run.py confirm STEP --how "..."              # steps that need the user (feasibility): how they were told
    python run.py waive STEP --user-said "..."          # skip a step ONLY when the user said so (their words, quoted)
    python run.py review [--dir ...]                    # pack: sheets for a reviewer who did not build the devices
    python run.py clean [--dir ...]                     # a finished pack: delete the whole videos (1-3 GB)
    python run.py finish  [--dir ...]                   # exit 0 and RUN_REPORT.md only when every step is DONE; the computer may sleep again

Jobs
  pack  a channel or video -> a reusable HyperFrames style pack: every recurring device rebuilt as a composition,
        each proven on its own box, a review by somebody who did not build them, a reel, the `analyze.py done` gate. Guide: steps/1-pack.md
  film  a reference + new content -> a finished video that passed the check before the render, the gate and
        the by-eye review. Guides: steps/2-plan.md to steps/6-deliver.md
  both  the two at once: DIR/pack and DIR/film, the film already pointed at the pack. `status --dir DIR` shows both, with the
        minutes of each half. Plan, sources and sound of the film can start with the first device list; its scenes are built when the
        pack's main devices are proven (`"priority": "main"` in style.json, `analyze.py pack waves` proposes them). The pack is
        finished only when every device is.

Paths (relative to --dir unless absolute; change them with `start --set key=path`): reap, style, build, project,
audit, out, final, qa, review. `run.py status` prints them.

Evidence files the agent writes by hand (the script checks them, so they cannot be skipped):
  reap/inventory/LABELS.md      every inventory group labelled: device ID / preset ID / sfx ID / base: why /
                                one-off: why / same as G012 (lib/inventory_labels.py has the grammar)
  reap/inventory/CATEGORIES.md  every catalogue category answered: `yes | VID@MM:SS, ... | device ID` or `no | why`
  style/camera.json     the camera presets ({"presets": [{"id", "kind", "zoom_pct_s", ..., "easing"}]})
  style/sfx_map.json    the sound design ({"events": {sfx id: {...}}, "music_bed": {...}})
  style/style.json      `type_roles` ({role: {font, weight, case, size_pct_h, colour, effect}}) + theme.css --font-<role>
  style/BREAKDOWN.md    one `### <device id>` section per device with its trigger, entrance and exit
  style/style.json      each device's `moment` and `box` (lib/prove.py), next to its usage entry
  style/review/round-N/ANSWERS.md   the reviewer's line per sheet: `run.py review` writes the sheets and the file
  review/DISMISSED.md   one line per automatic flag judged false, with the image that was looked at:
                        `- halo 16.03: card fade-in, not a glow (look/chk_misc.jpg)` or `- part2 B3: ... (audit/part2/x.jpg)`
  review/BYEYE.md       the by-eye pass: every cut sheet and reference pair named, then `## Findings`; a finding marked OPEN blocks
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS / "lib"))
import awake
import film_fidelity
import recorded_audio
import pack_review
import pack_verdicts
import prove
import inventory_labels as IL  # noqa: E402
try:
    import priority
    priority.apply()
except Exception:
    pass

PY = sys.executable
S = "python $S"   # $S = this scripts folder (printed by status)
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


def main_wave(st):
    """(ids of the devices that carry the channel, those of them not proven yet, ids of the rest not proven yet).
    A kit without `"priority": "main"` in style.json has one wave: ([], [], [...])"""
    style = P(st, "style")
    devs = (jload(style / "style.json") or {}).get("devices", [])
    todo = [d["id"] for d in devs if not prove.current(style, d)]
    main = [d["id"] for d in devs if str(d.get("priority", "")).lower() == "main"]
    return main, [i for i in todo if i in main], [i for i in todo if i not in main]


def c_backlog(st):
    """every device found is built, or as many of the most used ones as the job was started for (start --effects)"""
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
         "the size of the job is `start --effects N` (or all); only the user can stop earlier: run.py waive backlog --user-said \"<their words>\""]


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
        ev = re.findall(r"\(([^()]+\.(?:jpg|jpeg|png|webp))\)", line, re.I)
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


# ------------------------------------------------------------------------------ finish rules (SKILL.md "Finish rules")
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
    dis = [(line, any((style / "proof" / e).exists() or (Path(st["dir"]) / e).exists() for e in re.findall(r"\(([^()]+\.(?:jpg|jpeg|png|webp))\)", line)))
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
    return miss, [f"{S}/doctor.py", f"pip install -r {SCRIPTS}/requirements.txt"]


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
        for k in j.get("out", []):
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
    """every device measured on its own box against ITS moment in the reference (lib/prove.py), nothing lost, finish rules"""
    style = P(st, "style")
    devs = (jload(style / "style.json") or {}).get("devices", [])
    if not devs:
        return ["waits for pack-init: style.json lists no device yet, so there is nothing to prove"], []
    miss, old = [], []
    for d in devs:
        wrong, proof = prove.entry_errors(d), prove.current(style, d)
        miss += [f"{d['id']}: {w}" for w in wrong]
        if not wrong and not proof:
            old.append(d["id"])
        elif proof:
            miss += [f"{d['id']}: {x}. Fix it and prove it again" for x in proof["lost"]]
    if old:
        miss.append(f"{len(old)} device(s) without a proof of the composition as it is now: {', '.join(old[:20])}{' ...' if len(old) > 20 else ''}")
    miss.extend(asset_rows(style / "ASSETS.md"))
    miss.extend(c_finish_pack(st))
    main, first, rest = main_wave(st)
    wave = [f"look: main wave {len(main) - len(first)} of {len(main)} proven" + (f", left: {', '.join(first)}" if first else ": the film's scenes can be built")
            + (f"; {len(rest)} devices of the second wave left" if rest else "")] if main else []
    return miss, wave + [f"{S}/compare.py prove {style}   (renders and scores what changed; --only ID,ID for some)",
                  "LOOK at style/proof/<ID>/worst.jpg, fix what a viewer would see. steps/1-pack.md, references/comparing.md",
                  f"{S}/stills_check.py pack {style}  (finish rules on every device)"]


def c_review(st):
    """a reviewer who did not build them compared every device with its original (lib/pack_verdicts.py)"""
    style = P(st, "style")
    devs = (jload(style / "style.json") or {}).get("devices", [])
    if not devs:
        return ["waits for pack-init: no device to review yet"], []
    missing, good, _, problems = pack_verdicts.standing(style, devs)
    waiting = {k["id"] for f, _ in problems for k in prove.load(f / "key.json")}
    miss = [b for _, b in problems] + [f"{i}: {why}" for i, why in missing.items() if i not in waiting]
    unproven = [d["id"] for d in devs if d["id"] not in missing and d["id"] not in good]
    if unproven:
        miss.append(f"waits for proof: {len(unproven)} devices, {', '.join(unproven[:20])}")
    if not miss:
        (style / "proof" / "PROOF.md").write_text("# What the reviewer said about every device\n\nWritten by run.py from style/review.\n\n" + "".join(
            f"- {i}: {v['verdict']} | {v['note']}" + "".join(f" | accepted {b}: {w}" for b, w in v["accepted"].items()) + "\n"
            for i, v in good.items()), encoding="utf-8")
    return miss, [f"{S}/run.py review --dir {st['dir']}   (sheets of what has no verdict yet)",
                  "give the folder it names to an agent that built nothing here and knows nothing of your opinion. steps/1-pack.md section 5"]


def c_excused(st):
    """a number outside its limit on most of the pack is not a row of exceptions: something is measured or matched wrong"""
    devs = (jload(P(st, "style") / "style.json") or {}).get("devices", [])
    excused = pack_verdicts.standing(P(st, "style"), devs)[2]
    return [f"{bar} is outside its limit on {len(ids)} of {len(devs)} devices, accepted each time: {', '.join(ids[:15])}. That many exceptions "
            "means the moments or boxes are wrong, or the style's movement is not matched" for bar, ids in excused.items() if bar != "whole picture"
            if len(devs) >= 8 and len(ids) > pack_verdicts.SAME * len(devs)], \
        ["check the moments and boxes of these devices in style.json, then the movement itself; prove and review them again",
         "if it is really so, tell the user the numbers. Only they can accept it: run.py waive excused --user-said \"<their words>\""]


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
                  f"(or) npx hyperframes@0.8.162 render {pack} -o {style / 'reel_picture.mp4'}, then add the sounds  (steps/1-pack.md section 6)",
                  f"{S}/analyze.py reel {pack / 'renders' / 'reel.mp4'} --out {style / 'reel_sheet.jpg'}"]


def c_recordings(st):
    style=P(st,"style")
    pack=st["job"]=="pack"
    target=(max((style/"pack"/"renders").glob("*.mp4"),key=mtime,default=None)
            if pack else P(st,"final"))
    todo=["references/recorded-audio.md: every sound is a credited recording; mix again if needed, then check the receipt"]
    if not target or not target.is_file():
        return [f"waits for {'reel' if pack else 'render'}: the audio sources are verified on the finished video"],todo
    try:
        # A silent proof has no effects to trace. Mapped cues are checked by c_reel.
        recorded_audio.verify(target,allow_silent=True)
    except (ValueError,KeyError,OSError,subprocess.SubprocessError) as exc:
        return [str(exc)],todo
    return [],todo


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


# ---- film
def c_intake(st):
    miss = [f"{k} not recorded (start --{k} ...)" for k in ("ref", "content", "output") if not st.get(k)]
    return miss, [f"{S}/run.py start --dir {st['dir']} --job film --ref ... --content ... --output 16:9,8min"]


def c_analyse(st):
    reap = P(st, "reap")
    cands = [reap / "merged.json", Path(st["dir"]) / "analysis" / "merged.json"] + list((Path(st["dir"]) / "analysis").glob("*/analysis.json"))
    if any(p.exists() for p in cands):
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
    if not any((b / n).exists() for n in ("words.json", "transcript.json")):
        miss.append(f"no word timings in {b} (words.json / transcript.json)")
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
    return miss, look + [f"{S}/shotbook.py plan {b / 'plan.json'} --style {P(st, 'style') / 'style.json'}   (black cards, repeated devices, share of real pictures: all of it free to change now)",
                  f"{S}/analyze.py VOICE --transcribe", f"{S}/build_timeline.py ...", "steps/2-plan.md: devices are chosen from their usage entries (trigger, needs, not when)",
                  "a line that names real things (features, places, products, changes) shows those things; a list card only "
                  "where the reference uses one for that kind of line (SKILL.md, finish rule R13)"]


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
    return miss, [f"{S}/source.py capture yt|page|pdf / library / cut / verdicts / real / posts / stock / vision / pick",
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
    return miss, [f"{S}/shotbook.py book ...  (exit 0 = no blocker), steps/4-build.md; route B: hf_build.py, references/other-routes.md"]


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
    return miss, [f"{S}/origin_check.py check .  (steps/5-check-and-render.md, section 1b)", f"{S}/origin_check.py sheet .  then the reviewer's {rv / 'REAL.md'}"]


def c_kit(st):
    """R29: every scene is a device, footage or a remix of devices, and a fresh reviewer could not pick the remixes out"""
    if not built(st):
        return ["waits for build: no scene to compare with the kit yet"], []
    if not shotbook_route(st):
        return [], []
    import kit_check
    rv, pr = P(st, "review"), P(st, "project")
    todo = [f"{S}/kit_check.py check {pr} --style {P(st, 'style')} --stills {pr / 'stills'} --out {rv}  (steps/5-check-and-render.md, section 1c)",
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
        return [f"{q} missing"], [f"{S}/qa_gate.py {f} --project {P(st, 'project')} --timeline ... --voice ... --music ..."]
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


STEPS = {
    "pack": [("setup", "Setup: tools present", c_setup),
             ("reference", "Reference: 2-3 videos fetched (windows)", c_reference),
             ("sweep", "Sweep: 8+ whole videos at low resolution (most watched + picks)", c_sweep),
             ("measure", "Measure: analysis, devices, CHANNEL_STYLE.md", c_measure),
             ("dna", "The channel as a whole: one era, fingerprint, worlds, storyboarded scenes (DNA.md)", c_dna),
             ("inventory", "Inventory: every group of moments labelled (LABELS.md)", c_inventory),
             ("pack-init", "Style pack generated (style.json, reel, one composition per device)", c_pack_init),
             ("look", "Look: every device zoomed and described in BREAKDOWN.md", c_look),
             ("categories", "Categories: every catalogue category answered, camera / type / sound as pack outputs", c_categories),
             ("spec", "Spec: STYLE.md complete + feasibility told to the user", c_spec),
             ("rebuild", "Rebuild: every device composition rewritten, hyperframes check passes", c_rebuild),
             ("proof", "Proof per device: measured on its own box against its reference moment", c_proof),
             ("review", "Second opinion: every device compared with its original by a reviewer who did not build it", c_review),
             ("excused", "No measurement excused on most of the pack", c_excused),
             ("reel", "Demo reel rendered after the last edit + reel sheet", c_reel),
             ("recordings", "Verify music and effects against source recordings", c_recordings),
             ("fidelity", "Compare every rendered device interval with its reference", c_reel_fidelity),
             ("backlog", "Every device found is built: BACKLOG.md empty", c_backlog),
             ("done-gate", "Final gate: analyze.py done passes", c_done_gate)],
    "film": [("setup", "Setup: tools present", c_setup),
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
             ("deliver", "Deliver: film, STYLE.md, CREDITS.md", c_deliver)],
}


# ----------------------------------------------------------------------------------------------------------- commands
def state_of(st, key, fn):
    """-> (state, missing, todo, the user's words): one step, judged on its files. WAIT = there is nothing to judge yet"""
    w = None if key in ("recordings","fidelity") else st.get("waived", {}).get(key)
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
    for key, title, fn in STEPS[st["job"]]:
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
    return load(q) if (q / "RUN.json").exists() else None


def halves(st):
    """[(name, first minute, last minute, own minutes, waiting, running?)]: minutes counted from the start of the whole job"""
    both = [x for x in (st, twin(st)) if x]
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


def show_minutes(st, res):
    rows = step_minutes(st, res)
    print("Time so far")
    show_halves(st)
    print("   min  step")
    for m, keys, open_ in rows:
        print(f"  {m:4.0f}  {', '.join(keys)}{'  <- open now' if open_ else ''}")
    print()


def show(st, res, verbose_key=None):
    print(f"job: {st['job']}  dir: {st['dir']}  ref: {st.get('ref')}")
    print(f"S={SCRIPTS.as_posix()}")
    mark = {"DONE": "[x]", "DONE*": "[x]", "OPEN": "[ ]", "WAIT": "[.]", "WAIVED": "[~]"}
    first_open = next((r for r in res if r[2] == "OPEN" and not only_to_tell(r[3])), None) or next((r for r in res if r[2] in NOT_DONE), None)
    order = [k for k, _, _ in STEPS[st["job"]]]
    for key, title, state, miss, todo, w in res:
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
    if st["job"] == "film" and not verbose_key:
        try:
            beats = fidelity_targets(st)
        except (ValueError, TypeError, KeyError):
            beats = []
        if beats:
            print("Reference beats (build/reference-beats.json), see references/comparing.md:")
            for beat in beats[:12]:
                print(f"  {beat['shot']} {beat['start']:.2f}-{beat['end']:.2f}s: {beat['device']}  {beat['trigger']}")
    target = next((r for r in res if r[0] == verbose_key), None) if verbose_key else first_open
    if target:
        key, title, state, miss, todo, _ = target
        print(f"{'NEXT' if target is first_open else 'STEP'}: {key} - {title}  [{state}]")
        for m in miss[:60]:
            print(f"  missing: {m}")
        if len(miss) > 60:
            print(f"  ... and {len(miss) - 60} more (run.py check {key})")
        for t in todo:
            print(f"  {t}" if t.startswith("look: ") else f"  run: {t}")
        if state in NOT_DONE:
            print("\nDo this step, then run `run.py status` again. You are not done until `run.py finish` prints FINISHED.")
    else:
        print("Every step is DONE. Run `run.py finish`.")


def cmd_both(a):
    """one job, two halves in one folder: DIR/pack and DIR/film, started together so that both clocks have the same zero"""
    d, now = Path(a.dir), dt.datetime.now().isoformat(timespec="seconds")
    user = {k.partition("=")[0]: k for k in a.set or []}
    for job, other in (("pack", "film"), ("film", "pack")):
        sub = argparse.Namespace(**{**vars(a), "dir": str(d / job), "job": job, "no_awake": a.no_awake or job == "film", "with_": f"../{other}", "at": now,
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
    d.mkdir(parents=True, exist_ok=True)
    p = d / "RUN.json"
    st = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    if st and a.job and st.get("job") != a.job:
        sys.exit(f"{p} is a {st['job']} job; use another --dir for a {a.job} job")
    st.setdefault("created", getattr(a, "at", None) or dt.datetime.now().isoformat(timespec="seconds"))
    if getattr(a, "with_", None):
        st["with"] = a.with_
        if a.job == "film" and not st.get("passed"):
            st["idle"] = True                                # made together with the pack: its own clock starts with the first work in it
    st.update({"dir": str(d.resolve()), "job": a.job or st.get("job") or "film"})
    st.setdefault("paths", dict(DEFAULT_PATHS))
    if st["job"] == "pack":
        st.setdefault("effects", "40")
    for k in ("ref", "content", "output", "effects"):
        if getattr(a, k):
            st[k] = getattr(a, k)
    for kv in a.set or []:
        k, _, v = kv.partition("=")
        if k not in DEFAULT_PATHS:
            sys.exit(f"unknown path {k}: one of {', '.join(DEFAULT_PATHS)}")
        st["paths"][k] = v
    pk = P(st, "style").parent
    if st["job"] == "film" and not st.get("with") and (jload(pk / "RUN.json") or {}).get("job") == "pack":
        st["with"] = str(pk)                                 # a film pointed at a pack's folder: the two clocks are shown together
    save(d, st)
    print(f"{p} written. Paths: " + ", ".join(f"{k}={v}" for k, v in st["paths"].items()))
    res = evaluate(st)
    st["awake"] = not a.no_awake
    save(d, st)
    if a.no_awake:
        if (d / awake.FILE).exists():
            print(awake.stop(d))
    elif any(r[2] in NOT_DONE for r in res):
        print(awake.start(d, a.awake_hours))
    show(st, res)


def both_dirs(d):
    """DIR holds the two halves (start --job both): their folders"""
    d = Path(d)
    return [d / j for j in ("pack", "film") if (d / j / "RUN.json").exists()] if not (d / "RUN.json").exists() else []


def cmd_status(a):
    two = both_dirs(a.dir)
    if two:
        for k, d in enumerate(two):
            st = load(d)
            res = evaluate(st)
            save(d, st)
            if not k:
                show_halves(st)
            print(f"\n=== {st['job']}")
            show(st, res)
        return
    st = load(a.dir)
    note_began(st)
    res = evaluate(st)
    save(a.dir, st)
    show_minutes(st, res)
    line = awake.status(a.dir)
    if not line and st.get("awake") and any(r[2] in NOT_DONE for r in res):
        line = "The computer may go to sleep now: `run.py start --dir DIR` keeps it awake again"
    if line:
        print(line + "\n")
    show(st, res)


def note_began(st):
    """a half started together with the other one begins when somebody first works in it, not when the folder was made"""
    if st.pop("idle", None):
        st["began"] = dt.datetime.now().isoformat(timespec="seconds")


def cmd_check(a):
    """that step and no other: the browser check of `rebuild` starts only here (and in finish)"""
    st = load(a.dir)
    step = next(((k, t, f) for k, t, f in STEPS[st["job"]] if k == a.step), None)
    if not step:
        sys.exit(f"unknown step {a.step}: {', '.join(k for k, _, _ in STEPS[st['job']])}")
    note_began(st)
    st["browser"] = True
    state, miss, todo, w = state_of(st, step[0], step[2])
    st.pop("browser")
    new = load(a.dir)                                        # the browser check takes minutes: keep what others wrote meanwhile
    new.setdefault("cache", {}).update(st.get("cache", {}))
    if st.get("began") and new.pop("idle", None):
        new["began"] = st["began"]
    st = new
    if state in ("DONE", "WAIVED") and a.step not in st.get("early", []):
        order = [k for k, _, _ in STEPS[st["job"]]]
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


def cmd_confirm(a):
    st = load(a.dir)
    st.setdefault("confirmed", {})[a.step] = {"how": a.how, "at": dt.datetime.now().isoformat(timespec="seconds")}
    save(a.dir, st)
    print(f"confirmed {a.step}: {a.how}")


def cmd_waive(a):
    st = load(a.dir)
    keys = [k for k, _, _ in STEPS[st["job"]]]
    if a.step not in keys:
        sys.exit(f"unknown step {a.step}: {', '.join(keys)}")
    if a.step in ("setup", "done-gate", "gate", "audit", "render", "recordings", "fidelity", "dna", "motion", "feel"):
        sys.exit(f"{a.step} cannot be waived: it is what proves the result works")
    if len(a.user_said.split()) < 3:
        sys.exit("quote the user's own words (what they said that allows skipping this step)")
    st.setdefault("waived", {})[a.step] = a.user_said
    save(a.dir, st)
    print(f"waived {a.step}. It shows as [~] in every status and in RUN_REPORT.md, with the user's words.")


def cmd_review(a):
    st = load(a.dir)
    if st["job"] != "pack":
        sys.exit("run.py review is for a pack job; a film's review is in steps/5-check-and-render.md")
    got = pack_verdicts.new_rounds(P(st, "style"), P(st, "reap"), (jload(P(st, "style") / "style.json") or {}).get("devices", []))
    if isinstance(got, str):
        sys.exit(got)
    print("One reviewer for each line, at the same time if you can. It built nothing here, and gets only this sentence:")
    for folder, n in got:
        print(f"  Read {folder.resolve() / 'ANSWERS.md'} and do what it says.      ({n} sheets)")
    print("Tell it nothing about the devices or what you think of them. Then run.py check review.")


def cmd_clean(a):
    """delete what a finished pack needs no more: the whole videos, and frames of proofs that are in their clips by now"""
    st = load(a.dir)
    if st["job"] == "pack" and any(r[2] in NOT_DONE for r in evaluate(st)) and not a.anyway:
        sys.exit("the pack is not finished: its videos are still needed (--anyway deletes them all the same)")
    gone = [P(st, "reap") / "full"] + [f for f in (P(st, "style") / "proof").glob("*/ours/frames") if (f.parent / "clip.mp4").is_file()]
    size = sum(x.stat().st_size for d in gone if d.is_dir() for x in d.rglob("*") if x.is_file())
    for d in gone:
        shutil.rmtree(d, ignore_errors=True)
    print(f"deleted {size / 1e9:.1f} GB: the whole videos and leftover frames. The pack, its proofs, the 360p videos and the sharp clips stay")


def told(st):
    """a pack's plain numbers for the user: what was measured, what was only accepted by eye"""
    style = P(st, "style")
    devs = (jload(style / "style.json") or {}).get("devices", [])
    _, good, excused, _ = pack_verdicts.standing(style, devs)
    n = {v: sum(1 for g in good.values() if g["verdict"] == v) for v in ("same", "close")}
    unlike = [f"- **{i} still differs** after {g['sent_back']} rebuilds: {g['note']}" for i, g in good.items() if g["verdict"] == "different"]
    eye = {i for ids in excused.values() for i in ids}
    parked = len(backlog(st) - {d["id"] for d in devs})
    return ["", "## Tell the user this", "", f"- {len(devs)} effects" + (f" built, the most used ones; {parked} rarer ones were found and not built" if parked else "") + f". The reviewer called {n['same']} the same as the original and {n['close']} close, each with its difference in style/proof/PROOF.md.",
            *unlike,
            f"- {len(devs) - len(eye)} are inside every limit measured. {len(eye)} are outside one and were accepted by eye" + (": " + "; ".join(f"{b} on {len(i)} ({', '.join(i)})" for b, i in excused.items()) if eye else "") + ".",
            "- Nobody listened to the reel's sound or watched it play. Sounds were placed and measured, and the reviewer saw still frames. Ask the user to play it once."]


def cmd_finish(a):
    two = both_dirs(a.dir)
    if two:
        sys.exit("two jobs here: " + " and ".join(f"run.py finish --dir {d.as_posix()}" for d in two))
    st = load(a.dir)
    res = evaluate(st)
    if [r[0] for r in res if r[2] == "OPEN"] == ["rebuild"] and "browser check" in " ".join(next(r[3] for r in res if r[0] == "rebuild")):
        st["browser"] = True                                 # the last thing left is the browser's answer: ask it now
        res = evaluate(st)
        st.pop("browser")
    open_ = [r for r in res if r[2] in NOT_DONE]
    if not open_:
        st.setdefault("finished", dt.datetime.now().isoformat(timespec="seconds"))
    else:
        st.pop("finished", None)
    save(a.dir, st)
    lines = [f"# Run report: {st['job']} job", "", f"- folder: `{st['dir']}`", f"- reference: {st.get('ref')}",
             f"- checked: {dt.datetime.now().isoformat(timespec='seconds')}", "", "| # | step | state |", "|---|---|---|"]
    for i, (key, title, state, miss, _, w) in enumerate(res, 1):
        lines.append(f"| {i} | {title} | {state.rstrip('*')}{' - user said: ' + w if w else ''} |")
    lines += ["", "| half | from minute | to minute | minutes | of which waiting |", "|---|---|---|---|---|"] + \
        [f"| {n} | {x:.0f} | {y:.0f} | {o:.0f} | {i:.0f} |" for n, x, y, o, i, _ in halves(st) if x is not None]
    lines += ["", "| minutes | step |", "|---|---|"] + [f"| {m:.0f} | {', '.join(ks)}{' (open)' if o else ''} |" for m, ks, o in step_minutes(st, res)]
    if open_:
        lines += ["", "## Not finished", ""] + [f"- **{k}**: " + "; ".join(m[:3]) for k, _, _, m, _, _ in open_]
    elif st["job"] == "pack":
        lines += told(st)
    (Path(a.dir) / "RUN_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    show(st, res)
    if open_:
        print(f"\nNOT FINISHED: {len(open_)} step(s) open. Do not tell the user the job is done. "
              "If you must stop, paste this status to the user and say what is left.")
        sys.exit(1)
    if (Path(a.dir) / awake.FILE).exists():
        print(awake.stop(a.dir))
    if st["job"] == "pack":
        print("\n".join(told(st)))
    print(f"\nFINISHED. RUN_REPORT.md written. Paste the checklist above in your reply to the user.")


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
    s.add_argument("--set", action="append", metavar="KEY=PATH")
    s.add_argument("--no-awake", action="store_true", help="let the computer sleep during the job (start keeps it awake; the screen may turn off)")
    s.add_argument("--awake-hours", type=float, default=awake.HOURS, help="the longest it is kept awake (default %(default)g)")
    for name in ("status", "finish", "review"):
        x = sub.add_parser(name)
        x.add_argument("--dir", default=".")
    c = sub.add_parser("check")
    c.add_argument("step")
    c.add_argument("--dir", default=".")
    k = sub.add_parser("clean")
    k.add_argument("--dir", default=".")
    k.add_argument("--anyway", action="store_true")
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
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    {"start": cmd_start, "status": cmd_status, "check": cmd_check, "finish": cmd_finish, "wait": cmd_wait, "review": cmd_review, "clean": cmd_clean,
     "confirm": cmd_confirm, "waive": cmd_waive}[a.cmd](a)


if __name__ == "__main__":
    main()
