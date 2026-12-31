"""origin_check.py - rule R20: real things rather than filler or invented pictures, effects that come from the reference.

    origin_check.py check JOB [--pack DIR]     (JOB = the folder with build/ and project/)
    origin_check.py sheet JOB [--stills DIR]   every scene with its id -> review/real_sheet_1.jpg ...: a reviewer names what is made up (REAL.md)

What stops a render: placeholder text copied over the frame ("www." 46 times); a picture that no line of ASSETS.md or mat/*.md accounts for; a drawing of
many shapes that ASSETS.md does not call a map, a chart, or something the channel draws itself. Everything else is a hint to look at:
a scene that is clean stays as it is. A block that is wrong is lifted in review/DISMISSED.md: `- filler S03: why`, `- source S03: why`.
A scene of build/SCENES.md may say where it comes from, which makes the hints sharper:

    - From: VIDEO@9:32 | C67 | what is kept of that moment        (a pack device, or `custom`)
    - Repeats: www. x5                                            (the reference repeats that thing that many times)
"""
import argparse, html, re, sys
from collections import Counter
from pathlib import Path

MOMENT = r"([\w-]{4,})@(\d+(?::\d+){0,2}(?:\.\d+)?)"
FILLER = re.compile(r"^(www\.?|(?:www\.)?example\.com|lorem ipsum.*|placeholder|your (?:text|logo|name).*|logo|image|icon|text here|label|title|brand|company|website|xxx+)$", re.I)
MAX_SAME = 3
DRAWN = 14                 # shapes of one inline <svg>: under it an arrow, a frame or an icon; over it a picture somebody drew
SHAPE = re.compile(r"<(?:path|polygon|polyline|circle|ellipse|rect)\b(?![^>]*\bpathLength=)", re.I)   # a stroke that a pen draws in time (handwriting, a line, an arrow) is no shape


def secs(t):
    v = 0.0
    for p in str(t).split(":"):
        v = v * 60 + float(p)
    return v


def read(p):
    return Path(p).read_text(encoding="utf-8", errors="replace") if Path(p).exists() else ""


def scenes(md):
    """SCENES.md -> [(id, {field: text})]; a field is a `- Name: text` or `- **Name**: text` line"""
    out = []
    for m in re.finditer(r"^###\s+([\w-]+)[^\n]*\n(.*?)(?=^##|\Z)", md, re.M | re.S):
        out.append((m.group(1), {k.lower(): v.strip() for k, v in re.findall(r"^\s*-\s*\**(From|Repeats)\**\s*:\**\s*(.+)$", m.group(2), re.M | re.I)}))
    return out


def pack_moments(pack):
    """[(device id, video, second)] from the pack's README rows and its device files"""
    got = set()
    if not pack or not Path(pack).exists():
        return []
    for f in [*Path(pack).glob("*.md"), *Path(pack).rglob("*.py"), Path(pack).parent / "style.json"]:
        t = read(f)
        for line in t.splitlines():
            d = re.match(r"^\|\s*([A-Z]\d{2,3})\s*\|", line)
            if d:
                got |= {(d.group(1), v, secs(s)) for v, s in re.findall(MOMENT, line)}
        for d, body in re.findall(r"""\bid['"]?\s*[=:]\s*['"]([A-Z]\d{2,3})['"](.{0,700}?)(?=\bid['"]?\s*[=:]|\Z)""", t, re.S):
            got |= {(d, v, secs(s)) for v, s in re.findall(r"""ref['"]?\s*[=:]\s*['"]""" + MOMENT, body)}
    return sorted(got)


def on_screen(page):
    """what one composition shows: labels (leaf texts) and pictures, each with its count"""
    t = re.sub(r"<(script|style)\b.*?</\1>", "", page, flags=re.S | re.I)
    labels = Counter()
    for x in re.findall(r">([^<>]+)<", t):
        x = " ".join(html.unescape(x).split())
        if len(x) >= 3 and re.search(r"[A-Za-z]{2}", x):
            labels[x] += 1
    pics = Counter(re.findall(r"""(?:src=|url\()\s*['"]?(?:\.?/)?assets/([^'")\s]+\.(?:png|jpe?g|svg|webp|gif|mp4|webm|mov))""", t, re.I))
    pics.update(set(re.findall(r"assets/([\w.\-]+\.(?:png|jpe?g|svg|webp|mp4|webm))", page)) - set(pics))
    return labels, pics


def find_pack(job):
    """the kit of this film: the one RUN.json names, else in the film's folder, else in a folder beside it (../kit, ../<slug>-pack, any other with style/pack)"""
    import json
    j = Path(job).resolve()
    try:
        named = [(j / json.loads(read(j / "RUN.json"))["paths"]["style"]).resolve() / "pack"]
    except (ValueError, KeyError, TypeError):
        named = []
    beside = sorted((q for q in j.parent.iterdir() if q != j and (q / "style" / "pack").is_dir()), key=lambda q: (q.name != "kit", not q.name.endswith("-pack"), q.name)) if j.parent.is_dir() else []
    return next((p for p in (*named, j / "style" / "pack", *(q / "style" / "pack" for q in beside)) if p.is_dir()), None)


def check(job, pack=None):
    """[(scene, rule, blocks?, what to look at)]"""
    job = Path(job); out = []; known = pack_moments(pack or find_pack(job)); plan = dict(scenes(read(job / "build" / "SCENES.md")))
    waved = set(re.findall(r"^\s*-\s*filler\s+([\w-]+)\s*:\s*\S", read(job / "review" / "DISMISSED.md"), re.M | re.I))
    for page in sorted((job / "project" / "compositions").glob("*.html")):
        sid = page.stem; F = plan.get(sid, {}); labels, pics = on_screen(read(page))
        allowed = {a.strip().lower(): int(n) for a, n in re.findall(r"([^,;|]+?)\s*x\s*(\d+)", F.get("repeats", ""))}
        for x, n in labels.items():
            if FILLER.match(x) and n > allowed.get(x.lower(), MAX_SAME) and sid not in waved:
                out.append((sid, "filler", True, f"'{x}' is on screen {n} times: use real names or logos, or as few as the reference shows"))
        for x, n in pics.items():
            if n > max(8, allowed.get(x.lower(), 0)):
                out.append((sid, "copies", False, f"{x} is used {n} times: on purpose?"))
        m = re.search(MOMENT, F.get("from", ""))
        if m and re.search(r"\|\s*custom", F["from"], re.I):
            near = [d for d, v, t in known if v == m.group(1) and abs(t - secs(m.group(2))) <= 4]
            if near:
                out.append((sid, "pack-has-it", False, f"{', '.join(near)} already rebuilds that moment: compare, the pack's version may have parts yours has lost"))
        if not pics:
            out.append((sid, "only-drawn", False, "no real logo, page or clip in it. Fine when it is clean; would the real thing be better?"))
    return out + sources(job, pack)


def shot(s):
    """S07, s007 and s007b are lines of one scene"""
    m = re.match(r"([a-z]*)0*(\d+)[a-z]?$", s.strip().lower())
    return m[1] + m[2] if m else s.strip().lower()


def records(job, globs=("mat/*.md",)):
    """what the film says about its sources: ASSETS.md and the lists its makers write in mat/. One rule for the camera that films ahead and for the finished file"""
    return "\n".join(read(f) for f in [Path(job) / "ASSETS.md", *sorted({x for g in globs for x in Path(job).glob(g)})])


def sources(job, pack=None):
    """[(scene, rule, True, why)]: pictures nobody accounts for. Two kinds of lines count: `- a05: real | address | what` (real, capture, photo, alt, drawn) for the scene, and a line
    that names the file and an address, as clips_cut.md and photos.md have it. The kit's own files (grounds, textures, fonts) need no line"""
    job, out, L, text = Path(job), [], {}, records(job)
    named = {n.lower() for l in text.splitlines() if re.search(r"https?://|web\.archive\.org", l) for n in re.findall(r"[\w.-]+\.(?:png|jpe?g|webp|svg|mp4|webm|mov)\b", re.sub(r"https?://\S+", " ", l), re.I)}
    for ids, kind, rest in re.findall(r"^\s*[-*]\s*([^:|]+):\s*([A-Za-z-]+)\s*\|(.*)$", text, re.M):
        for i in re.split(r"[,+ ]+", ids.strip()):
            L.setdefault(shot(i), []).append((kind.lower(), rest))
    if not L and not named:                    # no manifest at all: the sourcing step says so
        return out
    pk = pack or find_pack(job)
    kit = {f.name for f in Path(pk, "assets").glob("*") if f.is_file()} if pk else set()
    ok = set(re.findall(r"^\s*-\s*source\s+([\w-]+)\s*:\s*\S", read(job / "review" / "DISMISSED.md"), re.M | re.I))
    for page in sorted((job / "project" / "compositions").glob("*.html")):
        t, sid = read(page), page.stem
        if sid in ok:
            continue
        mine = L.get(shot(sid), [])
        own = sorted({Path(x).name for x in re.findall(r"assets/([\w./-]+\.(?:png|jpe?g|webp|svg|mp4|webm|mov))", t, re.I)} - kit)
        if own and not any(k in ("real", "capture", "photo", "alt", "drawn") for k, _ in mine) and (own := [x for x in own if x.lower() not in named]):
            out.append((sid, "no-source", True, f"{', '.join(own[:4])}: no line in ASSETS.md or mat/*.md says where it comes from. Real with its page (`- {sid}: real | ADDRESS | what is seen`), or another shot"))
        n = max([len(SHAPE.findall(s)) for s in re.findall(r"<svg\b.*?</svg>", t, re.S | re.I)] or [0])
        if n >= DRAWN and not any(k in ("drawn", "procedural") for k, _ in mine):
            out.append((sid, "drawn", True, f"a drawing of {n} shapes: the real thing (photo, logo file, page), or a line in ASSETS.md when it is a map, a chart or arrows"))
    return out


def sheet(job, stills):
    """six scenes on a sheet, with their ids, at 62 % of each scene"""
    import json
    from PIL import Image, ImageDraw
    import kit_check
    job, S, n = Path(job), [], 0
    import film_rate
    rate = film_rate.of(job / "project")
    for f in (job / "project" / "build" / "shots").glob("*.json"):
        r = json.loads(read(f))
        p = kit_check.still_of(stills, (r["start_f"] + .62 * (r["end_f"] - r["start_f"])) / rate)
        if p:
            S.append((r["start_f"], r["id"], p[1]))
    S.sort()
    rv = job / "review"; rv.mkdir(exist_ok=True)
    for k in range(0, len(S), 6):
        im = Image.new("RGB", (2430, 980), "#777"); d = ImageDraw.Draw(im); n += 1
        for i, (_, sid, p) in enumerate(S[k:k + 6]):
            x, y = 10 + i % 3 * 810, 10 + i // 3 * 490
            im.paste(Image.open(p).convert("RGB").resize((800, 450)), (x, y)); d.text((x + 4, y + 452), sid, fill="#fff", font_size=26)
        im.save(rv / f"real_sheet_{n}.jpg", quality=88)
    print(f"{len(S)} scenes on {n} sheets in {rv}. Ask somebody who built nothing: \"Is anything here made up: a drawn object, a logo set in type, a page, post, "
          "letter or screen that nobody published, a picture that looks generated?\" One line for each scene in REAL.md: `- S07: invented | the invoice`, "
          "or `- none | N scenes looked at`.")


def seen(rv, project):
    """what the reviewer called made up -> what is still to change"""
    t = read(Path(rv) / "REAL.md")
    if not t.strip():
        return [f"{Path(rv) / 'REAL.md'} missing: nobody has looked for invented pictures (origin_check.py sheet)"]
    ok = set(re.findall(r"^\s*-\s*source\s+([\w-]+)\s*:\s*\S", read(Path(rv) / "DISMISSED.md"), re.M | re.I))
    return [f"{s}: invented: {w.strip()}. Put the real one, or change what the shot shows" for s, w in re.findall(r"^\s*-\s*([\w-]+)\s*:\s*invented\s*\|?(.*)$", t, re.M | re.I) if s not in ok]


def require(project):
    """called by the render scripts"""
    bad = [r for r in check(Path(project).resolve().parent) if r[2]]
    if bad:
        print(table(bad)); sys.exit("RENDER REFUSED: filler or a picture without a source (rule R20). Fix it, or `- filler SCENE: why` / `- source SCENE: why` in review/DISMISSED.md.")


def table(rows):
    return "\n".join(f"  {'BLOCK' if b else 'look ':<6}{s:<5} {r:<12} {w}" for s, r, b, w in sorted(rows, key=lambda q: not q[2]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "sheet"]); ap.add_argument("job"); ap.add_argument("--pack"); ap.add_argument("--stills"); a = ap.parse_args()
    if a.cmd == "sheet":
        return sheet(a.job, a.stills or Path(a.job) / "project" / "stills")
    rows = check(a.job, a.pack); print(table(rows) or "R20: nothing to look at"); sys.exit(1 if any(r[2] for r in rows) else 0)


if __name__ == "__main__":
    main()
