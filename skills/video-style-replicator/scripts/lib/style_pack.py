#!/usr/bin/env python3
"""Turn a channel's measured style (analyze.py channel) into a HyperFrames style pack: the style as code.

    python analyze.py pack init REAP_DIR --out work/<slug>/style [--name "My style"] [--style-dir REAP_DIR/style]
    python analyze.py pack sheet work/<slug>/style --frames DIR   # reference vs pack, side by side, per device
    python analyze.py pack sync work/<slug>/style --reap REAP_DIR # add the devices labelled in the inventory since init
                                                                  # (never touches a composition that exists)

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

sheet: after rendering stills of the demo reel (one per device, named <id>.png or .jpg in --frames), builds
compare/<id>.jpg = the reference montage on top, the render below. Judge them by eye: no number says "same look".
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import cv2
import numpy as np


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", (s or "").lower()).strip("_")[:24] or "device"


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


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
        out.append(({"id": f"S{d['k']:02d}", "looks_like": d.get("label"), "duration_s": d.get("hold_median_s") or 3.0,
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
        mem = sorted(mem, key=lambda m: (m["vid"], m["t"]))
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
                     "videos": len({m["vid"] for m in uniq}), "source": "inventory " + ", ".join(dict.fromkeys(gids)),
                     "kind": fams[0] if fams else "graphic",
                     "examples": [f"{m['vid']}@{int(m['t'] // 60)}:{m['t'] % 60:04.1f}" for m in mem[:8]]}, ref))
    return res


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


def init(a):
    reap, out = Path(a.reap), Path(a.out)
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
    (out / "pack" / "compositions").mkdir(parents=True, exist_ok=True)
    (out / "pack" / "assets").mkdir(parents=True, exist_ok=True)
    (out / "ref").mkdir(parents=True, exist_ok=True)
    col = rep.get("colours") or {}
    accents = [c["hex"] for c in col.get("accents", [])] or ["#f2b544"]
    bgs = [c["hex"] for c in col.get("common_backgrounds", [])] or ["#101010"]
    devices = []
    for d, src in collect_devices(reap, rep, cs):
        name = f"{d['id'].lower()}_{slug(d['looks_like'])}"
        if src and Path(src).exists():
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
    (out / "style.json").write_text(json.dumps(style, indent=1, ensure_ascii=False), encoding="utf-8")
    write_extras(out, reap, merged, style)
    (out / "style.json").write_text(json.dumps(style, indent=1, ensure_ascii=False), encoding="utf-8")
    write_theme(out, style)
    for d in devices:
        write_template(out, d)
    write_demo(out, style)
    write_spec(out, style)
    print(f"style pack -> {out}  ({len(devices)} device templates). Next: view ref/*.jpg, zoom with frames.py, "
          f"fill STYLE.md, then rewrite each pack/compositions/*.html to match its reference.")


def write_theme(out, st):
    p = st["palette"]
    lines = [":root {", f"  --bg: {p['backgrounds'][0]};", f"  --text: {p['text']};"]
    lines += [f"  --accent{i + 1}: {c};" for i, c in enumerate(p["accents"][:6])]
    lines += [f"  --font-title: '{st['fonts']['title']}', sans-serif;", f"  --font-body: '{st['fonts']['body']}', sans-serif;"]
    lines += [f"  --font-{r}: '{(v.get('font') if isinstance(v, dict) and v.get('font') not in (None, 'TODO') else st['fonts']['body'])}', sans-serif;"
              for r, v in (st.get("type_roles") or {}).items() if r not in ("title", "body")]
    lines += ["}"]
    (out / "pack" / "theme.css").write_text("\n".join(lines) + "\n", encoding="utf-8")


GSAP = "https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"


def own_gsap(out):
    """pack/assets/gsap.min.js, so no page waits for the network: the copy VSR_GSAP names, else downloaded once.
    -> what index.html loads (the web address when neither worked)"""
    f = out / "pack" / "assets" / "gsap.min.js"
    if not f.exists():
        try:
            named = os.environ.get("VSR_GSAP")
            f.write_bytes(Path(named).read_bytes() if named else urllib.request.urlopen(GSAP, timeout=30).read())
        except OSError as e:
            print(f"no copy of GSAP ({e}): the pages load it from the web. Put one at {f} and point index.html at it")
            return GSAP
    return "assets/gsap.min.js"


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
    t, hosts = 0.0, []
    for d in st["devices"]:
        dur = round(min(max(float(d["duration_s"] or 3), 1.5), 12), 2)
        vals = json.dumps({"title": d["looks_like"][:40], "label": d["id"]}).replace("'", "&#39;")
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
    <script src="{own_gsap(out)}"></script>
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
    (out / "pack" / "index.html").write_text(html, encoding="utf-8")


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


def sheet(a):
    st_dir = Path(a.style)
    frames = Path(a.frames)
    (st_dir / "compare").mkdir(exist_ok=True)
    ids = [d["id"] for d in json.loads((st_dir / "style.json").read_text(encoding="utf-8")).get("devices", [])]
    refs = {i: st_dir / "ref" / f"{i}.jpg" for i in ids}
    none = [i for i, r in refs.items() if not r.exists()]
    for did, ref in refs.items():
        if did in none:
            continue
        got = next((p for p in [frames / f"{did}.png", frames / f"{did}.jpg", frames / f"{did.lower()}.png"] if p.exists()), None)
        if not got:
            print(f"  {did}: no render still in {frames}")
            continue
        r, g = cv2.imread(str(ref)), cv2.imread(str(got))
        g = cv2.resize(g, (r.shape[1] // 2, int(g.shape[0] * (r.shape[1] // 2) / g.shape[1])))
        pad = np.zeros((g.shape[0], r.shape[1] - g.shape[1], 3), np.uint8)
        head = np.zeros((30, r.shape[1], 3), np.uint8)
        cv2.putText(head, f"{did}: reference (top) vs style pack render (bottom)", (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (255, 255, 255), 1, cv2.LINE_AA)
        cv2.imwrite(str(st_dir / "compare" / f"{did}.jpg"), np.vstack([head, r, np.hstack([g, pad])]))
        print(f"  compare/{did}.jpg")
    if none:
        sys.exit(f"no reference picture in {st_dir / 'ref'} for {', '.join(none)}: these have no comparison")


def sync(a):
    """add every device labelled in the inventory that style.json lacks: style.json entry, placeholder composition,
    ref/<id>.jpg, a demo-reel host, a STYLE.md stub section; camera.json / sfx_map.json gain new presets / sfx ids.
    Nothing that exists is rewritten."""
    out, reap = Path(a.style), Path(a.reap)
    st = json.loads((out / "style.json").read_text(encoding="utf-8"))
    have = {d["id"] for d in st.get("devices", [])}
    added = []
    for d, src in inventory_devices(reap):
        if d["id"] in have:
            continue
        name = f"{d['id'].lower()}_{slug(d['looks_like'])}"
        if src and Path(src).exists():
            shutil.copy(src, out / "ref" / f"{d['id']}.jpg")
        d = dict(d, name=name, template=f"compositions/{name}.html",
                 trigger="TODO: what in the script calls this device (read the subs around the examples)",
                 variables=[{"id": "title", "type": "string", "label": "Main text", "default": "Main text"},
                            {"id": "label", "type": "string", "label": "Small label", "default": "Label"},
                            {"id": "image", "type": "string", "label": "Background image (assets/...)", "default": ""}])
        st.setdefault("devices", []).append(d)
        if not (out / "pack" / d["template"]).exists():
            write_template(out, d)
        added.append(d)
    merged = json.loads((reap / "merged.json").read_text(encoding="utf-8")).get("summary", {}) if (reap / "merged.json").exists() else {}
    write_extras(out, reap, merged, st)
    (out / "style.json").write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8")
    if added:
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
        else:
            write_demo(out, st)
        sm = out / "STYLE.md"
        if sm.exists():
            L = []
            for d in added:
                L += ["", f"### {d['id']} {d['name']}", f"- measured: {d['looks_like']}, median {d['duration_s']} s, {d['per_min']}/min, "
                      f"in {d['videos']} videos ({d['source']}) - reference `ref/{d['id']}.jpg`, template `pack/{d['template']}`",
                      "- looks: TODO", "- motion: TODO (strip: entrance, hold, exit)", "- trigger: TODO"]
            sm.write_text(sm.read_text(encoding="utf-8").rstrip() + "\n" + "\n".join(L) + "\n", encoding="utf-8")
    write_theme(out, st)
    print(f"pack sync: {len(added)} device(s) added ({', '.join(d['id'] for d in added) or 'none'}); "
          f"{len(st['devices'])} in style.json. camera.json / sfx_map.json / type_roles updated where new labels appeared.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("reap")
    i.add_argument("--out", required=True)
    i.add_argument("--name")
    i.add_argument("--style-dir", help="channel_style.py output to read (default REAP_DIR/style)")
    s = sub.add_parser("sheet")
    s.add_argument("style")
    s.add_argument("--frames", required=True)
    y = sub.add_parser("sync")
    y.add_argument("style")
    y.add_argument("--reap", required=True)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    {"init": init, "sheet": sheet, "sync": sync}[a.cmd](a)


if __name__ == "__main__":
    main()
