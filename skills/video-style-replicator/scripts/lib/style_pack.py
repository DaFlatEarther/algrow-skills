#!/usr/bin/env python3
"""Turn a channel's measured style (analyze.py channel) into a HyperFrames style pack: the style as code.

    python analyze.py pack init REAP_DIR --out work/<slug>/style [--name "My style"] [--style-dir REAP_DIR/style] [--data-only]
    python analyze.py pack sync work/<slug>/style --reap REAP_DIR [--data-only]   # add the devices labelled since init
    python analyze.py pack waves work/<slug>/style [--n 18]       # which devices carry the channel: "priority": "main" in style.json
    python analyze.py pack sheet work/<slug>/style                # reference above ours, same size, six moments each, per device
    python analyze.py pack reel work/<slug>/style [--audio-sources FILE]   # the reel from the proof clips + reel_marks.json + sheet
    python analyze.py pack groups REAP_DIR                        # every inventory group on pages of 12 small sheets
    python analyze.py pack starter work/<slug>/style              # only the starter (below), into a pack that has none

The starter (assets/pack_starter/, init brings it too; a file that exists is never touched):
  pack/devices/common.py   what every device and scene shares: grounds, a captured page with focus and marker on its real lines, typed words, card,
                           cut-out before a blurred ground, a camera that never stops, and five finished devices made of them
  pack/devices/kit.json    the channel's values for it (colours, font files, marker, camera push, blur, card), first filled from style.json: correct them once
  BUILDER.md               the one-page brief of a builder: fill the {{...}} and give it to each of them

--data-only writes style.json, camera.json, sfx_map.json and the starter, nothing else: no theme, no index, no placeholder page. Use it when the
devices are written by hand under names of your own. Without it, init and sync never write over a page, a theme, an index or a
STYLE.md that exists (init --again does).

init needs the devices step (style_report.json) and, when it exists, lib/channel_style.py's style/channel_style.json. Missing
style_report.json: init runs `analyze.py channel analyze` (only if analysis/ is empty) and `analyze.py channel devices` itself.
Devices come from both lists: the devices step's graphic and text devices, channel_style's STYLE devices it did not
already list, the caption band and the screen-fixed elements (a pill, a gauge). Never a template for: the base layer
(the channel's everyday picture), the channel bug / watermark, the intro sting.

init writes (nothing in it is final: it is the frame you fill after looking at the device montages):
  style.json            the numbers the edit must hit (shot lengths, mix, camera moves, colours) + one entry per device:
                        id, name, template file, median duration, rate per minute, trigger (to fill), variables
  STYLE.md              the written spec, pre-filled with the measured numbers; the device sections are yours to write
  pack/index.html       a HyperFrames demo reel: every device template once, at its measured duration, on the
                        measured background colour, so the pack can be rendered and compared to the reference
  pack/compositions/<id>.html   one sub-composition per device: variables (text, label, value, image), the measured
                        palette as CSS variables, a placeholder layout and a GSAP timeline to replace with the real one
  pack/theme.css        palette + fonts as CSS variables (one place to change a colour)
  ref/<id>.jpg          the reference montage of each device (what the template must look like)
  camera.json           camera presets: one per `preset ID` label of the inventory (measured speeds; easing TODO)
  sfx_map.json          the sound design: one entry per `sfx ID` label (kind, what it lands on, rate), + music_bed
  style.json type_roles font roles (title, body, ... : font, weight, case, size, colour, effect), each with a
                        --font-<role> variable in pack/theme.css

Devices also come from the inventory (analyze.py channel inventory): every `device ID` label of
REAP_DIR/inventory/LABELS.md that no detector device carries gets a composition, its group sheets as ref/<id>.jpg.

per_min counts each moment once: a shot that also gives a pop, a tick and an animation to the inventory is one moment.

sheet builds compare/<id>.jpg: six moments of the reference on top, the same six of ours below, at the same size. The reference comes from the
moment the proof was scored on (proof/<id>/diff.json), else reap/style/zoom/<id>, else ref/<id>.jpg; ours from the reel (reel_marks.json), else
the proof clip, else a still <id>.png or .jpg in --frames. Judge them by eye: no number says "same look".

reel joins proof/<id>/ours/clip.mp4 in the order of pack/index.html. The pictures are those of a render of the whole reel, without the wait.
Clips of one kind go in as they are; one with another rate is made again once and kept beside it (ours/reel.mp4), so after a change of one effect the
reel is joined again in seconds. Its true peak is held at -1 dBTP; what the limiter lowered is said, with the effect and the second.
--audio-sources takes the manifest of lib/recorded_audio.py; a row with "device": "D07" counts its "at" from the start of that device.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", (s or "").lower()).strip("_")[:24] or "device"


HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]


def ensure_report(reap):
    """style_report.json comes from `reap_channel.py devices`, which reads analysis/ from `reap_channel.py analyze`:
    run what is missing, in that order"""
    if (reap / "style_report.json").exists():
        return
    if not (reap / "windows.json").exists():
        sys.exit(f"{reap / 'windows.json'} is missing: run reap_channel.py fetch (or local) first")
    if not any((reap / "analysis").glob("*/analysis.json")):
        print("style_report.json missing and no analysis/: running reap_channel.py analyze (analyze.py per window) ...")
        subprocess.run([sys.executable, str(HERE.parent / "analyze.py"), "channel", "analyze", "--out", str(reap)], check=True)
    print("style_report.json missing: running reap_channel.py devices ...")
    subprocess.run([sys.executable, str(HERE.parent / "analyze.py"), "channel", "devices", "--out", str(reap)], check=True)
    if not (reap / "style_report.json").exists():
        sys.exit("reap_channel.py devices wrote no style_report.json: see its output")


def collect_devices(reap, rep, cs):
    """[(device dict for style.json, montage path)] from the devices step + channel_style, no base layer / bug / intro"""
    out = []
    step = {d["id"]: d for d in (cs or {}).get("devices_step") or []}
    # a channel_style device stands in for the devices step's one only when that one gets a template here
    matched = {d.get("matched") for d in step.values() if d.get("matched") and d.get("class") != "base layer"}
    for d in rep.get("graphic_devices", []) + rep.get("text_devices", []):
        if d.get("class") == "base layer":
            print(f"  {d['id']} '{d.get('looks_like')}' is the base layer (the channel's everyday picture): no template")
            continue
        note = (step.get(d["id"]) or {}).get("note") or ""
        if "watermark" in note:
            print(f"  {d['id']} is the channel bug / watermark: no template, never copy it")
            continue
        if cs and d["id"].startswith("T") and note.startswith("not matched"):
            print(f"  {d['id']} (OCR text, {d.get('place')}) matches nothing channel_style found: no template - look at "
                  f"{d.get('montage')} and add it by hand if it is real")
            continue
        out.append(({"id": d["id"], "looks_like": d.get("looks_like") or f"text {d.get('place')}", "duration_s": d.get("median_dur_s") or 3.0,
                     "per_min": d.get("per_min"), "videos": d.get("videos"), "source": "devices step",
                     "kind": "graphic" if d["id"].startswith("D") else "text_on_footage",
                     "examples": d.get("examples", [])}, reap / d["montage"]))
    sdir = Path(cs["_dir"]) if cs else None
    for d in (cs or {}).get("devices") or []:
        if d.get("class") not in ("style", "single") or d.get("bug") or d.get("intro") or f"dev_{d.get('k')}" in matched:
            continue
        nv = len(d.get("videos") or {})
        occ = [o for v in (d.get("videos") or {}).values() for o in v.get("occ", [])]
        out.append(({"id": f"L{d['k']:02d}", "looks_like": d.get("label"), "duration_s": d.get("hold_median_s") or 3.0,
                     "per_min": None, "videos": nv, "occurrences": len(occ), "source": "channel_style",
                     "kind": "text" if d.get("kind") == "text" else d.get("kind", "graphic"),
                     "colour": d.get("colour")}, sdir / d.get("montage", "") if d.get("montage") else None))
    cb = (cs or {}).get("caption_band")
    if cb:
        out.append(({"id": "C01", "looks_like": f"always-on captions at y {cb.get('y_centre')}", "duration_s": 3.0, "per_min": None,
                     "videos": len(cb.get("videos") or []), "source": "channel_style caption band", "kind": "captions",
                     "colours": cb.get("styles"), "outline": cb.get("outline"), "line_height_pct": cb.get("line_height_pct")},
                    sdir / "captions.jpg"))
    for i, s in enumerate([s for s in (cs or {}).get("screen_fixed") or [] if not s.get("bug") and s.get("class") == "style"], 1):
        out.append(({"id": f"F{i:02d}", "looks_like": s.get("label"), "duration_s": 4.0, "per_min": None, "videos": len(s.get("videos") or []),
                     "source": "channel_style screen-fixed", "kind": "screen_fixed", "box": s.get("box")},
                    sdir / s["montage"] if s.get("montage") else None))
    have = {d["id"] for d, _ in out}
    for d, src in inventory_devices(reap):
        if d["id"] not in have:
            out.append((d, src))
    return out


def inventory_state(reap):
    """(inventory.json, outputs {device|preset|sfx: {id: [group ids]}}) or (None, {})"""
    import inventory_labels as IL
    inv = Path(reap) / "inventory"
    try:
        ij = json.loads((inv / "inventory.json").read_text(encoding="utf-8"))
    except Exception:
        return None, {"device": {}, "preset": {}, "sfx": {}}
    lab = IL.parse_labels((inv / "LABELS.md").read_text(encoding="utf-8")) if (inv / "LABELS.md").exists() else {}
    _, _, outs = IL.resolve(lab, {g["id"]: g["n"] for g in ij["groups"]})
    return ij, outs


def _members(ij, gids, item_nums=None):
    gs = {g["id"]: g for g in ij["groups"]}
    return [ij["items"][i] for g in gids for i in gs[g]["members"]]


def _label_members(reap, ij, kind, oid):
    """the items one output (device / preset / sfx id) really covers: in a rare bucket only the numbered items
    (#5 device x -> item 5; rest -> the items no number names), in a normal group all of them; `same as` groups
    inherit the label of the group they point at"""
    import inventory_labels as IL
    inv = Path(reap) / "inventory"
    lab = IL.parse_labels((inv / "LABELS.md").read_text(encoding="utf-8")) if (inv / "LABELS.md").exists() else {}
    gs = {g["id"]: g for g in ij["groups"]}
    ents, _, _ = IL.resolve(lab, {g["id"]: g["n"] for g in ij["groups"]})
    out = []
    for gid, ent in ents.items():
        if any(k == "same" for _, k, _ in ent):
            tgt = next(v for _, k, v in ent if k == "same")
            ent = [e for e in ents.get(tgt, []) if e[0] == "all"]
        mem = gs[gid]["members"]
        named = {s for s, _, _ in ent if isinstance(s, int)}
        for scope, k, v in ent:
            if k != kind or v != oid:
                continue
            if scope == "all":
                out += mem
            elif scope == "rest":
                out += [i for n, i in enumerate(mem, 1) if n not in named]
            elif 1 <= scope <= len(mem):
                out.append(mem[scope - 1])
    seen = set()
    return [ij["items"][i] for i in out if not (i in seen or seen.add(i))]


def inventory_devices(reap):
    """[(device dict, ref image)] for every `device ID` label of the inventory; the ref image stacks the group sheets"""
    ij, outs = inventory_state(reap)
    res = []
    if not ij:
        return res
    gs = {g["id"]: g for g in ij["groups"]}
    tmp = Path(reap) / "inventory" / "_refs"
    tmp.mkdir(exist_ok=True)
    for did, gids in outs["device"].items():
        mem = _label_members(reap, ij, "device", did) or _members(ij, gids)
        mem = moments(mem)
        mem = list({id(m): m for m in [m for k, m in enumerate(mem) if k % max(1, len(mem) // 8) == 0] + mem}.values())   # examples spread over videos
        durs = sorted(float(m.get("dur") or 0) for m in mem if m.get("dur"))
        fams = sorted({gs[g]["fam"] for g in gids})
        tags = [t for g in gids for t in gs[g].get("tags") or []]
        ims = [cv2.imread(str(Path(reap) / "inventory" / gs[g]["sheet"])) for g in gids[:3]]
        ims = [i for i in ims if i is not None]
        ref = None
        if ims:
            w = max(i.shape[1] for i in ims)
            ref = tmp / f"{did}.jpg"
            cv2.imwrite(str(ref), np.vstack([cv2.copyMakeBorder(i, 0, 0, 0, w - i.shape[1], cv2.BORDER_CONSTANT) for i in ims]))
        uniq = list({id(m): m for m in mem}.values())
        mins = float(ij.get("studied_min") or 0)
        res.append(({"id": did, "looks_like": f"{'/'.join(fams)} {tags[0] if tags else ''}".strip(),
                     "duration_s": durs[len(durs) // 2] if durs else 3.0,
                     "per_min": round(len(uniq) / mins, 2) if mins else round(sum(gs[g]["per_min"] for g in gids), 2),
                     "per_min_source": f"inventory: {len(uniq)} moments in {mins:g} min",
                     "videos": len({m["vid"] for m in uniq}), "source": "inventory " + ", ".join(dict.fromkeys(gids)),
                     "kind": fams[0] if fams else "graphic",
                     "examples": [f"{m['vid']}@{int(m['t'] // 60)}:{m['t'] % 60:04.1f}" for m in mem[:8]]}, ref))
    return res


def moments(items):
    """the items of a device as moments of the channel, each once: a shot, and the pop, tick, animation or move that the inventory lists
    inside that same shot, are one moment. -> the items that stand for them"""
    out = []
    for m in sorted(items, key=lambda m: (m["fam"] != "shot", m["vid"], m["t"])):
        a, b = float(m["t"]), float(m["t"]) + float(m.get("dur") or 0)
        if m["fam"] == "shot" or not any(k["vid"] == m["vid"] and a <= e + .5 and b >= s - .5 for k, s, e in out):
            out.append((m, a, b))
    return sorted((m for m, _, _ in out), key=lambda m: (m["vid"], m["t"]))


def camera_stub(reap, merged):
    """camera.json: one preset per `preset ID` label, with the measured medians of its shots; else the measured mix"""
    ij, outs = inventory_state(reap)
    pres = []
    for pid, gids in (outs.get("preset") or {}).items():
        mem = [m for m in _members(ij, gids) if m.get("cam")]
        med = lambda k: round(float(np.median([m["cam"].get(k) or 0 for m in mem])), 3) if mem else None
        kinds = sorted({m["cam"]["kind"] for m in mem})
        pres.append({"id": pid, "kind": "/".join(kinds), "zoom_pct_s": med("zoom_pct_s"), "pan_x_s": med("pan_x_s"),
                     "pan_y_s": med("pan_y_s"), "rot_deg_s": med("rot_deg_s"),
                     "shot_s": round(float(np.median([m.get("dur") or 0 for m in mem])), 2) if mem else None,
                     "share_of_shots": None, "examples": [f"{m['vid']}@{int(m['t'] // 60)}:{m['t'] % 60:04.1f}" for m in mem[:6]],
                     "easing": "TODO: measure 2-3 examples (analyze.py path / motion on a channel clip)"})
    return {"presets": pres, "measured": (merged or {}).get("camera_path"),
            "note": "rebuild each preset in the compositions / hf_build camera; units: zoom %/s, pan in frame widths/s"}


def sfx_stub(reap):
    ij, outs = inventory_state(reap)
    ev = {}
    for sid, gids in (outs.get("sfx") or {}).items():
        mem = _members(ij, gids)
        ev[sid] = {"kind": sorted({m.get("how") for m in mem if m.get("how")}), "lands_on": sorted({m.get("on") for m in mem if m.get("on")}),
                   "count": len(mem), "examples": [f"{m['vid']}@{int(m['t'] // 60)}:{m['t'] % 60:04.1f}" for m in mem[:6]],
                   "file": "TODO: a licensed recording of this kind (CC0), never the reference's sound"}
    mus = list(((ij or {}).get("music") or {}).values())
    bed = {"measured": mus[:3], "kind": "TODO: drone / pad / music / none, from analyze.py sound", "db_under_voice": None} if mus else None
    return {"events": ev, "music_bed": bed}


TYPE_ROLE = {"font": "TODO", "weight": "TODO", "case": "TODO", "size_pct_h": "TODO", "colour": "TODO", "effect": "TODO"}


def write_extras(out, reap, merged, st):
    """camera.json, sfx_map.json, type_roles: written once, then the agent's (never overwritten)"""
    if not (out / "camera.json").exists():
        (out / "camera.json").write_text(json.dumps(camera_stub(reap, merged), indent=1), encoding="utf-8")
    else:                                   # new preset labels since: add them, keep the rest
        cj = json.loads((out / "camera.json").read_text(encoding="utf-8"))
        have = {p.get("id") for p in cj.get("presets") or []}
        cj.setdefault("presets", []).extend(p for p in camera_stub(reap, merged)["presets"] if p["id"] not in have)
        (out / "camera.json").write_text(json.dumps(cj, indent=1), encoding="utf-8")
    new = sfx_stub(reap)
    if not (out / "sfx_map.json").exists():
        (out / "sfx_map.json").write_text(json.dumps(new, indent=1), encoding="utf-8")
    else:
        sm = json.loads((out / "sfx_map.json").read_text(encoding="utf-8"))
        for k, v in new["events"].items():
            sm.setdefault("events", {}).setdefault(k, v)
        if not sm.get("music_bed") and new.get("music_bed"):
            sm["music_bed"] = new["music_bed"]
        (out / "sfx_map.json").write_text(json.dumps(sm, indent=1), encoding="utf-8")
    st.setdefault("type_roles", {"title": dict(TYPE_ROLE), "body": dict(TYPE_ROLE)})


def starter(out, st, reap=None, drawn=False):
    """the shared library, its settings and the builders' brief, for a pack that does not have them yet. drawn: a drawn channel needs no shelf of ready effects"""
    src, dev, new = HERE.parents[1] / "assets" / "pack_starter", out / "pack" / "devices", []
    scripts = HERE.parent.as_posix()

    def put(f, text):
        if not f.exists():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8", newline="\n")
            new.append(f.relative_to(out).as_posix())
    put(dev / "common.py", (src / "common.py").read_text(encoding="utf-8").replace("@SCRIPTS@", scripts))
    for f in [] if drawn else sorted((src / "shelf").glob("*.py")):   # the shelf of ready effects stands beside common.py, which it imports
        put(dev / f.name, f.read_text(encoding="utf-8").replace("@SCRIPTS@", scripts))
    kit, pal = json.loads((src / "kit.json").read_text(encoding="utf-8")), st.get("palette") or {}

    def first(v, default, ok=lambda x: True):       # a palette made by hand may have names: {"filmed page": "#f4efee"}
        v = list(v.values()) if isinstance(v, dict) else [v] if isinstance(v, str) else list(v or [])
        return next((x for x in v if re.fullmatch(r"#[0-9a-fA-F]{6}", str(x)) and ok(x)), default)

    def light(x):
        return sum(k * int(x[i:i + 2], 16) for k, i in ((.299, 1), (.587, 3), (.114, 5)))
    acc, text = first(pal.get("accents"), kit["colours"]["accent"]), first(pal.get("text"), kit["colours"]["text"])
    kit["colours"].update(ground=first(pal.get("backgrounds"), "#101010" if light(text) > 128 else "#f4f4f4", lambda x: abs(light(x) - light(text)) > 100), accent=acc, text=text)
    kit["marker"]["colour"] = acc
    push = ((st.get("camera_path") or {}).get("push_pct_s") or {}).get("median")
    if push:                                        # the everyday creep of the channel; a fast push is a move of its own, with keys
        kit["camera"]["push"] = round(min(.05, max(.004, float(push) / 100)), 4)
    A, named = out / "pack" / "assets", st.get("fonts") or {}
    files = sorted((f for f in A.glob("*") if f.suffix.lower() in (".ttf", ".otf")), key=lambda f: ("italic" in f.stem.lower(), not re.search(r"vf|variable|\[", f.stem, re.I), "regular" not in f.stem.lower(), f.stem)) if A.is_dir() else []
    flat = lambda x: re.sub(r"[^a-z0-9]", "", str(x or "").lower())
    for role in kit["fonts"]:
        name = flat(named.get(role) or (named.get("page") or named.get("sentence") if role == "body" else ""))
        kit["fonts"][role] = next((f.name for f in files if name and flat(f.stem).startswith(name)), "")
    put(dev / "kit.json", json.dumps(kit, indent=1))
    put(out / "BUILDER.md", (src / "BUILDER.md").read_text(encoding="utf-8").replace("@SCRIPTS@", scripts).replace("@PACK@", out.resolve().as_posix())
        .replace("@REAP@", Path(reap).resolve().as_posix() if reap else "{{the reap folder}}"))
    import gsap_file
    why = gsap_file.ensure(A)                        # without it no page of the kit moves and no page check can run
    if why:
        print(f"MISSING: {why}")
    if new and not drawn:
        print(f"starter: {', '.join(new)}. Put the font files into pack/assets and name them in kit.json, then correct its colours and marker.")
    return new


def init(a):
    reap, out = Path(a.reap), Path(a.out)
    import pack_parts
    if pack_parts.list_file(reap).exists():              # the list of effects is there: a kit from the list, no report needed
        return pack_parts.init(a)
    ensure_report(reap)
    rep = json.loads((reap / "style_report.json").read_text(encoding="utf-8"))
    sdir = Path(a.style_dir) if a.style_dir else reap / "style"
    cs = json.loads((sdir / "channel_style.json").read_text(encoding="utf-8")) if (sdir / "channel_style.json").exists() else None
    if cs:
        cs["_dir"] = str(sdir)
    else:
        print(f"no {sdir / 'channel_style.json'}: only the devices step is used (run reap_channel.py style for captions, prints, "
              "screen-fixed elements)")
    merged = json.loads((reap / "merged.json").read_text(encoding="utf-8")).get("summary", {}) if (reap / "merged.json").exists() else {}
    picks = json.loads((reap / "picks.json").read_text(encoding="utf-8")) if (reap / "picks.json").exists() else {}
    old = json.loads((out / "style.json").read_text(encoding="utf-8")) if a.data_only and (out / "style.json").exists() else {}
    (out / "pack" / "compositions").mkdir(parents=True, exist_ok=True)
    (out / "pack" / "assets").mkdir(parents=True, exist_ok=True)
    (out / "ref").mkdir(parents=True, exist_ok=True)
    col = rep.get("colours") or {}
    accents = [c["hex"] for c in col.get("accents", [])] or ["#f2b544"]
    bgs = [c["hex"] for c in col.get("common_backgrounds", [])] or ["#101010"]
    devices = []
    for d, src in collect_devices(reap, rep, cs):
        name = f"{d['id'].lower()}_{slug(d['looks_like'])}"
        if src and Path(src).exists() and not (a.data_only and (out / "ref" / f"{d['id']}.jpg").exists()):
            shutil.copy(src, out / "ref" / f"{d['id']}.jpg")
        devices.append(dict(d, name=name, template=f"compositions/{name}.html",
                            trigger="TODO: what in the script calls this device (read the subs around the examples)",
                            variables=[{"id": "title", "type": "string", "label": "Main text", "default": "Main text"},
                                       {"id": "label", "type": "string", "label": "Small label", "default": "Label"},
                                       {"id": "image", "type": "string", "label": "Background image (assets/...)", "default": ""}]))
    if not devices:
        print("WARNING: no device to template (everything was base layer, bug or intro): write the pack by hand from the sheets")
    style = {"name": a.name or (picks.get("channel") or "style"), "source": picks.get("url"), "videos": rep.get("videos"),
             "studied_min": rep.get("studied_min"), "pace": rep.get("pace"), "mix": rep.get("mix"),
             "footage_moves": rep.get("footage_moves"),
             "camera_path": merged.get("camera_path"), "camera_moves": merged.get("camera_moves"),
             "picture": (cs or {}).get("render_mix"),
             "palette": {"accents": accents, "backgrounds": bgs, "text": "#ffffff"},
             "fonts": {"title": "Inter", "body": "Inter", "note": "TODO: closest free font, matched on a zoomed frame"},
             "devices": devices}
    if a.data_only:                                     # what somebody wrote by hand wins over the measured stub
        by = {d["id"]: d for d in old.get("devices", [])}
        if by:                                          # a list somebody has already made: only labelled devices join it, never the detector's guesses
            devices = [d for d in devices if d["id"] in by or str(d.get("source")).startswith("inventory")]
        for d in devices:
            d["template"] = own_page(out, d["id"]) or d["template"]
        style = {**style, **{k: v for k, v in old.items() if v not in (None, "", [], {})},
                 "devices": [{**d, **by.pop(d["id"], {})} for d in devices] + list(by.values())}
        devices = style["devices"]
    write_extras(out, reap, merged, style)
    (out / "style.json").write_text(json.dumps(style, indent=1, ensure_ascii=False), encoding="utf-8")
    starter(out, style, reap)
    if a.data_only:
        print(f"style.json ({len(devices)} devices), camera.json, sfx_map.json -> {out}. No theme, no index, no page was written.")
        return
    kept = []

    def once(name, write):
        if a.again or not (out / name).exists():
            write()
        else:
            kept.append(name)
    once("pack/theme.css", lambda: write_theme(out, style))
    for d in devices:
        once(f"pack/{d['template']}", lambda: write_template(out, d))
    once("pack/index.html", lambda: write_demo(out, style))
    once("STYLE.md", lambda: write_spec(out, style))
    if kept:
        print(f"kept as they are: {', '.join(kept[:6])}{' ...' if len(kept) > 6 else ''} (--again writes them new)")
    print(f"style pack -> {out}  ({len(devices)} device templates). Next: view ref/*.jpg, zoom with frames.py, "
          f"fill STYLE.md, then rewrite each pack/compositions/*.html to match its reference.")


def own_page(out, did):
    """a page written by hand for this device: the only compositions/<id>*.html there is"""
    f = [p for p in (out / "pack" / "compositions").glob("*.html") if re.match(re.escape(did.lower()) + r"(?![a-z0-9])", p.stem.lower())]
    return f"compositions/{f[0].name}" if len(f) == 1 else None


def add_font_roles(out, st):
    """a theme that exists is somebody's work: only the --font-<role> lines it lacks are added"""
    f = out / "pack" / "theme.css"
    if not f.exists():
        return write_theme(out, st)
    t = f.read_text(encoding="utf-8")
    new = [f"  --font-{r}: '{v['font']}', sans-serif;" for r, v in (st.get("type_roles") or {}).items()
           if isinstance(v, dict) and v.get("font") not in (None, "", "TODO") and f"--font-{r}" not in t]
    if new:
        f.write_text(t.rstrip() + "\n:root {\n" + "\n".join(new) + "\n}\n", encoding="utf-8")


def write_theme(out, st):
    p = st["palette"]
    lines = [":root {", f"  --bg: {p['backgrounds'][0]};", f"  --text: {p['text']};"]
    lines += [f"  --accent{i + 1}: {c};" for i, c in enumerate(p["accents"][:6])]
    lines += [f"  --font-title: '{st['fonts']['title']}', sans-serif;", f"  --font-body: '{st['fonts']['body']}', sans-serif;"]
    lines += [f"  --font-{r}: '{(v.get('font') if isinstance(v, dict) and v.get('font') not in (None, 'TODO') else st['fonts']['body'])}', sans-serif;"
              for r, v in (st.get("type_roles") or {}).items() if r not in ("title", "body")]
    lines += ["}"]
    from shotbook import BASE_CSS                   # without it a clip in a page is a stamp in the corner
    (out / "pack" / "theme.css").write_text(BASE_CSS + "\n".join(lines) + "\n", encoding="utf-8")


TEMPLATE = """<!-- {id} {looks}: measured median {dur} s, {per_min} per minute, in {videos} videos.
     Reference: ../../ref/{id}.jpg - rebuild THAT look here (layout, colours, font, how it enters and leaves).
     Variables: title, label, image. Keep ids prefixed with "{name}-". -->
<template>
  <style>
    #root {{ position: absolute; inset: 0; background: var(--bg); overflow: hidden; }}
    #{name}-image {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
    #{name}-card {{ position: absolute; left: 8%; bottom: 14%; padding: 18px 28px; background: rgba(0,0,0,.55);
      border-left: 6px solid var(--accent1); color: var(--text); font-family: var(--font-title); }}
    #{name}-title {{ font-size: 64px; font-weight: 700; line-height: 1.05; }}
    #{name}-label {{ font-size: 28px; opacity: .8; margin-top: 8px; font-family: var(--font-body); }}
  </style>
  <div id="root" data-composition-id="{name}" data-width="1920" data-height="1080"
       data-composition-variables='{vars}'>
    <img id="{name}-image" class="clip" data-start="0" data-duration="{dur}" data-var-src="image" alt="">
    <div id="{name}-card" class="clip" data-start="0.2" data-duration="{dur_in}">
      <div id="{name}-title" data-var-text="title">Main text</div>
      <div id="{name}-label" data-var-text="label">Label</div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.fromTo("#{name}-image", {{ scale: 1.0 }}, {{ scale: 1.06, duration: {dur}, ease: "none" }}, 0);   // slow push, as on footage
    tl.fromTo("#{name}-card", {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: 0.35, ease: "power3.out" }}, 0.2);
    window.__timelines["{name}"] = tl;
  </script>
</template>
"""


def write_template(out, d):
    dur = round(min(max(float(d["duration_s"] or 3), 1.5), 12), 2)
    html = TEMPLATE.format(id=d["id"], looks=d["looks_like"], dur=dur, dur_in=round(dur - 0.2, 2), per_min=d["per_min"],
                           videos=d["videos"], name=d["name"], vars=json.dumps(d["variables"]).replace("'", "&#39;"))
    (out / "pack" / d["template"]).write_text(html, encoding="utf-8")


def write_demo(out, st):
    (out / "pack" / "index.html").write_text(demo_page(st), encoding="utf-8")


def demo_page(st):
    t, hosts = 0.0, []
    for d in st["devices"]:
        dur = round(min(max(float(d["duration_s"] or 3), 1.5), 12), 2)
        vals = json.dumps({"title": str(d.get("looks_like") or d["name"])[:40], "label": d["id"]}).replace("&", "&amp;").replace("'", "&#39;")
        hosts.append(f'      <div id="{d["name"]}" data-composition-id="{d["name"]}" data-composition-src="{d["template"]}"\n'
                     f'           data-start="{round(t, 2)}" data-duration="{dur}" data-track-index="1" data-track-kind="graphics"\n'
                     f"           data-width=\"1920\" data-height=\"1080\" data-variable-values='{vals}'></div>")
        t += dur
    html = f"""<!doctype html>
<!-- Demo reel of the style pack "{st['name']}": every device once, at its measured duration. Render it, take one still
     per device and run: python analyze.py pack sheet <style dir> --frames <stills dir> -->
<html>
  <head>
    <meta charset="utf-8">
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <link rel="stylesheet" href="theme.css">
    <style> body {{ margin: 0; background: var(--bg); }} </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{round(max(t, 1), 2)}" data-width="1920" data-height="1080">
{chr(10).join(hosts)}
    </div>
    <script>
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
"""
    return html


def write_spec(out, st):
    p, L = st["pace"] or {}, []
    L += [f"# STYLE: {st['name']}", "", f"Source: {st.get('source')} - {len(st.get('videos') or [])} videos, "
          f"{st.get('studied_min')} min studied (style_report.json). Every number here is measured; every device was "
          "viewed on its montage and zoomed with frames.py.", "",
          "## 1. Pace", f"- median shot {p.get('median_shot_s')} s (p10 {p.get('p10_s')} / p90 {p.get('p90_s')}), "
          f"{p.get('cuts_per_min')} cuts/min; first minute: median {p.get('hook_median_shot_s')} s",
          "- median by kind: " + ", ".join(f"{k} {v} s" for k, v in (p.get("median_by_kind_s") or {}).items()), "",
          "## 2. Shot mix (screen time)"]
    L += [f"- {k}: {v['time_share'] * 100:.0f} %" for k, v in sorted((st.get("mix") or {}).items(),
                                                                       key=lambda kv: -kv[1]["time_share"])]
    cp = st.get("camera_path") or {}
    pp = cp.get("push_pct_s") or {}
    L += ["", "## 3. Camera", "- on footage (devices step): " + ", ".join(f"{k} {v * 100:.0f} %" for k, v in (st.get("footage_moves") or {}).items()),
          (f"- camera path over each whole shot (analyze.py, merged.json): push-in on {(cp.get('push_share') or 0) * 100:.0f} % of the shots "
           f"(median {pp.get('median')} %/s, p10 {pp.get('p10')} / p90 {pp.get('p90')}), pull-out {(cp.get('pull_share') or 0) * 100:.0f} %, "
           f"pan {(cp.get('pan_share') or 0) * 100:.0f} %, held {(cp.get('hold_share') or 0) * 100:.0f} %" if cp.get("push_share") is not None
           else "- camera path: TODO (re-run reap_channel.py analyze: merged.json has no camera_path yet)"),
          "- exact curves of 2-3 typical moves: TODO (camera_path.py: zoom %, pan, eased or linear, running at the cut)",
          "", "## 4. Colours and type", f"- accents {', '.join(st['palette']['accents'])}; backgrounds {', '.join(st['palette']['backgrounds'])}",
          "- fonts: TODO (closest Google font for titles / labels / body, sizes as a share of frame height)", "",
          "", "## 4b. Character drawing (drawn / rendered characters only; delete for a channel without characters)",
          "- outline width (px at 1080p): TODO", "- head / body height ratio: TODO", "- eye size (share of the head height): TODO",
          "- measure with `scripts/character_measure.py` (TODO: run it when it is in scripts/; until then reap_tools.py zoom on 3 characters and count pixels)", "",
          "## 5. Devices (one section each: what it is, layout, colours, font, entrance / exit in frames, duration, trigger)"]
    for d in st["devices"]:
        L += ["", f"### {d['id']} {d['name']}", f"- measured: {d['looks_like']}, median {d['duration_s']} s, "
              f"{d['per_min'] if d.get('per_min') is not None else '-'}/min, in {d['videos']} videos ({d.get('source')}) - reference "
              f"`ref/{d['id']}.jpg`, template `pack/{d['template']}`",
              "- looks: TODO", "- motion: TODO (frames.py strip: entrance, hold, exit)", f"- trigger: TODO"]
    L += ["", "## 6. Not reproduced / substitutes", "- TODO", ""]
    (out / "STYLE.md").write_text("\n".join(L), encoding="utf-8")


def six(video, a, b, n=6, size=(640, 360)):
    """n pictures spread over a stretch, first and last just inside it"""
    pad = min(.04, (b - a) / 10)
    a, b = a + pad, b - pad
    fps = max((n - 1) / max(b - a, .05), .1)
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{max(0, a):.3f}", "-i", str(video), "-t", f"{b - a + 1 / fps:.3f}", "-an",
                        "-vf", f"select='gte(t+.017,selected_n/{fps:.4f})',setpts=N/30/TB,scale={size[0]}:{size[1]}:force_original_aspect_ratio=decrease,pad={size[0]}:{size[1]}:-1:-1",
                        "-r", "30", "-frames:v", str(n), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdin=subprocess.DEVNULL, capture_output=True)
    # select, not the fps filter: that one takes the last picture of each step, half a step late, and at the end the next device's
    k = size[0] * size[1] * 3
    fr = [np.frombuffer(r.stdout[i:i + k], np.uint8).reshape(size[1], size[0], 3) for i in range(0, len(r.stdout) // k * k, k)]
    return fr + fr[-1:] * (n - len(fr))


def fit(im, w=640, h=360):
    k = min(w / im.shape[1], h / im.shape[0])
    im = cv2.resize(im, (max(1, int(im.shape[1] * k)), max(1, int(im.shape[0] * k))), interpolation=cv2.INTER_AREA)
    out = np.zeros((h, w, 3), np.uint8)
    out[(h - im.shape[0]) // 2:(h - im.shape[0]) // 2 + im.shape[0], (w - im.shape[1]) // 2:(w - im.shape[1]) // 2 + im.shape[1]] = im
    return out


def bar(text, w, h=30):
    im = np.zeros((h, w, 3), np.uint8)
    cv2.putText(im, text, (8, h - 9), cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 1, cv2.LINE_AA)
    return im


def sheet(a):
    from concurrent.futures import ThreadPoolExecutor
    import pack_review
    sd = Path(a.style)
    st = json.loads((sd / "style.json").read_text(encoding="utf-8")) if (sd / "style.json").exists() else {}
    marks = json.loads((sd / "reel_marks.json").read_text(encoding="utf-8")) if (sd / "reel_marks.json").exists() else {}
    reel = max((sd / "pack" / "renders").glob("*.mp4"), key=lambda p: p.stat().st_mtime, default=None)
    ids = list(dict.fromkeys([d["id"] for d in st.get("devices", [])] + [p.stem for p in sorted((sd / "ref").glob("*.jpg"))]))
    ids = [i for i in ids if not a.only or i in a.only]
    (sd / "compare").mkdir(exist_ok=True)

    def theirs(i):
        m = pack_review.moment(sd, i)
        fr = six(*m) if m else []
        if not fr:
            f = sorted((sd.parent / "reap" / "style" / "zoom" / i).glob("frame_*.jpg"))
            fr = [fit(cv2.imread(str(f[k]))) for k in np.linspace(0, len(f) - 1, 6).round().astype(int)] if len(f) >= 3 else []
        if fr:
            return np.vstack([np.hstack(fr[:3]), np.hstack(fr[3:])]), "the moment of the proof" if m else "reap/style/zoom"
        im = cv2.imread(str(sd / "ref" / f"{i}.jpg"))
        return (None, "") if im is None else (fit(im, 1920, 720), "ref montage: no moment known, see compare.py diff")

    def ours(i):
        m, clip = marks.get(i), sd / "proof" / i / "ours" / "clip.mp4"
        if reel and isinstance(m, dict):
            return six(reel, float(m["start"]), float(m["end"])), "reel"
        if clip.exists():
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(clip)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
            return six(clip, 0, float(r.stdout or 1)), "proof clip"
        for root in filter(None, (a.frames, sd / "stills")):
            f = next((p for p in (Path(root) / f"{n}{e}" for n in (i, i.lower()) for e in (".png", ".jpg")) if p.exists()), None)
            if f:
                return [fit(cv2.imread(str(f)))], "one still"
        return [], ""

    def one(i):
        (r, rw), (g, gw) = theirs(i), ours(i)
        if r is None or not len(g):
            return f"  {i}: {'no reference moment and no ref montage' if r is None else 'no reel, no proof clip and no still of ours'}"
        g = np.vstack([np.hstack(g[:3]), np.hstack(g[3:])]) if len(g) == 6 else fit(g[0], 1920, 720)
        cv2.imwrite(str(sd / "compare" / f"{i}.jpg"), np.vstack([bar(f"{i}: REFERENCE ({rw})", 1920), r, bar(f"{i}: OURS ({gw})", 1920), g]), [cv2.IMWRITE_JPEG_QUALITY, 88])
        return f"  compare/{i}.jpg"
    with ThreadPoolExecutor(3) as ex:
        print("\n".join(ex.map(one, ids)))


def reel_order(sd, st):
    """device ids in the order of pack/index.html, then the others as style.json lists them"""
    idx = sd / "pack" / "index.html"
    t = idx.read_text(encoding="utf-8") if idx.exists() else ""
    at = {d["id"]: t.find(f'"{d["template"]}"') for d in st["devices"] if d.get("template")}
    return sorted((d["id"] for d in st["devices"]), key=lambda i: (at.get(i, -1) < 0, at.get(i, 0)))


def as_they_are(clips, out, seconds):
    """clips that came out of one encoder with the same settings, joined without encoding them again. -> True when the length is right"""
    lst = out.with_suffix(".txt")
    lst.write_text("".join("file '" + c.resolve().as_posix().replace("'", "'\\''") + "'\n" for c in clips), encoding="utf-8")
    ok = not subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-map", "0:v:0", "-c", "copy", "-movflags", "+faststart", str(out)],
                            stdin=subprocess.DEVNULL, capture_output=True).returncode
    lst.unlink(missing_ok=True)
    if ok:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
        ok = abs(float(r.stdout or 0) - seconds) < .15
    return ok


CLIP_FACTS = "stream=duration,codec_name,profile,level,width,height,pix_fmt,r_frame_rate,time_base,color_space,color_range,has_b_frames,extradata_hash:format=duration"
PIECE = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-bsf:v", "h264_metadata=chroma_sample_loc_type=0"]       # as prove.py films


def clip_facts(f):
    """(what a clip is made like, its seconds): clips of one kind are joined as they are"""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", CLIP_FACTS, "-show_data_hash", "md5", "-of", "json", str(f)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    j = json.loads(r.stdout)
    v = (j.get("streams") or [{}])[0]
    return json.dumps({k: x for k, x in v.items() if k != "duration"}, sort_keys=True), float(v.get("duration") or j["format"]["duration"])


def reel_piece(clip, n, fps):
    """the clip of one effect at the rate and size of the reel, n pictures; kept beside it (reel.mp4) until the clip or a setting changes"""
    out, rec = clip.with_name("reel.mp4"), clip.with_name("reel.json")
    key = hashlib.sha1(json.dumps([PIECE, fps, n]).encode() + clip.read_bytes()).hexdigest()
    try:
        if out.stat().st_size and json.loads(rec.read_text(encoding="utf-8"))["key"] == key:
            return out, False
    except (OSError, ValueError, KeyError):
        pass
    new = clip.with_name(".reel.mp4")
    if subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(clip), "-an", "-vf", f"fps={fps:g},scale=1920:1080,setsar=1,format=yuv420p,tpad=stop_mode=clone:stop=3,trim=end_frame={n},setpts=PTS-STARTPTS",
                       *PIECE, "-r", f"{fps:g}", "-threads", "4", str(new)], stdin=subprocess.DEVNULL).returncode:
        sys.exit(f"ffmpeg could not read {clip}")
    new.replace(out)
    rec.write_text(json.dumps({"key": key}), encoding="utf-8")
    return out, True


def join_pictures(clips, kinds, counts, out, fps):
    """the clips one after the other, `counts` pictures each. Clips of one kind go in as they are, the others as their kept piece -> pieces made now"""
    fit, made = Counter(k for k in kinds if f'"r_frame_rate": "{fps:g}/1"' in k and '"width": 1920' in k and '"height": 1080' in k), 0
    best = fit.most_common(1)[0][0] if fit else ""
    for every in (False, True):                              # when a piece did not come out like the other clips, all of them become pieces
        with ThreadPoolExecutor(3) as ex:
            files = list(ex.map(lambda c, k, n: (c, None) if k == best and not every else reel_piece(c, n, fps), clips, kinds, counts))
            now = set(ex.map(lambda f, k: k if f[1] is None else clip_facts(f[0])[0], files, kinds))
        made += sum(bool(new) for _, new in files)
        if len(now) == 1 and as_they_are([f for f, _ in files], out, sum(counts) / fps):
            return made
    sys.exit("ffmpeg could not join the clips")


def soft_peaks(movie, marks, most=-1.0):
    """the true peak of the reel's sound at `most` dBTP or lower: a stroke that lands on a loud beat goes over it although both are quiet enough alone.
    The limiter of mix_audio.py takes these places down, and it says which"""
    sys.path[:0] = [str(HERE), str(HERE.parent)]
    import recorded_audio
    from mix_audio import SR, limit, peaks, true_peak

    def heard(f):
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(f), "-map", "0:a:0", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, stdin=subprocess.DEVNULL)
        return np.frombuffer(r.stdout, np.float32).reshape(-1, 2)
    x = heard(movie)
    was = now = true_peak(x)
    if was <= most:
        print(f"sound: true peak {was:.1f} dBTP")
        return
    p = 20 * np.log10(np.maximum(peaks(x), 1e-9))
    step = SR // 10
    hot = [(i * step / SR, float(p[i * step:(i + 1) * step].max())) for i in range(len(p) // step + 1) if len(p[i * step:(i + 1) * step]) and p[i * step:(i + 1) * step].max() > most]
    by = {}
    for t, v in hot:
        i = next((i for i, m in marks.items() if m["start"] <= t < m["end"]), "end")
        by[i] = max(by.get(i, (-99, 0)), (v, t))
    rows, ceil = json.loads(recorded_audio.receipt(movie).read_text(encoding="utf-8"))["sources"], most - .3
    new = movie.with_name(".quiet.mp4")
    for _ in range(4):                                       # the encoder of the file adds a little again
        y, _share = limit(x, ceil)
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(movie), "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "pipe:0", "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "0", "-c:v", "copy",
                            "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", str(new)], input=y.astype(np.float32).tobytes())
        now = true_peak(heard(new)) if not r.returncode else 99
        if now <= most:
            break
        ceil -= max(.3, now - most + .1)
    if now > most:
        new.unlink(missing_ok=True)
        sys.exit(f"the true peak of the reel is {was:+.1f} dBTP and the limiter did not bring it to {most:g}: lower gain_db of the sounds in {', '.join(by)}")
    new.replace(movie)
    recorded_audio.record(movie, rows)
    print(f"sound: true peak was {was:+.1f} dBTP, now {now:.1f}. Lowered: " + ", ".join(f"{i} at {t:.1f} s by {v - ceil:.1f} dB" for i, (v, t) in list(by.items())[:12]) +
          (f" and {len(by) - 12} more" if len(by) > 12 else "") + ". Take 2 to 3 dB off gain_db of a sound that is named with more than 3 dB")


def join_reel(a):
    """the reel = the proof clip of every device, joined. The browser has just drawn those pictures once: it need not do it again"""
    sd = Path(a.style)
    st = json.loads((sd / "style.json").read_text(encoding="utf-8"))
    clip = lambda i: sd / "proof" / i / "ours" / "clip.mp4"
    order = [i for i in reel_order(sd, st) if not a.only or i in a.only]
    lack = [i for i in order if not clip(i).exists()]
    if lack:
        print(f"no proof clip yet ({len(lack)}): {', '.join(lack)}")
    have = [i for i in order if i not in lack]
    if not have:
        sys.exit("nothing to join: compare.py device makes the clips")
    with ThreadPoolExecutor(4) as ex:
        facts = list(ex.map(lambda i: clip_facts(clip(i)), have))
    marks, t, counts = {}, 0, []
    for i, (_, seconds) in zip(have, facts):
        n = max(1, round(seconds * a.fps))
        marks[i] = {"start": round(t / a.fps, 4), "end": round((t + n) / a.fps, 4)}
        t += n
        counts.append(n)
    (sd / "pack" / "renders").mkdir(parents=True, exist_ok=True)
    silent = (sd / "SILENT.md").exists() or not (json.loads((sd / "sfx_map.json").read_text(encoding="utf-8")) if (sd / "sfx_map.json").exists() else {}).get("events")
    out = sd / "pack" / "renders" / "reel.mp4"
    pic = sd / "reel_picture.mp4" if a.audio_sources else out
    made = join_pictures([clip(i) for i in have], [k for k, _ in facts], counts, pic, a.fps)
    print(f"pictures: {made} pieces made, the other {len(have) - made} as they were")
    (sd / "reel_marks.json").write_text(json.dumps(marks, indent=1), encoding="utf-8")
    if a.audio_sources:
        src = Path(a.audio_sources)
        rows = json.loads(src.read_text(encoding="utf-8-sig"))
        rows = [r for r in rows if r.get("device") in (None, *marks)]
        if len(lost := [r["file"] for r in rows if r.get("role") == "sfx" and not r.get("device") and "at" not in r]) > 1:
            sys.exit(f"{len(lost)} effects have no place in the reel ({', '.join(map(str, lost[:4]))} ...): all of them would sound at second 0. Give each row \"device\": \"D07\" and \"at\": its second in that device")
        rows = [{**{k: v for k, v in r.items() if k != "device"}, **({"at": round(marks[r["device"]]["start"] + float(r.get("at") or 0), 3)} if r.get("device") else {}),
                 "file": str((src.resolve().parent / r["file"]).resolve())} for r in rows]
        man = sd / "reel_audio_sources.json"
        man.write_text(json.dumps(rows, indent=1), encoding="utf-8")
        if subprocess.run([sys.executable, str(HERE / "recorded_audio.py"), str(pic), str(man), str(out)], stdin=subprocess.DEVNULL).returncode:
            sys.exit("the sounds were refused: see above")
        soft_peaks(out, marks)

    def settled(i):
        m = marks[i]
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{m['start'] + .6 * (m['end'] - m['start']):.3f}", "-i", str(pic), "-frames:v", "1", "-vf", "scale=480:270", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                           stdin=subprocess.DEVNULL, capture_output=True)
        return np.vstack([bar(i, 480, 24), np.frombuffer(r.stdout, np.uint8).reshape(270, 480, 3) if len(r.stdout) == 480 * 270 * 3 else np.zeros((270, 480, 3), np.uint8)])
    with ThreadPoolExecutor(4) as ex:
        tiles = list(ex.map(settled, have))
    while len(tiles) % 5:
        tiles.append(np.zeros_like(tiles[0]))
    cv2.imwrite(str(sd / "reel_sheet.jpg"), np.vstack([np.hstack(tiles[k:k + 5]) for k in range(0, len(tiles), 5)]), [cv2.IMWRITE_JPEG_QUALITY, 86])
    print(f"{pic}: {len(have)} devices, {t / a.fps:.1f} s; reel_marks.json, reel_sheet.jpg (one settled picture per device: LOOK at it)")
    print(f"-> {out} with its sounds" if a.audio_sources else "" if silent else "it has no sound yet: --audio-sources FILE adds the recordings of sfx_map.json")


def waves(a):
    """the 15 to 20 devices that carry the channel: most screen time, then most uses. The film may start when these are proven"""
    f = Path(a.style) / "style.json"
    st = json.loads(f.read_text(encoding="utf-8"))
    D = st.get("devices", [])
    sec = lambda d: float(d.get("per_min") or 0) * float(d.get("duration_s") or 3)
    rank = sorted(D, key=lambda d: (-sec(d), -float(d.get("per_min") or 0)))
    total = sum(map(sec, D)) or 1
    by_hand = {d["id"] for d in D if str(d.get("priority", "")).lower() == "main" and not d.get("priority_by")}
    n, got = 0, 0.0
    for d in rank:                                       # 85 % of the devices' screen time, 15 at least, 20 at most
        if n >= (a.n or 20) or (not a.n and n >= 15 and got >= .85 * total):
            break
        got, n = got + sec(d), n + 1
    main = by_hand | {d["id"] for d in rank[:n]}
    for d in D:
        if d["id"] in by_hand or (d.get("priority") and not d.get("priority_by")):
            continue                                     # set by hand: that stays
        d["priority"], d["priority_by"] = ("main" if d["id"] in main else "rest"), "pack waves"
    f.write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8")
    for d in rank:
        print(f"{d['priority']:5} {d['id']:5} {sec(d):5.1f} s a minute  {float(d.get('per_min') or 0):.2f}/min  {str(d.get('looks_like') or d.get('name'))[:70]}")
    print(f"{sum(d['priority'] == 'main' for d in D)} main devices, {100 * sum(sec(d) for d in D if d['priority'] == 'main') / total:.0f} % of the devices' screen time. "
          "Change \"priority\" by hand where the channel's signature is rare (a title card, a map).")


def groups(a):
    import review_sheets
    made = review_sheets.group_pages(Path(a.reap) / "inventory")
    print("\n".join(str(p) for p in made))


def sync(a):
    """add every device labelled in the inventory that style.json lacks: style.json entry, placeholder composition,
    ref/<id>.jpg, a demo-reel host, a STYLE.md stub section; camera.json / sfx_map.json gain new presets / sfx ids.
    Nothing that exists is rewritten. --data-only: style.json, camera.json, sfx_map.json and the missing ref pictures only."""
    out, reap = Path(a.style), Path(a.reap)
    st = json.loads((out / "style.json").read_text(encoding="utf-8"))
    have = {d["id"] for d in st.get("devices", [])}
    added = []
    for d, src in inventory_devices(reap):
        if d["id"] in have:
            continue
        name = f"{d['id'].lower()}_{slug(d['looks_like'])}"
        if src and Path(src).exists() and not (out / "ref" / f"{d['id']}.jpg").exists():
            (out / "ref").mkdir(exist_ok=True)
            shutil.copy(src, out / "ref" / f"{d['id']}.jpg")
        page = own_page(out, d["id"]) or f"compositions/{name}.html"
        name = Path(page).stem
        d = dict(d, name=name, template=page,
                 trigger="TODO: what in the script calls this device (read the subs around the examples)",
                 variables=[{"id": "title", "type": "string", "label": "Main text", "default": "Main text"},
                            {"id": "label", "type": "string", "label": "Small label", "default": "Label"},
                            {"id": "image", "type": "string", "label": "Background image (assets/...)", "default": ""}])
        st.setdefault("devices", []).append(d)
        if not a.data_only and not (out / "pack" / d["template"]).exists():
            write_template(out, d)
        added.append(d)
    merged = json.loads((reap / "merged.json").read_text(encoding="utf-8")).get("summary", {}) if (reap / "merged.json").exists() else {}
    write_extras(out, reap, merged, st)
    (out / "style.json").write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8")
    if added and not a.data_only:
        idx = out / "pack" / "index.html"
        t = idx.read_text(encoding="utf-8") if idx.exists() else ""
        m = re.search(r'data-composition-id="main" data-start="0" data-duration="([\d.]+)"', t)
        end = float(m.group(1)) if m else 0.0
        hosts = []
        for d in added:
            dur = round(min(max(float(d["duration_s"] or 3), 1.5), 12), 2)
            vals = json.dumps({"title": d["looks_like"][:40], "label": d["id"]}).replace("'", "&#39;")
            hosts.append(f'      <div id="{d["name"]}" data-composition-id="{d["name"]}" data-composition-src="{d["template"]}"\n'
                         f'           data-start="{round(end, 2)}" data-duration="{dur}" data-track-index="1" data-track-kind="graphics"\n'
                         f"           data-width=\"1920\" data-height=\"1080\" data-variable-values='{vals}'></div>")
            end += dur
        if m and "\n    </div>\n    <script>" in t:
            t = t.replace(m.group(0), m.group(0).replace(m.group(1), str(round(end, 2))))
            t = t.replace("\n    </div>\n    <script>", "\n" + "\n".join(hosts) + "\n    </div>\n    <script>", 1)
            idx.write_text(t, encoding="utf-8")
        elif not t:
            write_demo(out, st)
        else:
            print(f"index.html is written by hand: put {', '.join(d['id'] for d in added)} in it yourself")
        sm = out / "STYLE.md"
        if sm.exists():
            L = []
            for d in added:
                L += ["", f"### {d['id']} {d['name']}", f"- measured: {d['looks_like']}, median {d['duration_s']} s, {d['per_min']}/min, "
                      f"in {d['videos']} videos ({d['source']}) - reference `ref/{d['id']}.jpg`, template `pack/{d['template']}`",
                      "- looks: TODO", "- motion: TODO (strip: entrance, hold, exit)", "- trigger: TODO"]
            sm.write_text(sm.read_text(encoding="utf-8").rstrip() + "\n" + "\n".join(L) + "\n", encoding="utf-8")
    if not a.data_only:
        add_font_roles(out, st)
    print(f"pack sync: {len(added)} device(s) added ({', '.join(d['id'] for d in added) or 'none'}); "
          f"{len(st['devices'])} in style.json. camera.json / sfx_map.json / type_roles updated where new labels appeared.")


def main():
    if sys.argv[1:2] == ["material"]:                # the ready demo material: get | status | into | check
        import material_set
        return material_set.main(sys.argv[2:])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("reap")
    i.add_argument("--out", required=True)
    i.add_argument("--name")
    i.add_argument("--style-dir", help="channel_style.py output to read (default REAP_DIR/style)")
    i.add_argument("--data-only", action="store_true", help="style.json, camera.json, sfx_map.json only (entries written by hand win)")
    i.add_argument("--again", action="store_true", help="write the theme, the index, STYLE.md and the placeholder pages new even when they exist")
    s = sub.add_parser("sheet")
    s.add_argument("style")
    s.add_argument("--frames", help="a folder of stills <id>.png, for devices without a reel interval or a proof clip")
    s.add_argument("--only", nargs="+", metavar="ID")
    r = sub.add_parser("reel")
    r.add_argument("style")
    r.add_argument("--audio-sources", help="the manifest of the recorded sounds (lib/recorded_audio.py)")
    r.add_argument("--fps", type=float, default=30)
    r.add_argument("--only", nargs="+", metavar="ID")
    w = sub.add_parser("waves")
    w.add_argument("style")
    w.add_argument("--n", type=int, help="how many main devices (default: 85 %% of the screen time, between 15 and 20)")
    g = sub.add_parser("groups")
    g.add_argument("reap")
    t = sub.add_parser("starter")
    t.add_argument("style")
    t.add_argument("--reap")
    y = sub.add_parser("sync")
    y.add_argument("style")
    y.add_argument("--reap", required=True)
    y.add_argument("--data-only", action="store_true", help="style.json, camera.json, sfx_map.json only")
    m = sub.add_parser("merge", help="style/parts/*.json + the review -> style.json and every .md of the kit (nobody writes those by hand)")
    m.add_argument("style")
    m.add_argument("--reap", help="default: the reap folder beside the kit")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.cmd == "merge":
        import pack_parts
        return pack_parts.cmd_merge(a)
    {"init": init, "sheet": sheet, "sync": sync, "reel": join_reel, "waves": waves, "groups": groups,
     "starter": lambda a: starter(Path(a.style), json.loads((Path(a.style) / "style.json").read_text(encoding="utf-8")), a.reap) or print("the starter is there already")}[a.cmd](a)


if __name__ == "__main__":
    main()
