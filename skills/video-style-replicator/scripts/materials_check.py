#!/usr/bin/env python3
"""materials_check.py - is the film made of the same things as the channel? (rule R21)

    python materials_check.py DNA.md SCENES.md [--built film/scenes]

DNA.md has a section "## Materials", one line per material with its measured share of the time:
    - footage: 40 %        - pages: 20 %        - people: 15 %        - sentence: 10 %        - place: 15 %        - 3d: none
SCENES.md gives each scene its materials and seconds, in a table cell or on a line of its own: "footage 9, pages 4".
Stops (exit 1) when the plan uses a material the channel does not have, has too little footage or too many built places.
--built also reads the scene files: no Three.js, WebGL or Blender when the DNA says "3d: none"."""
import re, sys
from pathlib import Path

def shares(dna):
    part = re.search(r"^## Materials\s*$(.*?)(?=^## |\Z)", dna, re.M | re.S)
    if not part: sys.exit('DNA.md has no "## Materials" section: measure it on the reference first (step 1, section 2)')
    out = {}
    for name, value in re.findall(r"^\s*-\s*([a-z0-9]+)\s*:\s*([^\n(]+)", part[1], re.M | re.I):
        n = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", value)]; out[name.lower()] = sum(n) / len(n) if n else 0.0
    return out

def scenes(text, names):
    out = {}
    for block in re.split(r"(?m)^(?=\|\s*S\d|###\s*S\d)", text):
        sid = re.match(r"[|#\s]*(S\d+\w*)", block)
        if not sid: continue
        best = []
        for cell in re.split(r"[|\n]", block):
            m = re.findall(r"\b([a-z0-9]+)\s+(\d+(?:\.\d+)?)\s*s?\b(?=\s*(?:,|$))", cell.strip().lower())
            if m and all(a in names or a == '3d' for a, _ in m) and len(m) > len(best): best = m
        out[sid[1]] = {a: sum(float(v) for b, v in best if b == a) for a, _ in best}
    return out

def sources_twice(folder):
    """rule R24: a clip or a photo cut for two scenes (a note, not a stop)"""
    use = {}
    for f in sorted(folder.glob('S*.py')) + sorted(folder.glob('S*.html')):
        for n in set(re.findall(r"[\w-]+\.(?:mp4|webm|mov|jpe?g)", f.read_text(encoding='utf-8', errors='ignore'))):
            if not re.match(r's\d', n, re.I): use.setdefault(n, []).append(f.stem)
    return {n: s for n, s in use.items() if len(s) > 1}

def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    if len(a) < 2: sys.exit(__doc__)
    dna = shares(Path(a[0]).read_text(encoding='utf-8')); plan = scenes(Path(a[1]).read_text(encoding='utf-8'), dna); bad = []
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
    if p('footage') < .75 * dna.get('footage', 0): bad.append(f"footage {p('footage'):.0f} %, the channel has {dna['footage']:.0f} %: give plain scenes back to real pictures")
    if dna.get('place') and p('place') > dna['place'] + 5: bad.append(f"built places {p('place'):.0f} %, the channel has {dna['place']:.0f} %")
    ids = list(plan)
    for x, y in zip(ids, ids[1:]):
        if set(plan[x]) == set(plan[y]) == {'place'}: bad.append(f"{x} and {y}: two built places in a row")
    if '--built' in sys.argv and not dna.get('3d'):
        for f in sorted(Path(sys.argv[sys.argv.index('--built') + 1]).glob('*.*')):
            if f.suffix in ('.py', '.html', '.js') and re.search(r"three(\.module|\.min)?\.js|\bTHREE\.[A-Z]|WebGLRenderer|\bbpy\b|blender", f.read_text(encoding='utf-8', errors='ignore')): bad.append(f"{f.name}: built with a 3D engine, the channel has no 3D")
    if '--built' in sys.argv:
        for n, s in sources_twice(Path(sys.argv[sys.argv.index('--built') + 1])).items(): print(f'note: {n} is used in {", ".join(s)} (one source, one place; a texture or a ground may come back)')
    print('\n'.join('STOP ' + b for b in bad) or 'OK: the film is made of what the channel is made of'); return bool(bad)

if __name__ == '__main__': sys.exit(main())
