"""more_effects.py - a kit remembers the films made with it, and it can grow: more effects of the channel, the finished ones left as they are.

    style/films.json     one line per finished film (run.py finish): date, title, length, effects used, effects made for that film; and the user's answers
    style/kept/DATE/     what an update could spoil, copied before it starts: the shared pages and code, and the files of every finished effect

After the second film with a kit, `run.py finish` and `status` tell the agent to ask the user once whether more effects are wanted. `run.py more` does the
rest: without an option it shows what there is, `--effects 10|all|ID ...` opens the kit for the next ones, `--no` keeps the answer, `--undo` gives up an
update that failed. The gates of the kit (lib/pack_gates.py) then ask for the new effects only; `guard()` holds the old ones and the shared code still, so
that a film started before the update builds as before."""
import ast
import datetime as dt
import json
import math
import os
import re
import shutil
from pathlib import Path

import pack_parts as PP

FILE, MUSIC, KEPT, ASK_AT = "films.json", "music.json", "kept", 2        # music.json: the user's answer about music (lib/music_answer.py)
CODE = re.compile(r"F(\d+):(.+)", re.I)                          # an effect made during film 2, for its shot d07: F2:d07
OF = re.compile(r"(?:demo_)?([a-z]{1,3}\d{1,3}[a-z]?)(?![a-z0-9])", re.I)
WAS = ("created", "began", "finished", "passed", "waits", "early", "effects", "with")


def now():
    return dt.datetime.now().isoformat(timespec="seconds")


def minutes(n, find=0):
    """an estimate, from the one measured pace: 40 effects took 67 minutes with 8 builders. 45 of them were building, 9 for each effect of a builder;
    opening, review and reel took about 15, looking through the channel about 10"""
    return 5 * math.ceil((15 + 9 * math.ceil(n / 8) + (10 if find else 0)) / 5)


# ----------------------------------------------------------------------------------------------------------- the films of a kit
def book(style):
    """a kit without the file starts at zero"""
    b = PP.jload(Path(style) / FILE)
    b = b if isinstance(b, dict) else {}
    return dict(b, films=[f for f in b.get("films") or [] if isinstance(f, dict)], answers=[x for x in b.get("answers") or [] if isinstance(x, dict)])


def write_book(style, b):
    """"" or why it could not be written: a kit that is read only never stops a film"""
    p = Path(style) / FILE
    if p.exists() and not isinstance(PP.jload(p), dict):
        return f"{p} is damaged and was left as it is"
    row = lambda q: "[" + ",".join("\n  " + json.dumps(x, ensure_ascii=False) for x in q) + ("\n ]" if q else "]")
    tmp = p.with_suffix(f".{os.getpid()}.tmp")
    try:
        tmp.write_text("{" + ",".join(f"\n {json.dumps(k)}: {row(v) if isinstance(v, list) else json.dumps(v)}" for k, v in b.items()) + "\n}\n", encoding="utf-8", newline="\n")
        tmp.replace(p)
    except OSError as e:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        return f"{p} cannot be written ({e.strerror or e})"
    return ""


def film_facts(d, project, build, style, seconds=None, created=None):
    """what one finished film says about itself: its title, the kit's effects in it, and what was made for it because no effect fitted"""
    d, sj = Path(d), PP.jload(Path(project) / "shots.json") or {}
    shots = [s for s in sj.get("shots") or [] if isinstance(s, dict)]
    if not shots:                                                # another route: the beats of the plan name the effects
        b = PP.jload(Path(build) / "reference-beats.json") or []
        shots = [s for s in (b if isinstance(b, list) else b.get("beats") or b.get("shots") or []) if isinstance(s, dict)]
    ids = {x["id"] for x in (PP.jload(Path(style) / "style.json") or {}).get("devices") or [] if x.get("id")}
    used, made = {}, {}
    for s in shots:
        q = s.get("derived") if isinstance(s.get("derived"), dict) else {}
        like = [i for i in q.get("like") or [] if i in ids]
        if s.get("device_source") == "derived":
            look = PP.cell(s.get("look"))
            made.setdefault((tuple(like), look), dict(shot=str(s.get("id")), line=PP.cell(q.get("beat"))[:160], look=look[:160], like=like))
        elif (s.get("reference_device") or s.get("device")) in ids:
            i = s.get("reference_device") or s["device"]
            used[i] = used.get(i, 0) + 1
    try:
        folder = Path(os.path.relpath(d.resolve(), Path(style).resolve())).as_posix()       # no user name in a kit that is handed on
    except ValueError:                                           # another drive
        folder = d.resolve().name
    title = str(sj.get("title") or "").strip()
    if title.lower() in ("", "film", "project", "video"):
        title = d.resolve().parent.name if d.resolve().name.lower() == "film" else d.resolve().name
    return dict(date=now()[:10], title=title, folder=folder, job=created, minutes=round(seconds / 60, 1) if seconds else None, used=sorted(used, key=lambda i: (-used[i], i)), made=list(made.values()))


def note_film(style, f):
    """-> (how many films this kit has made, "" or why it could not be noted). The same film finished again keeps its line"""
    b = book(style)
    same = next((k for k, x in enumerate(b["films"]) if x.get("folder") == f["folder"] or (f.get("job") and x.get("job") == f["job"] and x.get("title") == f["title"])), None)
    if same is None:
        b["films"].append(f)
    else:
        b["films"][same] = dict(f, date=b["films"][same].get("date") or f["date"])
    return len(b["films"]), write_book(style, b)


def answer(style, said, words=""):
    b = book(style)
    b["answers"].append(dict(date=now()[:10], said=said, words=words, films=len(b["films"])))
    return write_book(style, b)


# --------------------------------------------------------------------------------------------------------- what there is to add
def plain(d):
    """the name of an effect as a person says it"""
    return re.sub(rf"^{re.escape(d['id'])}[_ ]", "", str(d.get("name") or d["id"]), flags=re.I).replace("_", " ")


def own(d):
    """not an effect of the channel: the user's own idea, one of another channel, or one made during a film (lib/own_effects.py)"""
    return bool(d.get("origin") or d.get("from_film"))


def cut(x, n=110):
    x = PP.cell(x)
    return x if len(x) <= n else x[:n].rsplit(" ", 1)[0] + " ..."


def parked(style):
    """the effects BACKLOG.md holds: {id: the effect as its line says it, or None for a line without a moment}"""
    out = {}
    for i, rest in re.findall(r"(?m)^\s*[-*]\s*([A-Za-z]{1,3}\d{1,3}[a-z]?)\s*:\s*(\S.*)$", PP.text(Path(style) / "BACKLOG.md")):
        if not rest.startswith("cannot be made"):
            got = PP.read_line(f"{i} | {rest.split(' | ', 1)[1]}") if " | " in rest else None
            out[i] = got
    return out


def stock(style, reap, base=None):
    """(all effects the kit knows, the finished ones, those that wait: main ones first, the most used first, [ids nobody wrote a moment for])"""
    eff, _ = PP.read_parts(style, reap)
    lost, aside = [], parked(style)
    for i, d in aside.items():
        if i not in eff and d:
            eff[i] = d
        elif i not in eff or not PP.list_line(eff[i]):
            lost.append(i)
    up = lambda d: str(d.get("verdict") or "").lower() == "cannot"
    built = base if base is not None else [i for i, d in eff.items() if PP.page(style, d).is_file() and not up(d) and i not in aside]      # one put aside by hand may have a page
    wait = [i for i, d in eff.items() if i not in built and i not in lost and not up(d) and not own(d)]
    return eff, built, sorted(wait, key=lambda i: str(eff[i].get("priority", "")).lower() != "main"), lost


def made(style, eff):
    """[(code, title, record)]: effects made during films that are not in the kit yet"""
    have = {d.get("from_film") for d in eff.values()}
    return [(c, f.get("title"), m) for n, f in enumerate(book(style)["films"], 1) for m in f.get("made") or [] for c in [f"F{n}:{m.get('shot')}"] if c not in have]


def listing(style, reap):
    eff, built, wait, lost = stock(style, reap)
    L = [f"In the kit: {len(built)} effects. Films made with it: {len(book(style)['films'])}", f"Found on the channel and not built yet: {len(wait)}"]
    L += [f"  {i} {plain(eff[i])}: {cut(eff[i].get('what'))}" for i in wait] + [f"  {i}: no moment is written down for it" for i in lost]
    own = made(style, eff)
    L += [f"Made during the films and not in the kit: {len(own)}"] + [f"  {c} in \"{t}\": {cut(m.get('line') or m.get('look'))} (from {', '.join(m.get('like') or []) or 'no effect named'})" for c, t, m in own]
    return L, eff, built, wait, own


def question(style, reap, run):
    """the block for the agent after the second film, "" when there is nothing to ask: too early, or the user has answered"""
    b = book(style)
    if len(b["films"]) < ASK_AT or b["answers"]:
        return ""
    L, eff, built, wait, own = listing(style, reap)
    some = [plain(eff[i]) for i in wait[:3]]
    n = len(wait) or 10
    more = (f"{len(wait)} more of this channel are found and waiting" + (f", for example {', '.join(some)}" if some else "")) if wait else "I can look for about 10 more in the channel's other videos"
    kit = Path(style).resolve().parent.as_posix()
    kit = f'"{kit}"' if " " in kit else kit
    return "\n".join(["ASK THE USER NOW, once, in their own language: do they want more effects of this channel in the kit?", *(f"  {x}" for x in L),
                      f"  Say: \"You have made {len(b['films'])} videos with this kit, which holds {len(built)} effects; {more}. "
                      f"Shall I add them, which takes about {minutes(n, not wait)} minutes (my estimate: a first kit of 40 took 67) and leaves everything you have as it is?\"",
                      "  And in the same message: new ones that this channel does not have are possible too. They send a channel or a video they like, a picture, or say it in their own words"
                      f" ({run} idea --dir {kit}).",
                      f"  Yes: {run} more --dir {kit} --effects {n}" + ("      (a number, all, or the ids" + (f"; a film's own effect by its code, {own[0][0]})" if own else ")")),
                      f"  No:  {run} more --dir {kit} --no \"their words\"      (nobody asks again; they can still ask for more at any time)"])


# --------------------------------------------------------------------------------------------------------- the update, opened
def choose(ask, eff, wait, own):
    """-> (ids of the kit's own list, records made in films, how many are still to be found on the channel, "" or what is wrong)"""
    ask = [x for a in ask for x in re.split(r"[ ,]+", a) if x]
    if len(ask) == 1 and ask[0].isdigit():
        n = int(ask[0])
        return wait[:n], [], max(0, n - len(wait)), "" if n else "0 effects: nothing to add"
    if len(ask) == 1 and ask[0].lower() == "all":
        return wait, [], 0, "" if wait else "nothing waits in BACKLOG.md: `--effects 10` looks for ten more in the channel's other videos"
    codes, low = {c.lower(): (c, t, m) for c, t, m in own}, {i.lower(): i for i in wait}
    wrong = [x for x in ask if x.lower() not in codes and x.lower() not in low]
    if wrong:
        return [], [], 0, f"{', '.join(wrong)}: in the kit already or not known. Waiting: {', '.join(wait) or 'none'}; made in films: {', '.join(c for c, _, _ in own) or 'none'}"
    return [low[x.lower()] for x in ask if x.lower() in low], [codes[x.lower()] for x in ask if x.lower() in codes], 0, ""


def next_id(style, eff):
    """after the last one, whatever its state: an id is never used twice"""
    seen = [*eff, *parked(style), *(p.name for p in (Path(style) / "proof").glob("*") if p.is_dir())]
    nums = [(m[1], int(m[2])) for m in (re.match(r"([A-Za-z]{1,3})(\d{1,3})", i) for i in seen) if m]
    letter = max({a for a, _ in nums} or {"D"}, key=lambda a: sum(a == b for b, _ in nums))
    return letter, max([n for a, n in nums if a == letter] or [0]) + 1


def files_kept(style):
    """what is copied before an update: the pages and data of the kit, its shared code, and the files of the effects. Not films.json and music.json: films go on"""
    S = Path(style)
    for q in ("*.json", "*.md", "parts/*", "proof/*.md", "pack/*.md", "pack/*.html", "pack/*.css", "pack/devices/*", "pack/compositions/*", "pack/renders/*", "reel_*.jpg", "reel_*.mp4"):
        yield from (f for f in sorted(S.glob(q)) if f.is_file() and f.name not in (FILE, MUSIC))


def keep(style):
    S, day = Path(style), dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    to = S / KEPT / day
    n = 1
    while to.exists():
        n += 1
        to = S / KEPT / f"{day}_{n}"
    for f in files_kept(S):
        g = to / f.relative_to(S)
        g.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, g)
    A = S / "pack" / "assets"
    (to / "assets.json").write_text(json.dumps({f.relative_to(S).as_posix(): f.stat().st_size for f in A.rglob("*") if f.is_file()} if A.is_dir() else {}), encoding="utf-8")
    return to.relative_to(S).as_posix()


def open_kit(st, style, reap, ask):
    """the finished kit, open again for the chosen effects and no other. Changes st; -> "" or why not"""
    style, reap = Path(style), Path(reap)
    was = st.get("more") or {}
    again = bool(was) and not was.get("done")                    # the choice is changed while the update is open: its copy stays the first one
    if not again and not st.get("finished"):
        return "this kit is not finished yet: `run.py status` says what is open. More effects come after FINISHED"
    eff, built, wait, _ = stock(style, reap, was.get("old") if again else None)
    ids, films, find, wrong = choose(ask, eff, wait, made(style, eff))
    if wrong:
        return wrong
    for i in ids:
        if not PP.list_line(eff[i]):
            return f"{i}: no moment is written down for it. Give it a line in {PP.list_file(reap)} (VIDEO_ID@m:ss-m:ss), or leave it out"
    near_ = lambda m: next((eff[p] for p in m.get("like") or [] if p in eff and PP.list_line(eff[p])), None)
    for code, _, m in films:
        if not near_(m):
            return f"{code}: none of the effects it was made from is in this kit, so there is no moment of the channel to lay it beside"
    if not again:
        begin(st, style, eff, built, ids, find, reap)
    letter, n = next_id(style, eff)
    for k, (code, title, m) in enumerate(films):                 # it stands beside the channel's moment it came from, until its builder names a nearer one
        i, near = f"{letter}{n + k:02d}", near_(m)
        what = m.get("line") or m.get("look") or "made during a film"
        short = "_".join(re.findall(r"[a-z0-9]+", what.lower())[:3]) or "from_film"
        p = PP.new_part(i, f"{i.lower()}_{short}", what, "second", dict(near["reference"]), box=near.get("box"), full_frame=near.get("full_frame") or "")
        PP.put(style / "parts" / f"{i}.json", PP.dump(dict(p, look="", like=m.get("like"), from_film=code, film=title, in_film=m.get("look") or "")))
        ids.append(i)
    if not PP.list_file(reap).exists():                          # the kit came without reap/: the list is written again from what the kit knows
        PP.put(PP.list_file(reap), "# The effects of this channel, written again from the kit: ID | name | VIDEO@from-to | length | what it is | main or second | box\n" +
               "".join(f"{x}\n" for x in map(PP.list_line, eff.values()) if x))
    for i in ids:
        if i in eff and not (style / "parts" / f"{i}.json").exists():
            d = eff[i]
            PP.put(style / "parts" / f"{i}.json", PP.dump(PP.new_part(i, d["name"], d.get("what") or "", d.get("priority") or "second", dict(d["reference"]), d.get("more"),
                                                                      box=d.get("box"), full_frame=d.get("full_frame") or "")))
    if not (reap / "start.json").exists():                       # so that `channel start --more` brings videos nobody has looked at
        vids = sorted({(d.get("reference") or {}).get("video") for d in eff.values()} - {None})
        url = (PP.jload(style / "style.json") or {}).get("source") or st.get("ref") or ""
        PP.put(reap / "start.json", PP.dump(dict(url=url, channel="", videos=[dict(id=v, title=v, duration=0, views=0, seen=True) for v in vids], small="done", sharp="done")))
    if again:                                                    # the user's own effects of this update stay in it
        was.update(ids=[*(i for i in was["ids"] if i in eff and eff[i].get("origin") and i not in ids), *ids], find=find)
    return ""


def begin(st, style, eff, built, ids, find, reap):
    """the update is open: a copy of the kit first, then its own clock; the hours of the first build stay in "was\""""
    style = Path(style)
    st["more"] = dict(at=now(), list=PP.text(PP.list_file(reap)), old=built, ids=ids, find=find, known=[*eff], kept=keep(style), was={k: st[k] for k in WAS if k in st},
                      rounds=sorted(p.name for r in ("round-*", "own-*") for p in (style / "review").glob(r)))
    for k in WAS:
        st.pop(k, None)
    st.update(created=now(), began=now(), passed={})


def wanted(st, eff):
    """the effects the kit must hold now: finished ones, chosen ones, and those found on the channel since the update was opened"""
    m = st.get("more")
    return [*m["old"], *m["ids"], *found(st, eff)] if m else []


def found(st, eff):
    m = st["more"]
    return [i for i in eff if i not in m["known"] and i not in m["ids"]] if m.get("find") else []


def have_clip(style, reap, d):
    r = d.get("reference") or {}
    return (Path(reap) / "hd" / f"{d['id']}.mp4").is_file() or bool(r.get("clip") and (Path(style).parent / r["clip"]).is_file())


def clips(style, reap, devs):
    """reap/more_clips.json: the moments to download again, with a second before and after, for `channel clip --list`. -> the ids without a clip"""
    gone, out = [d for d in devs if not have_clip(style, reap, d) and not own(d)], []
    for d in gone:
        r = d["reference"]
        a, n = float(r["start"]), float(r["end"]) - float(r["start"])
        others = [(m["video"], m["start"]) for x in (d.get("more") or [])[:2] for m in [(PP.read_line(f"D1 | x | {x} | {n:g} | x") or {}).get("reference")] if m]
        out += [dict(video=v, t=round(max(0.0, t - 1) + (n + 2) / 2, 2), dur=round(n + 2, 2)) for v, t in [(r["video"], a), *others]]
    if out:
        PP.put(Path(reap) / "more_clips.json", PP.dump(out))
    return [d["id"] for d in gone]


def still_to_find(st, eff):
    return max(0, st["more"].get("find", 0) - len(found(st, eff)))


def steps(st, style, reap, S):
    """what to do next, as lines, from the folder of the kit: up to the point where the builders start"""
    eff, _ = PP.read_parts(style, reap)
    m, d = st["more"], Path(st["dir"]).resolve()

    def near(p):
        p = Path(p).resolve()
        return p.relative_to(d).as_posix() if d in p.parents else p.as_posix()
    new = [i for i in [*m["ids"], *found(st, eff)] if i in eff]
    mine = [i for i in new if eff[i].get("origin")]              # `run.py idea` says what they need
    todo, L, left = [i for i in new if i not in mine and not PP.page(style, eff[i]).is_file()], [], still_to_find(st, eff)
    r, lst = near(reap), near(PP.list_file(reap))
    gone = clips(style, reap, [eff[i] for i in todo])
    if gone:
        L += [f"{S}/analyze.py channel clip --out {r} --list {r}/more_clips.json", f"{S}/analyze.py channel moments {lst} --out {r} --only {' '.join(gone)}"]
    if mine:
        L.append(f"{', '.join(mine)}: the user's own, step by step with {S}/run.py idea --dir .")
    if todo:
        k = min(8, len(todo))
        L.append(f"hand out {', '.join(todo)} to {k} builder{'s' if k > 1 else ''}, as in steps/1-pack.md from part 4 on: `compare.py prove {near(style)} --only THEIR_IDS`, never without --only")
    for i in todo:
        if eff[i].get("from_film"):
            L.append(f"{i} was made during a film ({eff[i]['from_film']}, \"{eff[i].get('film')}\"): start from its code there; its part names the channel's nearest moment, change it when another one is nearer")
    if left:
        a, n = next_id(style, eff)
        i = f"{a}{n:02d}"
        link = "" if (PP.jload(Path(reap) / "start.json") or {}).get("url") else f'"{st.get("ref") or "THE CHANNEL LINK"}" '
        L += [("at the same time, for the " if todo else "for the ") + f"{left} still to be found: other videos of the channel, looked through as in steps/1-pack.md, part 1",
              f"{S}/analyze.py channel start {link}--out {r} --more 4 --wait", f"{S}/analyze.py channel missed {lst} --out {r}",
              f"write {left} new lines at the end of {lst}, from {i} on, out of {r}/candidates_*.jpg and {r}/missed.jpg: only what the kit does not have",
              f"{S}/analyze.py channel moments {lst} --out {r} --only {i} ...", f"{S}/analyze.py pack init {r} --out {near(style)}",
              f"(the channel has no more?) {S}/run.py more --dir . " + (f"--effects {' '.join(new)}      takes these and asks for nothing else" if new else "--undo      closes the update, the kit is as before")]
    return L


def line(st, eff=None):
    m = st.get("more")
    if not m:
        return ""
    new = [*m["ids"], *(found(st, eff) if eff else [])]
    return f"Update {'finished ' + m['done'][:10] if m.get('done') else 'open'}: {len(m['old'])} finished effects stay as they are, new: {', '.join(new) or 'none named yet'}" + \
        (f", {still_to_find(st, eff)} still to be found on the channel" if eff and not m.get("done") and still_to_find(st, eff) else "") + f". Copy of the kit before it: style/{m['kept']}"


# --------------------------------------------------------------------------------------------------------- nothing old moves
def same_file(a, b):
    return b.is_file() and a.read_bytes().replace(b"\r\n", b"\n") == b.read_bytes().replace(b"\r\n", b"\n")


def owner(rel, old):
    """the finished effect a file belongs to, or None"""
    m = OF.match(Path(rel).name)
    return next((i for i in old if m and i.lower() == m[1].lower()), None)


def lost(a, b):
    """what of an old value is not in the new one"""
    if isinstance(a, dict) and isinstance(b, dict):
        return [f"{k}{'.' + x if x else ''}" for k, v in a.items() for x in (lost(v, b[k]) if k in b else [""])]
    return [] if a == b else [""]


def only_added(a, b):
    """"" when b holds all of a: a film calls the shared code and values by name"""
    if not b.is_file():
        return "is gone"
    x, y = PP.text(a), PP.text(b)
    if a.suffix == ".py":
        try:
            old, new = ast.parse(x), {ast.dump(n) for n in ast.parse(y).body}
        except SyntaxError as e:
            return f"cannot be read (line {e.lineno})"
        gone = [getattr(n, "name", None) or f"line {n.lineno}" for n in old.body if ast.dump(n) not in new]
        return f"changed: {', '.join(gone[:6])}" if gone else ""
    if a.suffix == ".json":
        gone = lost(PP.jload(a), PP.jload(b))
        return f"changed: {', '.join(gone[:6]) or 'its form'}" if gone else ""
    have = {q.strip() for q in y.splitlines()}
    gone = [q.strip() for q in x.splitlines() if q.strip() and q.strip() not in have]
    return f"lost the line {gone[0][:60]}" if gone else ""


def guard(st, style):
    """while an update is open: every finished effect is byte for byte as it was, and the shared code, values and theme only grew"""
    m, S, out = st.get("more"), Path(style), []
    if not m or m.get("done"):
        return []
    K = S / m["kept"]
    for f in sorted(q for r in ("parts", "pack/devices", "pack/compositions") for q in (K / r).glob("*") if q.is_file()) + [K / "pack" / "theme.css"]:
        rel = f.relative_to(K).as_posix()
        if not f.is_file():
            continue
        i = owner(rel, m["old"])
        if i and not same_file(f, S / rel):
            out.append(f"{i} was finished before this update and {rel} {'changed' if (S / rel).exists() else 'is gone'}: put it back from style/{m['kept']}/{rel}. Another look is a new effect")
        elif not i and not OF.match(f.name) and only_added(f, S / rel):
            out.append(f"{rel} {only_added(f, S / rel)}. Films already use it: put it back from style/{m['kept']}/{rel} and write what is new under a new name")
    gone = [r for r, n in (PP.jload(K / "assets.json") or {}).items() if not (S / r).is_file() or (S / r).stat().st_size != n]
    return out + ([f"pictures or fonts of the finished effects changed or are gone: {', '.join(gone[:6])}{' ...' if len(gone) > 6 else ''}"] if gone else [])


def untouched(st, style):
    """the finished effects whose page and code are still those of the copy: they are not filmed, looked over or reviewed again"""
    m, S = st.get("more"), Path(style)
    if not m:
        return set()
    K, bad = S / m["kept"], set()
    for f in (q for r in ("pack/devices", "pack/compositions") for q in (K / r).glob("*") if q.is_file()):
        i = owner(f.name, m["old"])
        if i and i not in bad and not same_file(f, S / f.relative_to(K)):
            bad.add(i)
    return set(m["old"]) - bad


def put_back(style, kept):
    """the files of the copy, where they were. -> what was written"""
    S, out = Path(style), []
    K = S / kept
    for f in sorted(q for q in K.rglob("*") if q.is_file() and q.name != "assets.json" and "unfinished" not in q.relative_to(K).parts):
        rel = f.relative_to(K)
        g = S / rel
        if not g.is_file() or g.read_bytes() != f.read_bytes():
            g.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, g)
            out.append(rel.as_posix())
    return out


def undo(st, style, reap):
    """the kit as it was before the update; what was begun is moved aside, not deleted. Changes st"""
    m, S = st["more"], Path(style)
    K, aside = S / m["kept"], []
    new = [f for r in ("parts", "pack/devices", "pack/compositions") for f in (S / r).glob("*") if f.is_file() and not (K / f.relative_to(S)).exists()]
    new += [p for p in (S / "proof").glob("*") if p.is_dir() and p.name not in m["old"] and PP.ID.fullmatch(p.name)]
    new += [p for r in ("round-*", "own-*") for p in (S / "review").glob(r) if p.name not in m["rounds"]] + [p for p in (S / "own").glob("*") if p.name in m["ids"]]
    for f in new:
        g = K / "unfinished" / f.relative_to(S)
        g.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(f), str(g))
        aside.append(f.relative_to(S).as_posix())
    back = put_back(S, m["kept"])
    lst = PP.list_file(reap)
    if m.get("list") is not None and lst.is_file() and PP.text(lst) != m["list"]:       # the new lines stayed in the list as effects nobody had built, and a finished kit was open again
        (K / "unfinished").mkdir(parents=True, exist_ok=True)
        shutil.move(str(lst), str(K / "unfinished" / lst.name))
        if m["list"]:
            lst.write_text(m["list"], encoding="utf-8")
        aside.append(lst.name)
    for k in WAS:
        st.pop(k, None)
    st.update(m["was"])
    st.pop("more")
    return back, aside
