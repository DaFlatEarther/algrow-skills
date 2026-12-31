#!/usr/bin/env python3
"""kit_check.py - rule R29: what the kit does not have is remixed from the kit, never drawn from nothing.

    kit_check.py sheet STYLE [--out DIR]                                  every effect of the kit in one look, to choose the parents
    kit_check.py brief STYLE OUT_DIR D04 D13 [D21] [--line "the words"]    before you draw: pictures, code, fonts, colours and moves of the parents
    kit_check.py check PROJECT --style STYLE [--stills DIR] [--out review] who is off the kit, and the blind sheets (without DIR: from the stills in PROJECT/audit, if there are any)
    kit_check.py judge PROJECT [--out review]                              after the reviewer: did anybody recognise the new ones

STYLE is the style folder (style.json, pack/, proof/). `check` looks at every scene, whatever it says it is:
  - a scene must name a real effect of the kit, say it is plain footage or a plain photo (`none`, or no name and the type footage or photo), say it
    is derived (device_source="derived" and two or three parents in derived_like), or name a new effect of the film that somebody has described
    (rule R36): `"new_effect": "N03 route app"` with its subject in build/plan.json, a line in pack/devices/NEW_EFFECTS.md, or the first lines of
    its own file in pack/devices. A name that nobody has described, and a made scene without a name, count as drawn from nothing: BLOCK;
  - a font or a strong colour that the kit does not have: BLOCK;
  - a still darker, brighter, more colourful, flatter or busier than every effect of the kit: `look`, with the numbers.
Then every derived scene goes on a sheet among real effects, without names (kit_blind_1.jpg ...). Somebody who built nothing says which
picture does not belong. The answers go in KITBLIND.md, `- sheet 1: 4 | why` or `- sheet 1: none`; `judge` opens the key."""
import argparse, json, random, re, subprocess, sys, tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
GENERIC = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "inherit", "initial", "unset", "emoji", "math"}
HEX, RGB = re.compile(r"#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b(?![\w-])"), re.compile(r"rgba?\(\s*(\d+)[ ,]+(\d+)[ ,]+(\d+)")
REAL = ("footage", "broll", "photo", "clip", "image")        # the types of a scene that shows a real picture as it is
PER, TOL = 6, 16.0                       # pictures on a blind sheet; how far (Lab) a colour may be from the nearest one of the kit


def read(p):
    return Path(p).read_text(encoding="utf-8", errors="replace") if Path(p).exists() else ""


def jload(p, default=None):
    try:
        return json.loads(read(p))
    except ValueError:
        return default


# ------------------------------------------------------------------ the kit
def devices(style):
    return {d["id"]: d for d in (jload(Path(style) / "style.json") or {}).get("devices") or [] if d.get("id")}


def code_of(style, d):
    """the file that draws an effect (devices/x.py) and its example page"""
    pk, out = Path(style) / "pack", []
    for f in (d.get("file"), f"devices/{d['id']}.py", f"devices/{d['id'].lower()}.py", f"devices/{d.get('name')}.py", d.get("template")):
        got = next((p for p in (pk / f).parent.glob("*") if p.name.lower() == Path(f).name.lower() and p.is_file()), None) if f else None      # its real name: d33.py is not D33.py on every computer
        if got and got not in out:
            out.append(got)
    return out


def picture(style, d, cache, at=.62):
    """one settled picture of the effect as we built it (else as the channel shows it); at = share of its length"""
    st, i = Path(style), d["id"]
    if (st / "pack" / "proof" / i).is_dir() and not (st / "proof" / i).is_dir():
        st = st / "pack"
    for f in [] if at != .62 else [st / "stills" / f"{i}.png", *sorted((st / "proof" / i).glob("ours*.png")), *sorted((st / "proof" / i).glob("ours*.jpg"))]:
        if f.is_file():
            return Image.open(f).convert("RGB")
    for v in [*(st / "proof" / i).glob("ours/clip.mp4"), *(st / "proof" / i).glob("ours*.mp4"), *(st / "proof" / i).glob("*.mp4")]:
        if "side" in v.name:
            continue
        o = Path(cache) / f"{i}_{at}.jpg"
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(v)], capture_output=True, text=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{float(r.stdout or 2) * at:.2f}", "-i", str(v), "-frames:v", "1", "-q:v", "2", str(o)], capture_output=True)
        if o.exists():
            return Image.open(o).convert("RGB")
    fr = sorted((st.parent / "reap" / "style" / "zoom" / i).glob("frame_*.jpg"))
    return Image.open(fr[len(fr) * 3 // 5]).convert("RGB") if fr else None


# ------------------------------------------------------------------ fonts and colours
def lab(c):
    v = np.asarray(c, float) / 255
    v = np.where(v > .04045, ((v + .055) / 1.055) ** 2.4, v / 12.92) @ np.array([[.4124, .2126, .0193], [.3576, .7152, .1192], [.1805, .0722, .9505]]) / [.9505, 1, 1.089]
    f = np.where(v > .008856, np.cbrt(v), 7.787 * v + 16 / 116)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def colours(text):
    out = {tuple(int(x) for x in m) for m in RGB.findall(text)}
    for h in HEX.findall(text):
        h = "".join(c * 2 for c in h[:3]) if len(h) < 6 else h
        out.add(tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)))
    return {c for c in out if max(c) < 256}


def strong(c):
    return np.hypot(*lab(c)[1:]) > 18     # greys, blacks and whites belong to every kit


def fonts(text):
    """families asked for by a page; var(--x) is looked up by the caller"""
    out = set()
    for m in re.findall(r"font-family\s*:\s*([^;}\"<]+|\"[^\"]+\"[^;}<]*)", text) + re.findall(r"\bfont\s*:\s*[^;}\"<]*?\d(?:px|em|rem|%|vh|vw)(?:/[\d.]+\w*)?\s+([^;}\"<]+)", text):
        for f in m.split(","):
            f = f.strip().strip("'\"&;").replace("&quot;", "").replace("!important", "").strip()
            if re.fullmatch(r"[A-Za-z][\w -]*", f) and f.lower() not in GENERIC and not f.lower().startswith("utf-"):
                out.add(f.lower())
    return out


def kit_tokens(style, D):
    st = Path(style)
    text = read(st / "pack" / "theme.css") + json.dumps({k: v for k, v in (jload(st / "style.json") or {}).items() if k != "devices"})
    code = "".join(read(f) for d in D.values() for f in code_of(style, d)) + "".join(read(f) for f in (st / "pack").glob("engine/*.py")) + \
           "".join(read(f) for f in (st / "pack" / "devices").glob("_*.py"))
    faces = {f.strip(" '\"").lower() for f in re.findall(r"@font-face\s*{[^}]*?font-family\s*:\s*([^;}]+)", text)}
    named = {str(v.get("family", "")).lower() for v in ((jload(st / "style.json") or {}).get("fonts") or {}).values() if isinstance(v, dict)}
    return faces | (named - {""}) | fonts(code), [lab(c) for c in colours(text + code) if strong(c)]


def off_tokens(doc, kit):
    """(fonts, colours) of a page that the kit does not have"""
    F, C = kit
    own = {f.strip(" '\"").lower() for f in re.findall(r"@font-face\s*{[^}]*?font-family\s*:\s*([^;}]+)", doc)}
    bad_f = sorted(f for f in fonts(doc) | own if f not in F)
    seen, bad_c = set(), []
    for c in sorted(colours(re.sub(r"data:[^\"')]+", "", doc))):
        if strong(c) and C and min(np.linalg.norm(lab(c) - k) for k in C) > TOL and tuple(v // 24 for v in c) not in seen:
            seen.add(tuple(v // 24 for v in c))
            bad_c.append("#%02x%02x%02x" % c)
    return bad_f, bad_c


# ------------------------------------------------------------------ the look of a still
WHAT = {"light": ("darker", "brighter"), "colour": ("less colourful", "more colourful"), "contrast": ("flatter", "harder"), "detail": ("emptier", "busier"),
        "edge light": ("darker at the edges", "brighter at the edges")}


def look(im):
    a = np.asarray(im.resize((320, 180)), float) / 255
    g = a @ [.2126, .7152, .0722]
    e = np.abs(np.diff(g, axis=0)).mean() + np.abs(np.diff(g, axis=1)).mean()
    b = np.concatenate([g[:22].ravel(), g[-22:].ravel(), g[:, :36].ravel(), g[:, -36:].ravel()])
    return {"light": g.mean(), "colour": (a.max(2) - a.min(2)).mean(), "contrast": np.percentile(g, 97) - np.percentile(g, 10), "detail": e * 10, "edge light": b.mean()}


def look_off(im, R):
    v, out = look(im), []
    for k, (lo, hi) in R.items():
        room = max(.03, .15 * (hi - lo))
        if v[k] < lo - room or v[k] > hi + room:
            out.append(f"{WHAT[k][int(v[k] > hi)]} than every effect of the kit ({k} {v[k]:.2f}, the kit goes from {lo:.2f} to {hi:.2f})")
    return out


# ------------------------------------------------------------------ sheet, brief
def sheet_all(a):
    D, cols = devices(a.style), 5
    out = Path(a.out or a.style); out.mkdir(parents=True, exist_ok=True)
    from concurrent.futures import ThreadPoolExecutor
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(4) as ex:
        ims = list(ex.map(lambda d: picture(a.style, d, tmp), D.values()))
    s = Image.new("RGB", (cols * 390 + 10, -(-len(D) // cols) * 250 + 10), "#222")
    p = ImageDraw.Draw(s)
    for k, (d, im) in enumerate(zip(D.values(), ims)):
        x, y = 10 + k % cols * 390, 10 + k // cols * 250
        if im:
            s.paste(im.resize((380, 214)), (x, y))
        p.text((x + 2, y + 216), f"{d['id']} {d.get('title') or d.get('name') or ''}"[:36], fill="#fff", font_size=20)
    s.save(out / "kit_sheet.jpg", quality=86)
    print(out / "kit_sheet.jpg")


def moves_of(style, d):
    """how an effect moves, in words: its part, or its paragraph in BREAKDOWN.md"""
    if d.get("motion"):
        return d["motion"]
    m = re.search(rf"^#+[^\n]*\b{re.escape(d['id'])}\b[^\n]*\n(.*?)(?=^#|\Z)", read(Path(style) / "BREAKDOWN.md"), re.M | re.S)
    return re.sub(r"\s+", " ", m[1]).strip()[:700] if m and m[1].strip() else "look at its clip"


def brief(a):
    D, out = devices(a.style), Path(a.out)
    bad = [i for i in a.parents if i not in D]
    if bad or len(a.parents) < 2:
        sys.exit(f"name two or three effects of the kit ({', '.join(bad) or 'only one given'}); there are: " +
                 ", ".join(f"{i} {d.get('title') or d.get('name')}" for i, d in D.items()))
    out.mkdir(parents=True, exist_ok=True)
    F, _ = kit_tokens(a.style, D)
    sj = jload(Path(a.style) / "style.json") or {}
    used = [c for c in dict.fromkeys("#%02x%02x%02x" % c for f in (code_of(a.style, D[a.parents[0]]) or [])[:1] + [f for i in a.parents[1:] for f in code_of(a.style, D[i])[:1]]
                                     for c in sorted(colours(read(f))) if strong(c))][:12]
    T = [f"# A new effect from {' + '.join(a.parents)}", "", f"The line: {a.line or '(write it here)'}", "",
         f"**{a.parents[0]} is the main parent**: copy its code and change it, never start from an empty page. It gives the ground, the light, the type, the depth and the",
         "finish. The others give one thing each: how the thing is shown, how it moves. Change only what the line needs: what is shown, how many, the order.",
         "- No font, colour, card shape or ease that is not in the kit. A new object (a table, a box) is made of a parent's material, never of a new one.",
         "- Most lines have two halves. Write down picture A and picture B, with the word that turns one into the other; both must be worth looking at.",
         "- As many things on the screen as the parents show, not fewer. Something moves all the time, as in the clips.",
         "- Real pictures only. No invented document, post, name or number: when the line needs one and there is none, choose another picture.",
         "- Not in a corner of the frame, not cropped by accident, no black silhouettes, no lights switched off for bad news.",
         "- Many large layers in 3D break the browser: draw a wall of things on one canvas or bake it. Baked files are reused by name: a new crop needs a new name.", "",
         "## The kit", f"- fonts: {', '.join(sorted(F)) or 'see theme.css'}", f"- palette: {json.dumps(sj.get('palette') or {}, ensure_ascii=False)}"
         + (f"; the strong colours these parents really draw with, they go first: {', '.join(used)}" if used else ""),
         f"- type: {json.dumps(sj.get('type_roles') or {}, ensure_ascii=False)[:1500]}", f"- DNA: read `{Path(a.style) / 'DNA.md'}`, Worlds, Finish and Never"]
    ims = []
    with tempfile.TemporaryDirectory() as tmp:
        for i in a.parents:
            d = D[i]
            three = [im for im in (picture(a.style, d, tmp, at) for at in (.25, .62, .9)) if im]
            if three:
                three[len(three) // 2].save(out / f"{i}.jpg", quality=92)
                ims.append([im.resize((800, 450)) for im in three])
            T += ["", f"## {i}: {d.get('title') or d.get('name')}", f"- shows: {d.get('what') or d.get('trigger')}", f"- moves: {moves_of(a.style, d)}",
                  f"- picture: `{out / (i + '.jpg')}`; the clip: `{next((p for p in (Path(a.style) / 'proof' / i).glob('ours/clip.mp4')), Path(a.style) / 'proof' / i)}`"] + [f"- code: `{f}`" for f in code_of(a.style, d)]
            for f in code_of(a.style, d)[:1]:
                T += ["", "```" + f.suffix[1:], read(f)[:24000], "```"]
    if ims:
        s = Image.new("RGB", (800 * 3, 450 * len(ims)))
        for r, row in enumerate(ims):
            for k, im in enumerate(row):
                s.paste(im, (800 * k, 450 * r))
        s.save(out / "parents.jpg", quality=90)
    eng = [f for f in sorted((Path(a.style) / "pack").glob("engine/*.py")) + sorted((Path(a.style) / "pack" / "devices").glob("_*.py")) if len(read(f)) > 400]
    if eng:
        T += ["", "## What the code calls", "Read the docstrings first: " + ", ".join(f"`{f}`" for f in eng)]
    (out / "BRIEF.md").write_text("\n".join(T) + "\n", encoding="utf-8")
    print(f"{out / 'BRIEF.md'}: look at {out / 'parents.jpg'}, then draw; in the shot: device_source=\"derived\", derived_beat=\"the line\", derived_like={a.parents}")


# ------------------------------------------------------------------ check
def scenes(pr):
    return sorted((jload(f) for f in (Path(pr) / "build" / "shots").glob("*.json")), key=lambda r: r["start_f"])


def described(style, pr):
    """{id: what it is}: the new effects of a film that somebody has described: in the film's plan, in the kit's list of new effects, or in the first lines of their own file"""
    out, dv = {}, Path(style) / "pack" / "devices"
    for f in dv.glob("*.py"):
        t = read(f)
        doc = re.match(r"\s*(?:#[^\n]*\n\s*)*\"\"\"(.*?)\"\"\"", t, re.S)
        for i in set(re.findall(r"""\bdevice\s*=\s*["']([A-Z]+\d+[a-z]?)["']""", t)) if doc and len(doc[1].split()) >= 8 else ():
            out[i] = " ".join(doc[1].split())[:200]
    for i, f, what in re.findall(r"^\|\s*([A-Z]+\d+[a-z]?)\s*\|\s*`?([\w./-]+)`?\s*\|(.*)\|\s*$", read(dv / "NEW_EFFECTS.md"), re.M):
        if (dv / f).is_file() and len(what.replace("|", " ").split()) >= 4:
            out[i] = what.split("|")[-1].strip()[:200]
    for f in (Path(pr) / "plan.json", Path(pr).resolve().parent / "build" / "plan.json"):
        d = jload(f, {}) or {}
        for r in (d.get("shots") or [] if isinstance(d, dict) else d):
            for i, name in re.findall(r"\b([A-Z]+\d+[a-z]?)\b([^+]*)", str(r.get("new_effect") or "")) if isinstance(r, dict) else ():
                if len(re.findall(r"[^\W\d_]{2,}", f"{name} {r.get('subject') or ''}")) >= 4:
                    out.setdefault(i, f"{name} {r.get('subject') or ''}".strip()[:200])
    return out


def marks_of(doc):
    """the names of a page's parts and functions, without their numbers"""
    return {re.sub(r"\d+$", "", x) for x in re.findall(r'data-part="([\w-]+)"', doc)} | set(re.findall(r"function\s+(\w+)\s*\(", doc))


def only_named(style, pr, rows):
    """[(row, [ids])]: scenes that name an effect of the kit while nothing of that effect is in their page: an own scene under its name. Its number would hide it from everybody"""
    K = {}
    for p in (Path(style) / "pack" / "compositions").glob("*.html"):
        K.setdefault(p.stem.split("_")[0].upper(), []).append(marks_of(read(p)))
    often, out = {}, []
    for L in K.values():
        for x in set().union(*L):
            often[x] = often.get(x, 0) + 1
    for r in rows:
        names = [x for x in re.findall(r"[A-Z]+\d+[a-z]?", str(r.get("reference_device") or "")) if x.upper() in K]
        t = marks_of(read(Path(pr) / "compositions" / f"{r['id']}.html")) if names else set()
        own = [[x for x in a if often[x] <= max(3, .12 * len(K))] for n in names for a in K[n.upper()]]
        own = [a for a in own if len(a) >= 3]
        if own and t and max(len(t & set(a)) / len(a) for a in own) < .35:
            out.append((r, names))
    return out


def still_of(stills, t):
    best = None
    for p in [*Path(stills).glob("*.png"), *Path(stills).glob("*.jpg")]:
        m = re.search(r"(\d+(?:\.\d+)?)s?$", p.stem.replace("_", "."))
        if m and (best is None or abs(float(m[1]) - t) < best[0]):
            best = abs(float(m[1]) - t), p
    return best


def check(a):
    pr, out, D = Path(a.project), Path(a.out), devices(a.style)
    out.mkdir(parents=True, exist_ok=True)
    if not D:
        sys.exit(f"no effect in {Path(a.style) / 'style.json'}")
    kit, rows, new, told = kit_tokens(a.style, D), [], [], described(a.style, pr)
    with tempfile.TemporaryDirectory() as tmp:
        P = {i: im for i, d in D.items() if (im := picture(a.style, d, tmp)) and d.get("kind") not in ("transition", "camera")}
    vals = [look(im) for im in P.values()]
    R = {k: (min(v[k] for v in vals), max(v[k] for v in vals)) for k in WHAT} if len(vals) >= 5 else {}
    for r in scenes(pr):
        sid, src = r["id"], r.get("device_source", "reference")
        names = [x for x in re.split(r"[+,/ ]+", str(r.get("reference_device") or "")) if x] or re.findall(r"^\W*([A-Z]+\d+[a-z]?)\b", str((r.get("meta") or {}).get("new_effect") or ""))
        doc = read(pr / "compositions" / f"{sid}.html")
        der = r.get("derived") or {}
        if src == "derived":
            like = [x for x in der.get("like") or [] if x in D]
            if len(like) < 2 or not der.get("beat"):
                rows.append((sid, "BLOCK", "derived without its line (derived_beat) and two or three effects of the kit (derived_like): start with `kit_check.py brief`"))
            new.append((r, like))
        elif names and names[0].lower() != "none" and not all(x in D or x in told for x in names):
            rows.append((sid, "BLOCK", f"`{'+'.join(x for x in names if x not in D and x not in told)}` is not an effect of the kit, and nobody has said what it is: this scene is drawn from nothing. Use an effect "
                                       "that fits, plain footage (`none`), remake it as derived from two or three of them, or describe the new one in its row of build/plan.json (\"new_effect\": \"N03 route app\", its subject beside it)"))
        elif not names and str((r.get("meta") or {}).get("type") or "").lower() not in REAL:
            rows.append((sid, "BLOCK", "`no name`: this scene is made and does not say with which effect, so it is drawn from nothing. Name the effect that fits, or the described new one, or `none` when it is a plain "
                                       "photo or plain footage"))
        elif (not names or names[0].lower() == "none") and not re.search(r"<(?:video|img|image|canvas)\b", doc):
            rows.append((sid, "BLOCK", "called plain footage, and there is no footage or photo in it: name the effect, or make it as derived"))
        bf, bc = off_tokens(doc, kit)
        if bf:
            rows.append((sid, "BLOCK", f"font outside the kit: {', '.join(bf)}"))
        if bc:
            rows.append((sid, "BLOCK" if src == "derived" else "look", f"colour outside the kit: {', '.join(bc[:6])} (a real logo or page may: say so in DISMISSED.md)"))
    for r, names in only_named(a.style, pr, [r for r in scenes(pr) if r["id"] not in {q["id"] for q, _ in new}]):
        new.append((r, [x for x in names if x in D]))
        rows.append((r["id"], "look", f"names {'+'.join(names)}, but nothing of it is in its page: an own scene. On which moment of the channel does it stand? It lies beside the channel on the sheet: as good?"))
    lifted = set(re.findall(r"^\s*-\s*kit\s+([\w-]+)\s*:\s*\S+\s+\S+\s+\S+", read(out / "DISMISSED.md"), re.M))
    rows = [(s, "look" if k == "BLOCK" and s in lifted and w.startswith("colour") else k, w) for s, k, w in rows]
    fps, sheet_items, took = a.fps, [], {}
    if new and not a.stills:                                                     # nobody gave stills: the ones the look at the empty pictures took, if there are any
        sys.path.insert(0, str(HERE / "lib"))
        took = full_stills(pr, {r["id"]: round(.62 * (r["end_f"] - r["start_f"]) / fps, 2) for r, _ in new})
    for r, like in new:
        t = (r["start_f"] + .62 * (r["end_f"] - r["start_f"])) / fps
        if not a.stills:
            if r["id"] in took:
                im = took[r["id"]]
                rows += [(r["id"], "look", w) for w in look_off(im, R)]
                sheet_items.append((r["id"], like, im))
            continue
        s = still_of(a.stills, t)
        if not s or not r["start_f"] / fps - .02 <= t + 0 <= r["end_f"] / fps + .02 or s[0] > (r["end_f"] - r["start_f"]) / fps * .4:
            rows.append((r["id"], "BLOCK", f"no still of it near {t:.2f} s in {a.stills}: snapshot that second"))
            continue
        im = Image.open(s[1]).convert("RGB")
        rows += [(r["id"], "look", w) for w in look_off(im, R)]
        sheet_items.append((r["id"], like, im))
    n = sheets(sheet_items, P, out, a.seed)
    block = [x for x in rows if x[1] == "BLOCK"]
    L = ["# Scenes against the kit (R29)", "", f"{len(scenes(pr))} scenes, {len(new)} new ones made from the kit, {len(block)} to fix.", ""] + [f"- {k} {s}: {w}" for s, k, w in rows]
    if n:
        L += ["", f"Blind sheets: {n} (kit_blind_*.jpg). Give them to a reviewer who built nothing, with only this question: \"Every picture should come from the same",
              "channel. Which one does not, and what gives it away? One number, or none.\" The answers go in KITBLIND.md, then `kit_check.py judge`."]
    (out / "KIT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[2:]))
    sys.exit(1 if block else 0)


def full_stills(project, at):
    """{scene: its picture at that second, whole size, without a word on it}: a small one, or one with a time in its corner, says at once which picture is ours"""
    import subprocess
    out = {}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        subprocess.run([sys.executable, "-X", "utf8", str(HERE / "look.py"), "stills", str(project), *(f"{i}@{t:g}" for i, t in at.items()), "--out", str(Path(tmp) / "all.jpg"), "--full", tmp, "--jpg"],
                       stdin=subprocess.DEVNULL, capture_output=True, creationflags=0x08000000 if sys.platform == "win32" else 0)
        for i, t in at.items():
            f = Path(tmp) / f"{i}_{t:g}.jpg"
            if f.exists():
                out[i] = Image.open(f).convert("RGB")
    return out


def sheets(items, P, out, seed):
    """each new scene among effects of the kit, its parents not beside it (they would give it away); one sheet has nothing new on it"""
    for f in out.glob("kit_blind_*.jpg"):
        f.unlink()
    if not items or len(P) < PER - 1:
        return 0
    rnd, key = random.Random(seed), {}
    todo = [(i, like, im) for i, like, im in items] + [(None, [], None)]
    looks = {i: look(im) for i, im in P.items()}                                  # measured once, not for every pair
    rnd.shuffle(todo)
    for n, (sid, like, im) in enumerate(todo, 1):
        near = look(im) if im is not None else looks[rnd.choice(sorted(P))]
        rest = sorted((i for i in P if i not in like), key=lambda i: sum(abs(looks[i][k] - near[k]) for k in WHAT))[:PER * 2]
        cells = [(i, P[i]) for i in rnd.sample(rest, min(len(rest), PER - (im is not None)))] + ([(sid, im)] if im is not None else [])
        rnd.shuffle(cells)
        W, H = 800, 450
        s = Image.new("RGB", (W * 3 + 40, (H + 10) * 2 + 10), "#777")
        d = ImageDraw.Draw(s)
        for k, (_, c) in enumerate(cells):
            x, y = 10 + k % 3 * (W + 10), 10 + k // 3 * (H + 10)
            s.paste(c.resize((W, H)), (x, y))
            d.rectangle([x, y, x + 54, y + 50], fill="#fff")
            d.text((x + 16, y + 6), str(k + 1), fill="#000", font_size=36)
        s.save(out / f"kit_blind_{n}.jpg", quality=88)
        key[str(n)] = {"scene": sid, "at": next((k + 1 for k, c in enumerate(cells) if c[0] == sid), None)}
    (out / ".kit_key.json").write_text(json.dumps(key), encoding="utf-8")
    return len(todo)


# ------------------------------------------------------------------ judge
def verdict(out):
    """-> (what is missing, scenes somebody recognised with the reason, scenes nobody did)"""
    out = Path(out)
    key, said = jload(out / ".kit_key.json") or {}, {}
    for m in re.finditer(r"^\s*-\s*sheet\s+(\d+)\s*:\s*(\d+|none)\b\s*\|?\s*(.*)$", read(out / "KITBLIND.md"), re.M | re.I):
        said[m[1]] = m[2].lower(), m[3].strip()
    miss = [f"KITBLIND.md: no answer for sheet {n}" for n in key if n not in said]
    known = {k["scene"]: said[n][1] for n, k in key.items() if n in said and k["scene"] and said[n][0] == str(k["at"])}
    return miss, known, [k["scene"] for n, k in key.items() if n in said and k["scene"] and k["scene"] not in known]


def judge(a):
    miss, known, fine = verdict(a.out)
    for m in miss:
        print(m)
    for s, why in known.items():
        print(f"- BLOCK {s}: the reviewer saw that it is not from the channel: {why or '(no reason given)'}. Change that, then one new sheet")
    if fine:
        print(f"nobody recognised: {', '.join(fine)}. Add them to style.json with \"device_source\": \"derived\" and their usage entry, so the next film has them")
    sys.exit(1 if miss or known else 0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("sheet"); p.add_argument("style"); p.add_argument("--out")
    p = sp.add_parser("brief"); p.add_argument("style"); p.add_argument("out"); p.add_argument("parents", nargs="+"); p.add_argument("--line")
    p = sp.add_parser("check"); p.add_argument("project"); p.add_argument("--style", required=True); p.add_argument("--stills"); p.add_argument("--out", default="review")
    p.add_argument("--fps", type=float, default=30); p.add_argument("--seed", type=int, default=7)
    p = sp.add_parser("judge"); p.add_argument("project"); p.add_argument("--out", default="review")
    a = ap.parse_args()
    {"sheet": sheet_all, "brief": brief, "check": check, "judge": judge}[a.cmd](a)
