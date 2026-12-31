#!/usr/bin/env python3
"""materials_check.py - is the film made of the same things as the channel? (rules R21 and R37)

    python materials_check.py DNA.md SCENES.md [--built film/scenes]
    python materials_check.py sheet reap/full/*.mp4 ; ... count reap/what.txt     the shares of a new channel, counted on 120 numbered pictures (lib/what_of.py)

DNA.md has a section "## Materials", one line per material with its measured share of the time (`- 3d: 90 %` = the channel is made in 3D, or its drawn people stand in places built in 3D: only then may the film have any):
    - footage: 40 %        - pages: 20 %        - people: 15 %        - sentence: 10 %        - place: 15 %        - white stage with cut-outs: 12 %        - 3d: none
SCENES.md gives each scene its materials and seconds, in a table cell or on a line of its own: "footage 9, pages 4". Ids as the plan has them: a01, S01, s014 (`### S01 a01 ...` is a01).
Stops (exit 1) when the plan uses a material the channel does not have, has too little footage or too many built places; when a main material (15 % or more) gets less than 0.6 of its share, a made one more
than 1.6 times its share and 8 points more, or one kind of flat thing (slips, pages, phones) comes again and again (lib/real_pictures.py: the same judgement as `shotbook.py plan`). With plan.json beside SCENES.md: a scene somebody
makes (graphics, a new effect, a device the kit does not know) is never footage because an automatic SCENES.md says so; it says its material itself, "materials": "photos" in the plan.
--built counts what the finished pages show, not what the first SCENES.md guessed from the devices: footage is the time in which a clip
plays, full frame or in a frame, also with a sentence or a name on it, as DNA.md counts it; a clip or a photo on a page or behind one belongs to the page; a scene called footage or photos whose page holds neither stops. It also reads the scene files: no Three.js, WebGL or Blender when the DNA says "3d: none". In a film folder (build/timeline.json, mat/) it counts SOURCES, not
files: two clips cut from one video are one source. Named are the same seconds in two scenes, a source in more than two scenes, and one that comes back in less than two
minutes. A return on purpose, with another moment and another framing, has "again": "why" in the plan. These are notes, they never stop."""
import re, sys
from pathlib import Path
sys.path[:0] = [p for p in [str(Path(__file__).resolve().parent / 'lib')] if p not in sys.path]
import real_pictures as rp
AUTO = '# Scenes of the film, made by `film.py tables`'                          # the head of a SCENES.md nobody has written by hand

def shares(dna):
    part = re.search(r"^## Materials\b[^\n]*$(.*?)(?=^## |\Z)", dna, re.M | re.S)
    if not part: sys.exit('DNA.md has no "## Materials" section: measure it on the reference first (step 1, section 2)')
    out = {}
    for name, value in re.findall(r"^[ \t]*-[ \t]*\**([a-z0-9][^:\n(*]*?)\**[ \t]*(?:\([^)\n]*\))?[ \t]*:\**[ \t]*([^\n(]+)", part[1], re.M | re.I):
        if name.lower() == 'engine' or ' ' in name and '%' not in value: continue      # the tool of a channel made in code, no material (scripts/lib/engines.py); a sentence with a colon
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
            if not (m and all(a in names or a == '3d' for a, _ in m)):            # names of several words: "white stage 2, photos 1"
                m = [(rp.find(w, dict.fromkeys(names)), n) for w, n in (re.match(r"^(.+?)\s+(\d+(?:\.\d+)?)\s*s?$", x.strip()).groups() if re.match(r"^(.+?)\s+(\d+(?:\.\d+)?)\s*s?$", x.strip()) else ('', 0)
                                                               for x in re.sub(r"^\W*materials\W*:\W*", "", cell.strip().lower()).split(','))]
            if m and all(a in names or a == '3d' for a, _ in m) and len(m) > len(best): best = m
        out[sid[1]] = {a: sum(float(v) for b, v in best if b == a) for a, _ in best}
    return out

def film_of(folder):
    """(the film as drafts.py of the film starter wants it, drafts) for a folder with build/timeline.json and mat/ above it, else None"""
    folder = Path(folder).resolve(); job = next((p for p in (folder, *folder.parents) if (p / 'build' / 'timeline.json').exists() and (p / 'mat').is_dir()), None)
    if not job: return None
    import json; from types import SimpleNamespace as N
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'assets' / 'film_starter')); import drafts
    line = json.loads((job / 'build' / 'timeline.json').read_text(encoding='utf-8')); T, fps = {x['id']: x for x in line['shots']}, float(line.get('fps') or 30)
    paths = json.loads((job / 'RUN.json').read_text(encoding='utf-8')).get('paths', {}) if (job / 'RUN.json').exists() else {}; project = paths.get('project', 'project')
    return N(FILM=job, T=T, _paths={'project': project}, ASSETS=job / project / 'assets', FPS=fps, F=lambda i: (round(T[i]['start'] * fps), round(T[i]['end'] * fps))), drafts

def beside(scenes_md, dna_md, dna, text):
    """({id: what the plan beside SCENES.md says of a scene (real_pictures.scenes)}, {id: what replaces the guess of an automatic SCENES.md})"""
    f = Path(scenes_md).with_name('plan.json')
    if not f.exists(): return {}, {}
    import json, shotbook
    style = Path(dna_md).with_name('style.json'); dev = {d['id']: d for d in json.loads(style.read_text(encoding='utf-8')).get('devices') or []} if style.exists() else {}
    S = {s['id']: s for s in rp.scenes(shotbook.plan_rows(f, f.with_name('timeline.json'))[0], dev, dna)}
    return S, {i: s['mat'] or {} for i, s in S.items() if not s['lost']} if text.startswith(AUTO) else {}

def as_built(plan, folder, names, lost=None):
    """{scene: {material: seconds}} of the finished pages. Footage is read from the page; the rest of a scene keeps what SCENES.md says, or is told by its files. lost: gets the ids that are called footage or photos
    and hold neither"""
    got = film_of(folder)
    if not got or not names.get('footage'): return plan
    film, drafts = got; out = {}
    for i, was in plan.items():
        page = film.FILM / film._paths['project'] / 'compositions' / f'{i}.html'
        if i not in film.T or not page.exists(): out[i] = was; continue
        text = page.read_text(encoding='utf-8', errors='replace'); d = (film.F(i)[1] - film.F(i)[0]) / 30; P = drafts.Films(); P.feed(text)
        clips = [(x['at'], x['at'] + (x['dur'] or d)) for x in P.out]; n = max(1, round(d * 10)); whole = not was.get('pages') or bool(was.get('footage'))
        foot = whole * d * sum(any(a <= (k + .5) * d / n < b for a, b in clips) for k in range(n)) / n
        still = rp.real({'type': 'photo'}, {}, names); pic = r'assets/(?!page_)[\w.\-]+\.(?:jpe?g|png|webp)'
        rest = {k: v for k, v in was.items() if k != 'footage' and v}; kind = next((k for k, w in (('pages', r'assets/page_'), (still, pic), ('sentence', '')) if names.get(k) and re.search(w, text)), None)
        if foot < .1 and was and all(rp.kind(k) == 'footage' for k in was) and not re.search(pic, text) and kind != 'pages':
            if lost is not None: lost.append(i)
        # a kit without photos calls a cut-out footage too: it must not write over the seconds of the clip behind it
        rest = rest or ({kind: 1} if kind and kind != 'footage' else {}); all_ = sum(rest.values()); foot = d if not rest else foot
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
    if sys.argv[1:2] and sys.argv[1] in ('sheet', 'count'):
        import what_of
        return what_of.main(sys.argv[1:])
    a = [x for k, x in enumerate(sys.argv[1:]) if not x.startswith('--') and sys.argv[k] != '--built']
    if len(a) < 2: sys.exit(__doc__)
    dna = shares(Path(a[0]).read_text(encoding='utf-8')); text = Path(a[1]).read_text(encoding='utf-8'); plan = scenes(text, dna); bad, lost = [], []
    S, made = beside(a[1], a[0], dna, text)
    for i, m in made.items():                                    # a guess is no answer: "footage" of an automatic list is not believed for a scene somebody makes, unless the plan says it
        if i in plan and all(rp.kind(k) == 'footage' for k in plan[i]): plan[i] = m
    open_ = {i for i, v in plan.items() if not v and i in S}
    if '--built' in sys.argv:                                    # a scene that somebody makes stays what it says: a clip or a photo behind a slip or a page is no footage
        own = open_ | {i for i, v in plan.items() if v and i in S and S[i]['made'] and rp.kind(max(v, key=v.get)) not in ('footage', 'card')}
        seen = as_built({i: v for i, v in plan.items() if i not in own}, sys.argv[sys.argv.index('--built') + 1], dna, lost); plan = {i: v if i in own else seen[i] for i, v in plan.items()}
    empty = [k for k, v in plan.items() if not v and k not in open_]
    if empty or not plan: bad.append(f"no materials written for {', '.join(empty) or 'any scene'}")
    total = sum(sum(v.values()) for v in plan.values()) or 1; got = {}
    for v in plan.values():
        for k, x in v.items(): got[k] = got.get(k, 0) + x
    stop, look, table = rp.judge([{**(S.get(i) or dict(thing='', running=False, made=False, row={})), 'id': i, 'lost': [], 'secs': sum(v.values()) or (S[i]['secs'] if i in S else 0), 'mat': v or None} for i, v in plan.items() if i not in empty], dna)
    total += sum(S[i]['secs'] for i in open_)
    print('\n'.join(table))
    if lost: bad.append(f"called footage or photos, but the finished page holds neither a clip nor a picture: {', '.join(lost)}")
    for k, x in got.items():
        if not dna.get(k): bad.append(f"{k}: the channel never uses it. Scenes: {', '.join(s for s, v in plan.items() if k in v)}")
    p = lambda k: 100 * got.get(k, 0) / total
    off = [f"{k} {p(k):.0f} % (channel {v:.0f} %)" for k, v in dna.items() if v and abs(p(k) - v) >= 7 and not .6 * v <= p(k) <= 1.5 * v]
    off = [x for x in off if not any(x.split(' %')[0] in s for s in stop)]
    for x in look: print('look:', x)
    if off: print("look: far from the channel: " + ", ".join(off) + ". Give scenes of the first kind to the second while the plan is still free")
    bad += stop
    if p('footage') < .75 * dna.get('footage', 0) and not any(x.startswith('footage ') for x in stop): bad.append(f"footage {p('footage'):.0f} %, the channel has {dna['footage']:.0f} %: give plain scenes back to real pictures")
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
