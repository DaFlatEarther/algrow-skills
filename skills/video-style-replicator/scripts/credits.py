#!/usr/bin/env python3
"""credits.py - CREDITS.md written from what the film really shows and plays.

    credits.py FILM_DIR

Reads every page of project/compositions, finds the line of ASSETS.md or mat/*.md that says where each picture and clip comes from, adds the music and
sounds of the mix (audio-sources.json), and writes the block of CREDITS.md between <!-- credits:start --> and <!-- credits:end -->; lines outside of it
stay. A file cut, scaled or marked from another one (name_s750.png, name_2112_1188_50_50_100.jpg) is found by the first name; a line
`- new.png <- old.jpg` in a list says so for a new name. What has no address is named: it is asked for, never made up. Exit 1 while a file has none."""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "lib")]
FILE = re.compile(r"[\w.-]+\.(?:png|jpe?g|webp|svg|gif|mp4|webm|mov)\b", re.I)
URL = re.compile(r"https?://[^\s|]+")
A, B = "<!-- credits:start -->", "<!-- credits:end -->"
LIC = re.compile(r"(?i)\bCC0(?: 1\.0)?\b|\bCC[ -]BY(?:-SA|-NC|-ND)*(?: \d\.\d)?|public domain|all rights reserved|standard YouTube licen[cs]e")


def bases(name):
    """w3_razor_cut_s711.png -> itself, then without what the cutter and the marker add to a name"""
    stem, ext = name.rsplit(".", 1)
    out = [stem]
    for _ in range(4):
        s = re.sub(r"(?:_s\d+|(?:_\d+){5}|_far\d+_\d+|_red(?:_[0-9a-f]{6,})?|_heavy|_[0-9a-f]{8}|_marked)$", "", stem)
        if s == stem:
            break
        out.append(stem := s)
    return out


def table(job):
    """{file stem: line that carries its address}, {scene: [lines]}, {file stem: stem it was made from}"""
    import origin_check
    by, scene, made = {}, {}, {}
    for l in origin_check.records(job).splitlines():
        body = URL.sub(" ", l)
        names = [n.rsplit(".", 1)[0].lower() for n in FILE.findall(body)]
        m = re.search(r"([\w.-]+\.\w{3,4})\s*(?:<-|\|?\s*made from)\s*(?:[\w./]*/)?([\w.-]+\.\w{3,4})", l)
        if m:
            made.setdefault(m[1].rsplit(".", 1)[0].lower(), m[2].rsplit(".", 1)[0].lower())
        if not URL.search(l):
            continue
        m = re.match(r"\s*(?:[-*]\s*)?([A-Za-z][\w-]+)\s*(?::\s*capture\s*)?\|", l)          # a captured page: the name of the capture, or the page_NAME that `crops` writes
        if m and not FILE.match(m[1]):
            names += [m[1].lower(), "page_" + m[1].lower()]
        for n in names:
            by.setdefault(n, l)
        for i in re.findall(r"^\s*[-*]\s*([^:|]+):\s*[A-Za-z-]+\s*\|", l):
            for one in re.split(r"[,+ ]+", i.strip()):
                scene.setdefault(origin_check.shot(one), []).append(l)
    return by, scene, made


def look_up(name, by, made, seen=()):
    for s in bases(name):
        s = s.lower()
        if s in by:
            return by[s]
        if s in made and s not in seen:
            l = look_up(made[s] + ".x", by, made, (*seen, s))
            if l:
                return l
    s = name.rsplit(".", 1)[0].lower()
    near = max((k for k in by if len(k) > 6 and s.startswith(k + "_")), key=len, default="")        # page_plan_paper is a piece of page_plan
    return by.get(near, "")


def told(line):
    """what a line says about the thing: address, author, licence, words"""
    u = URL.search(line)[0].rstrip(").,;")
    cells = [c.strip(" -*") for c in line.split("|")]
    lic = next((m[0] for m in LIC.finditer(URL.sub(" ", line))), "")
    author = ""
    for k, c in enumerate(cells):
        if u in c and k + 2 < len(cells) and (LIC.search(cells[k + 2]) or "licence" in cells[k + 2]):
            author = cells[k + 1]
    rest = [URL.sub("", c) for c in cells if c and u not in c and c != author and not re.match(r"^[\w-]+(?:, ?[\w-]+)*: (?:real|capture|photo|alt|drawn)$", c) and not re.fullmatch(r"[\d.]+ s", c) and not LIC.fullmatch(c)]
    what = max((FILE.sub("", re.sub(r"\((?:project/)?assets/[^)]*\)", "", c)).strip(" ,()") for c in rest), key=len, default="")
    return u, author, lic or ("excerpt, as commentary" if re.search(r"youtu\.?be|vimeo", u) else ""), what[:110]


def kit_files(job):
    import origin_check
    pk = origin_check.find_pack(job)
    return {f.name for f in Path(pk, "assets").glob("*") if f.is_file()} if pk else set()


def collect(job):
    """({address: {scenes, author, licence, what}}, [(scene, file)] without an address)"""
    import origin_check
    job = Path(job)
    by, scene, made = table(job)
    own, out, none, same = kit_files(job), {}, [], {}
    for l in origin_check.records(job).splitlines():
        for u in URL.findall(l):
            same.setdefault(u.rstrip(").,;"), []).append(l)
    P = job / "project"                              # a drawn film has no compositions: its pictures are named in the code of its shots and places
    pages = sorted((P / "compositions").glob("*.html")) or [f for d in ("shots", "sets", "cast") for f in sorted((P / d).glob("*.js"))]
    for page in pages:
        named = r"assets/([\w./-]+\.(?:png|jpe?g|webp|svg|mp4|webm|mov))" if page.suffix == ".html" else r"""["'`]([\w./-]+\.(?:png|jpe?g|webp|mp4|webm|mov))["'`]"""
        files = sorted({Path(x).name for x in re.findall(named, page.read_text(encoding="utf-8", errors="replace"), re.I)} - own)
        lines = [look_up(f, by, made) for f in files]
        none += [(page.stem, f) for f, l in zip(files, lines) if not l]
        for l in dict.fromkeys([*filter(None, lines), *scene.get(origin_check.shot(page.stem), [])]):
            u, who, lic, what = told(l)
            r = out.setdefault(u, dict(scenes=[], author="", lic="", what=""))
            if page.stem not in r["scenes"]:
                r["scenes"].append(page.stem)
            r["author"], r["lic"] = r["author"] or who, r["lic"] if r["lic"] and not r["lic"].startswith("excerpt") else lic or r["lic"]
            r["what"] = max(r["what"], what, key=len)
    if pages and pages[0].suffix == ".js":           # a photo painted into the drawing has no file name in the code: every source with a licence is named
        for l in origin_check.records(job).splitlines():
            if URL.search(l) and LIC.search(l) and (u := told(l)[0]) not in out:
                _, who, lic, what = told(l)
                out[u] = dict(scenes=["film"], author=who, lic=lic, what=what)
    for u, r in out.items():                         # the licence and the author often stand in another list than the scene's line
        for l in same.get(u, []):
            _, who, lic, _ = told(l) if URL.search(l)[0].rstrip(").,;") == u else ("", "", "", "")
            r["author"] = r["author"] or who
            r["lic"] = lic if lic and (not r["lic"] or r["lic"].startswith("excerpt")) else r["lic"]
    return out, none


def sounds(job):
    for f in ("audio/audio-sources.json", "build/audio-sources.json"):
        if (Path(job) / f).is_file():
            return [x for x in json.loads((Path(job) / f).read_text(encoding="utf-8")) if x.get("role") != "voice"]
    return []


def main():
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        return print(__doc__) or 0
    job = Path(sys.argv[1])
    got, none = collect(job)
    cell = lambda x: str(x).replace("|", "/")
    L = [A, "## Pictures, clips and pages", "", "| scenes | what | author | licence | address |", "|---|---|---|---|---|"]
    L += [f"| {', '.join(r['scenes'])} | {cell(r['what'])} | {cell(r['author']) or 'see the page'} | {cell(r['lic']) or 'see the page'} | {u} |" for u, r in got.items()]
    S = sounds(job)
    if S:
        L += ["", "## Music and sounds", "", "| file | author, title | licence | address |", "|---|---|---|---|"]
        L += [f"| {x['file']} | {cell(x.get('credit', ''))} | {cell(x.get('license', ''))} | {cell(x.get('source', ''))} |" for x in S]
    if none:
        L += ["", "## Without an address"] + [f"- {s}: {f}" for s, f in none]
    L.append(B)
    f = job / "CREDITS.md"
    old = f.read_text(encoding="utf-8") if f.is_file() else "# Credits\n\n"
    new = "\n".join(L)
    f.write_text(old[:old.index(A)] + new + old[old.index(B) + len(B):] if A in old and B in old else old.rstrip() + "\n\n" + new + "\n", encoding="utf-8")
    print(f"{f}: {len(got)} addresses for the pictures, {len(S)} sounds and tracks")
    if none:
        files = {}
        for s, n in none:
            files.setdefault(n, []).append(s)
        print("without an address (a line `file | address | author | licence` in mat/photos.md, or `- new.png <- old.jpg`):\n  " + "\n  ".join(f"{n}  in {', '.join(s)}" for n, s in files.items()))
    return 1 if none else 0


if __name__ == "__main__":
    sys.exit(main())
