"""origin_check.py - rule R20: real things rather than filler, effects that come from the reference.

    origin_check.py check JOB [--pack DIR]     (JOB = the folder with build/ and project/)

Only one thing stops a render: placeholder text copied over the frame ("www." 46 times). Everything else is a hint to look at:
a scene that is clean stays as it is. A block that is wrong is lifted in review/DISMISSED.md: `- filler S03: why`.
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
    j = Path(job)
    for p in (j / "style" / "pack", *(q / "style" / "pack" for q in j.parent.glob("*-pack"))):
        if p.exists():
            return p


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
    return out


def require(project):
    """called by the render scripts: only filler stops them"""
    bad = [r for r in check(Path(project).resolve().parent) if r[2]]
    if bad:
        print(table(bad)); sys.exit("RENDER REFUSED: placeholder text fills the frame (rule R20). Fix it, or `- filler SCENE: why` in review/DISMISSED.md.")


def table(rows):
    return "\n".join(f"  {'BLOCK' if b else 'look ':<6}{s:<5} {r:<12} {w}" for s, r, b, w in sorted(rows, key=lambda q: not q[2]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check"]); ap.add_argument("job"); ap.add_argument("--pack"); a = ap.parse_args()
    rows = check(a.job, a.pack); print(table(rows) or "R20: nothing to look at"); sys.exit(1 if any(r[2] for r in rows) else 0)


if __name__ == "__main__":
    main()
