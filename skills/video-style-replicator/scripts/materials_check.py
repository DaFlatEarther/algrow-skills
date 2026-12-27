#!/usr/bin/env python3
"""materials_check.py - is the film made of the same things as the channel? (rule R21)

    python materials_check.py DNA.md SCENES.md [--built film/scenes]

DNA.md has a section "## Materials", one line per material with its measured share of the time (`- 3d: 90 %` = the channel is made in 3D, or its drawn people stand in places built in 3D: only then may the film have any):
    - footage: 40 %        - pages: 20 %        - people: 15 %        - sentence: 10 %        - place: 15 %        - 3d: none
SCENES.md gives each scene its materials and seconds, in a table cell or on a line of its own: "footage 9, pages 4". Ids as the plan has them: a01, S01, s014 (`### S01 a01 ...` is a01).
Stops (exit 1) when the plan uses a material the channel does not have, has too little footage or too many built places.
--built counts what the finished pages show, not what the first SCENES.md guessed from the devices: footage is the time in which a clip
plays, full frame or in a frame, also with a sentence or a name on it, as DNA.md counts it; a clip on a page or behind one belongs to the page. It also reads the scene files: no Three.js, WebGL or Blender when the DNA says "3d: none". In a film folder (build/timeline.json, mat/) it counts SOURCES, not
files: two clips cut from one video are one source. Named are the same seconds in two scenes, a source in more than two scenes, and one that comes back in less than two
minutes. A return on purpose, with another moment and another framing, has "again": "why" in the plan. These are notes, they never stop."""
import re, sys
from pathlib import Path

def shares(dna):
    part = re.search(r"^## Materials\s*$(.*?)(?=^## |\Z)", dna, re.M | re.S)
    if not part: sys.exit('DNA.md has no "## Materials" section: measure it on the reference first (step 1, section 2)')
    out = {}
    for name, value in re.findall(r"^\s*-\s*([a-z0-9]+)\s*:\s*([^\n(]+)", part[1], re.M | re.I):
        if name.lower() == 'engine': continue                    # the tool of a channel made in code, no material (scripts/lib/engines.py)
        name = {'code': 'drawn'}.get(name.lower(), name)
        n = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", value)]; out[name.lower()] = sum(n) / len(n) if n else 0.0
    return out

def scenes(text, names):
    out = {}
    ID = r"(?:[A-Za-z]{1,3}\d{1,3}\w*)"
    for block in re.split(rf"(?m)^(?=\|\s*{ID}\b|###\s*{ID}\b)", text):
        m = re.match(rf"[|#\s]*({ID})\b(?:[ \t]+({ID})\b)?", block) if block[:1] in "|#" else None
        if not m: continue
        sid = [None, m[2] or m[1]]
        best = []
        for cell in re.split(r"[|\n]", block):
            m = re.findall(r"\b([a-z0-9]+)\s+(\d+(?:\.\d+)?)\s*s?\b(?=\s*(?:,|$))", cell.strip().lower())
            if m and all(a in names or a == '3d' for a, _ in m) and len(m) > len(best): best = m
        out[sid[1]] = {a: sum(float(v) for b, v in best if b == a) for a, _ in best}
    return out

def film_of(folder):
    """(the film as drafts.py of the film starter wants it, drafts) for a folder with build/timeline.json and mat/ above it, else None"""
    folder = Path(folder).resolve(); job = next((p for p in (folder, *folder.parents) if (p / 'build' / 'timeline.json').exists() and (p / 'mat').is_dir()), None)
    if not job: return None
    import json; from types import SimpleNamespace as N
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'assets' / 'film_starter')); import drafts
    T = {x['id']: x for x in json.loads((job / 'build' / 'timeline.json').read_text(encoding='utf-8'))['shots']}
    paths = json.loads((job / 'RUN.json').read_text(encoding='utf-8')).get('paths', {}) if (job / 'RUN.json').exists() else {}; project = paths.get('project', 'project')
    return N(FILM=job, T=T, _paths={'project': project}, ASSETS=job / project / 'assets', F=lambda i: (round(T[i]['start'] * 30), round(T[i]['end'] * 30))), drafts

def as_built(plan, folder, names):
    """{scene: {material: seconds}} of the finished pages. Footage is read from the page; the rest of a scene keeps what SCENES.md says, or is told by its files"""
    got = film_of(folder)
    if not got or not names.get('footage'): return plan
    film, drafts = got; out = {}
    for i, was in plan.items():
        page = film.FILM / film._paths['project'] / 'compositions' / f'{i}.html'
        if i not in film.T or not page.exists(): out[i] = was; continue
        text = page.read_text(encoding='utf-8', errors='replace'); d = (film.F(i)[1] - film.F(i)[0]) / 30; P = drafts.Films(); P.feed(text)
        clips = [(x['at'], x['at'] + (x['dur'] or d)) for x in P.out]; n = max(1, round(d * 10)); whole = not was.get('pages') or bool(was.get('footage'))
        foot = whole * d * sum(any(a <= (k + .5) * d / n < b for a, b in clips) for k in range(n)) / n
        rest = {k: v for k, v in was.items() if k != 'footage' and v}; kind = next((k for k, w in (('pages', r'assets/page_'), ('people', r'assets/(ph|cut|av)_'), ('sentence', '')) if names.get(k) and re.search(w, text)), None)
        rest = rest or ({kind: 1} if kind else {}); all_ = sum(rest.values()); foot = d if not rest else foot
        out[i] = {'footage': foot, **{k: (d - foot) * v / all_ for k, v in rest.items()}}
    return out

def sources_twice(folder):
    """rule R24, notes. With the lists of a film: by the address of the video (drafts.py of the film starter has the rule, `film.py go` says the same to the writer). Without them: by file name"""
    if got := film_of(folder): film, drafts = got; return drafts.twice(film, set(film.T), drafts.material(film.FILM, film.ASSETS))
    folder = Path(folder).resolve()
    use = {}
    for f in sorted(folder.glob('*.py')) + sorted(folder.glob('*.html')):
        for n in set(re.findall(r"[\w-]+\.(?:mp4|webm|mov|jpe?g)", f.read_text(encoding='utf-8', errors='ignore'))):
            if not re.match(r's\d', n, re.I): use.setdefault(n, set()).add(f.stem)
    return [f"{n} is used in {', '.join(sorted(s))} (one source, one place; a texture or a ground may come back)" for n, s in use.items() if len(s) > 1]

def main():
    a = [x for k, x in enumerate(sys.argv[1:]) if not x.startswith('--') and sys.argv[k] != '--built']
    if len(a) < 2: sys.exit(__doc__)
    dna = shares(Path(a[0]).read_text(encoding='utf-8')); plan = scenes(Path(a[1]).read_text(encoding='utf-8'), dna); bad = []
    if '--built' in sys.argv: plan = as_built(plan, sys.argv[sys.argv.index('--built') + 1], dna)
    empty = [k for k, v in plan.items() if not v]
    if empty or not plan: bad.append(f"no materials written for {', '.join(empty) or 'any scene'}")
    total = sum(sum(v.values()) for v in plan.values()) or 1; got = {}
    for v in plan.values():
        for k, x in v.items(): got[k] = got.get(k, 0) + x
    print(f"{'material':10} channel  film   ({total:.0f} s in {len(plan)} scenes)")
    for k in sorted(set(dna) | set(got), key=lambda k: -dna.get(k, 0)): print(f"{k:10} {dna.get(k, 0):5.0f} % {100 * got.get(k, 0) / total:5.0f} %")
    for k, x in got.items():
        if not dna.get(k): bad.append(f"{k}: the channel never uses it. Scenes: {', '.join(s for s, v in plan.items() if k in v)}")
    p = lambda k: 100 * got.get(k, 0) / total
    off = [f"{k} {p(k):.0f} % (channel {v:.0f} %)" for k, v in dna.items() if v and abs(p(k) - v) >= 7 and not .6 * v <= p(k) <= 1.5 * v]
    if off: print("look: far from the channel: " + ", ".join(off) + ". Give scenes of the first kind to the second while the plan is still free")
    if p('footage') < .75 * dna.get('footage', 0): bad.append(f"footage {p('footage'):.0f} %, the channel has {dna['footage']:.0f} %: give plain scenes back to real pictures")
    if dna.get('place') and p('place') > dna['place'] + 5: bad.append(f"built places {p('place'):.0f} %, the channel has {dna['place']:.0f} %")
    ids = list(plan)
    for x, y in zip(ids, ids[1:]):
        if set(plan[x]) == set(plan[y]) == {'place'}: bad.append(f"{x} and {y}: two built places in a row")
    if '--built' in sys.argv and not dna.get('3d'):
        for f in sorted(Path(sys.argv[sys.argv.index('--built') + 1]).glob('*.*')):
            if f.suffix in ('.py', '.html', '.js') and re.search(r"three(\.module|\.min)?\.js|\bTHREE\.[A-Z]|WebGLRenderer|\bbpy\b|blender", f.read_text(encoding='utf-8', errors='ignore')): bad.append(f"{f.name}: built with a 3D engine, the channel has no 3D")
    if '--built' in sys.argv:
        for x in sources_twice(sys.argv[sys.argv.index('--built') + 1]): print('note:', x)
    print('\n'.join('STOP ' + b for b in bad) or 'OK: the film is made of what the channel is made of'); return bool(bad)

if __name__ == '__main__': sys.exit(main())
