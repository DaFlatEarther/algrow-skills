"""own_effects.py - a finished kit gets effects its channel never made: from the user's words, from another channel, from a picture or a clip.

    run.py idea --dir KIT "the words"                          an effect somebody describes      [--picture FILE] [--like D07 D31]
    run.py idea --dir KIT --from LINK [--take X03 X07]         effects of another channel, made again in the look of THIS kit
    run.py idea --dir KIT --show D46 a.jpg b.jpg               what the user is about to see: drafts, then the moving clip
    run.py idea --dir KIT --said D46 "b, but slower" [--yes]   their answer, in their words
    run.py idea --dir KIT --drop D46 "why"                     they do not want it after all
    run.py idea --dir KIT                                      what is open, and the next step of each

    style/own/D46/idea.json     where it comes from, its parents in the kit, what was shown, what the user said
    style/own/D46/BRIEF.md      what to take from the idea and what from the kit, with the pictures and the code of the parents
    other/<channel>/            the other channel: its videos, sheets and list, beside the kit and never in it

The rest is the update of a finished kit (lib/more_effects.py): a copy first, nothing finished moves, `run.py finish` closes it. Two things differ, because
there is no original of this channel to compare with. The user says whether it is what they meant. And somebody who built nothing looks at each new effect
among real ones of the kit and must not pick it out (`run.py review`). An effect made during a film (F2:d07) goes the same way; the user has seen it there."""
import io
import re
import shutil
import subprocess
import tempfile
import time
import types
from pathlib import Path

import more_effects as ME
import pack_parts as PP

SMALL = set("a an the and or of to in on at by for with from as is are it its this that then than one two after before into over under up down out off while when where which their  he she they him her them his who some very what"
            "his her our your my un une le la les des du de et ou dans sur avec pour par qui que quoi se sa son ses ce cette ces il elle on en au aux plus puis pas".split())
SEEN = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".mov", ".webm", ".mkv"}
FILMS = {".mp4", ".mov", ".webm", ".mkv", ".gif"}
KIND = dict(words="made from the user's words", picture="made from a picture the user gave", channel="an effect of another channel, made in the look of this kit", film="made during a film")


def is_own(d):
    return bool(d.get("origin") or d.get("from_film"))


def kind(d):
    return (d.get("origin") or {}).get("from") or ("film" if d.get("from_film") else "")


def folder(style, i):
    return Path(style) / "own" / i


def idea(style, i):
    return PP.jload(folder(style, i) / "idea.json") or {}


def save(style, q):
    PP.put(folder(style, q["id"]) / "idea.json", PP.dump(q))


def about(d):
    """one cell for the pages of the kit: where the effect comes from"""
    o = d.get("origin") or {}
    if o.get("from") == "channel":
        return f"idea of {o.get('channel') or o.get('link') or 'another channel'}, look of this kit"
    return KIND.get(kind(d), "") + (f": {PP.cell(o.get('words'))[:140]}" if o.get("words") else "")


# ------------------------------------------------------------------------------------------------------------- the parents
def stems(x):
    return {w[:5] for w in re.findall(r"[^\W\d_]{3,}", str(x).lower()) if w not in SMALL}


def near(eff, words, n=6):
    """the effects of the kit whose description shares the most words with the idea: a proposal, the eyes choose"""
    a, out = stems(words), []
    for i, d in eff.items():
        b = stems(" ".join(str(d.get(k) or "") for k in ("name", "what", "trigger", "look")))
        out.append((len(a & b) / (len(b) or 1) ** .5, str(d.get("priority", "")).lower() == "main", i))
    return [i for s, _, i in sorted(out, key=lambda x: (-x[0], not x[1]))[:n]]


def sheet_of_kit(style):
    """style/kit_sheet.jpg, made again when an effect is newer. -> its path, or why there is none"""
    import kit_check
    f = Path(style) / "kit_sheet.jpg"
    late = max((p.stat().st_mtime for p in (Path(style) / "proof").glob("*/ours/clip.mp4")), default=0)
    if not f.is_file() or f.stat().st_mtime < late:
        try:
            kit_check.sheet_all(types.SimpleNamespace(style=str(style), out=str(style)))
        except (Exception, SystemExit) as e:                     # noqa: BLE001
            return f"(no sheet of the kit: {type(e).__name__}: {str(e)[:120]})"
    return f.as_posix()


def like_ok(eff, built, like):
    """the chosen parents, or a sentence that says what is wrong"""
    low = {i.lower(): i for i in built}
    got = [low.get(x.lower()) for x in like]
    if None in got or not 2 <= len(set(got)) <= 3:
        return f"--like names two or three finished effects of this kit ({', '.join(x for x, g in zip(like, got) if not g) or f'{len(set(got))} given'}). There are: {', '.join(built)}"
    return list(dict.fromkeys(got))


# --------------------------------------------------------------------------------------------------- a new effect, opened
def open_for(st, style, reap):
    """the finished kit, open for effects of the user's own. An update that is open already takes them in as well. -> "" or why not"""
    m = st.get("more") or {}
    if m and not m.get("done"):
        return ""
    eff, built, wait, _ = ME.stock(style, reap)
    if not st.get("finished") and (len(built) < 10 or len(wait) * 4 > len(built)):      # an older kit, or a copy of one, has all its effects but no note of its end: that is enough to add to
        return "this kit is not finished yet: `run.py status` says what is open. New effects come after FINISHED"
    ME.begin(st, style, eff, built, [], 0, reap)
    return ""


def add(st, style, reap, words, like, origin, name="", ref=None):
    """one more effect: its part, its idea, its brief. The update is open. -> its id"""
    style, eff = Path(style), PP.read_parts(style, reap)[0]
    letter, n = ME.next_id(style, eff)
    old = [int(m[1]) for m in (re.fullmatch(rf"{letter}(\d+)", p.name) for p in (style / "own").glob("*")) if m]
    i = f"{letter}{max([n, *(x + 1 for x in old)]):02d}"
    say = re.findall(r"[a-z0-9]+", (name or words).lower())
    short = "_".join([w for w in say if name or w not in SMALL][:3]) or "own"
    p = PP.new_part(i, f"{i.lower()}_{short}", words, "main", ref or dict(video="own", start=0.0, end=0.0))
    if not ref:                                                  # nothing of the channel to lay it beside, and nobody shall think so
        p.update(moment="", reference={})
    p.update(like=like, origin=origin)
    if origin["from"] == "channel":
        p["becomes"] = []                                        # what each thing of theirs turns into here: its builder fills it before drawing
    PP.put(style / "parts" / f"{i}.json", PP.dump(p))
    save(style, dict(id=i, **origin, like=like, shown=[], said=[], at=ME.now()))
    st["more"]["ids"].append(i)
    return i


def brief(style, i):
    """style/own/<ID>/BRIEF.md: the idea on top, then the parents' pictures and code (kit_check.py brief)"""
    import kit_check
    style, f, q = Path(style), folder(style, i), idea(style, i)
    try:
        kit_check.brief(types.SimpleNamespace(style=str(style), out=str(f), parents=q["like"], line=q["words"]))
        base = PP.text(f / "BRIEF.md")
    except (Exception, SystemExit) as e:                         # noqa: BLE001
        base = f"(the pictures and the code of the parents could not be laid together: {type(e).__name__}: {str(e)[:200]}. Open {', '.join(q['like'])} in the kit yourself)\n"
    T = [f"# {i}: a new effect for this kit", "", f"> {q['words']}", "", KIND[q["from"]] + (f": {q.get('channel') or ''} {q.get('link') or ''} {q.get('moment') or ''}".rstrip() if q["from"] == "channel" else "") + ".", ""]
    if q.get("chosen"):
        T += [f"The user about it: \"{q['chosen']}\". Their words go before the description above.", ""]
    if q["from"] == "channel":
        T += [f"Look at theirs first, as it moves: `{q.get('sheet') or q.get('clip')}`", "",
              "| from theirs | from this kit |", "|---|---|",
              "| what is told, and in which order | the ground, the light at the edges, the finish |",
              "| how many things there are, and how they stand to each other | the fonts, and how the kit lets words come |",
              "| the way the eye is led: what moves, along which path, what it stops on | its colours, its marker, its frames, cards and shadows |",
              "| how long each step takes | how its camera moves, its sound family |", "",
              f"Before you draw, write `becomes` in parts/{i}.json, three lines or more, one for each thing that is seen in theirs: [\"their amber dotted line\", \"the black marker of D01\"].",
              "A thing without a counterpart in this kit becomes the nearest thing the kit has, or goes. Theirs stays theirs: no logo, footage, map, drawing or sentence of that channel."]
    else:
        T += (["The picture they gave: " + ", ".join(f"`{x}`" for x in q["pictures"]) + ". It shows what they mean, not how it has to look: the look is the kit's.", ""] if q.get("pictures") else []) + \
             ["Read their words twice, then write three lines for yourself: what is there at first, what changes and on which word, what stays at the end.",
              "What they said goes before what you would do. What they left open is yours: solve it as this kit would."]
    kit, S = style.resolve().parent.as_posix(), Path(__file__).resolve().parents[1].as_posix()
    T += ["", "## Two drafts before anything moves", f"Two settled stills out of the real page (not two colours of one idea: two ways to show it), each at a second where nothing is half landed. Look at them beside `{(f / 'parents.jpg').as_posix()}`, then",
          f"`python \"{S}/run.py\" idea --dir \"{kit}\" --show {i} a.png b.png --raw` (`--raw` lays the kit's finish on them: vignette, lens fringes, grade; the pages do not have it) and show the user what it wrote.",
          "Their answer goes in with `--said`. Then the moving clip, shown the same way.", "",
          "## Files", f"- its code: `{(style / 'pack' / 'devices').as_posix()}/{i.lower()}.py`, run with `python \"{S}/kit_py.py\" FILE`, which finds the skill wherever the kit lies",
          f"- the two drafts are two pages: `{i.lower()}_NAME` and `{i.lower()}b_NAME` in `pack/compositions/`. When the user has chosen, the other page and its json in `pack/build/shots/` go; the one that stays is called without the b. The `name` in parts/{i}.json is that page's name",
          "- what motion does goes into `look` of the part; an effect of this kit that was made from an idea (`origin` in its part) is the best model for the fields",
          "- pictures for it: the kit's own (`ASSETS.md`, `pack/assets/`), then real ones from the web with their source written down",
          "- several stills in ONE call of `look.py stills` are much faster than one call each"]
    PP.put(f / "BRIEF.md", "\n".join(T) + "\n\n" + re.sub(r"\A# .*?\n+The line: .*?\n+", "## The parents\n\n", base, count=1, flags=re.S))
    return (f / "BRIEF.md").as_posix()


def from_words(st, style, reap, words, like, pictures=()):
    """-> (id, "") or (None, why not)"""
    eff, built, _, _ = ME.stock(style, reap)
    like = like_ok(eff, built, like)
    if isinstance(like, str):
        return None, like
    lost = [str(p) for p in pictures if not Path(p).is_file() or Path(p).suffix.lower() not in SEEN]
    if lost:
        return None, f"no picture or clip: {', '.join(lost)}"
    why = open_for(st, style, reap)
    if why:
        return None, why
    i = add(st, style, reap, words, like, dict({"from": "picture" if pictures else "words"}, words=words))
    if pictures:
        folder(style, i).mkdir(parents=True, exist_ok=True)
        got = [shutil.copy2(p, folder(style, i) / f"given_{k}{Path(p).suffix.lower()}") for k, p in enumerate(pictures, 1)]
        save(style, dict(idea(style, i), pictures=[Path(p).as_posix() for p in got]))
    brief(style, i)
    return i, ""


# ----------------------------------------------------------------------------------------------------- another channel
def on_disk(link):
    """the user gave a video file instead of a link"""
    p = Path(link)
    return p.suffix.lower() in FILMS and p.is_file()


def slug(link):
    link = Path(link).stem if on_disk(link) else link
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/)([\w-]{11})", link)
    return re.sub(r"[^a-z0-9]+", "-", (m[1] if m else re.sub(r"^https?://(www\.)?[^/]+/|/(videos|shorts|featured|streams)/?$|\?.*$", "", link)).lower()).strip("-")[:40] or "other"


def other(style, link):
    """the folder of the other channel, beside style/. A folder that is there already (another kit's reap/) is taken as it is"""
    p = Path(link)
    return p if p.is_dir() else Path(style).resolve().parent / "other" / slug(link)


def other_steps(style, link, S, near_=lambda p: Path(p).as_posix()):
    """what to run until the effects of the other channel can be chosen"""
    O = other(style, link)
    lst, o = O / "effects.md", near_(O)
    listed = PP.read_list(lst)[0] if lst.exists() else []
    if not listed:
        L = [f'{S}/analyze.py channel look "{near_(Path(link).resolve())}" --out {o}'] if on_disk(link) else [f'{S}/analyze.py channel start "{link}" --out {o} --wait' + ("      (one video: a few minutes of it are enough)" if re.search(r"v=|youtu\.be|/shorts/", link) else "")] if not (O / "start.json").exists() or \
            (PP.jload(O / "start.json") or {}).get("small") != "done" else []
        return L + [f"look at {o}/candidates_*.jpg beside {sheet_of_kit(style)}: which moments does this kit have nothing for?",
                    *([] if on_disk(link) else ["YouTube or Algrow gives nothing today? Do not wait: ask the user for the video as a file, or a screen recording of the moment, and give that file to --from instead of the link"]),
                    f"write them into {o}/effects.md, ids X01, X02 ... : `X01 | short_name | VIDEO@m:ss.s-m:ss.s | seconds | what it is and how it moves | main`",
                    f"{S}/analyze.py channel moments {o}/effects.md --out {o}", "then the same line again: it lists them, for the user to choose"]
    return []


def choices(style, link):
    """[(id, name, what, taken as)] of the other channel's list"""
    O, taken = other(style, link), {}
    for f in (Path(style) / "own").glob("*/idea.json"):
        q = PP.jload(f) or {}
        if q.get("folder") == O.resolve().as_posix():
            taken[q.get("their_id")] = q["id"]
    return [(d["id"], ME.plain(d), d.get("what") or "", taken.get(d["id"])) for d in PP.read_list(O / "effects.md")[0]]


def their_sheet(O, i):
    """the strip of their moment that `channel moments` made"""
    return next((p for p in (O / "strips" / f"{i}.jpg", *sorted((O / "strips").glob(f"{i}*.jpg")), O / "style" / "zoom" / i / "strip.jpg") if p.is_file()), None)


def choose_sheet(style, link):
    """one picture with all of theirs, numbered: that is what the user looks at to choose. Beside style/, never in it"""
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image, ImageDraw
    O, cols = other(style, link), 5
    f, got = Path(style).resolve().parent / "other" / f"{slug(O.name if O.is_dir() else link)}_choose.jpg", choices(style, link)
    clips = [O / "hd" / f"{i}.mp4" for i, *_ in got]
    if f.is_file() and f.stat().st_mtime > max([(O / "effects.md").stat().st_mtime, *(c.stat().st_mtime for c in clips if c.is_file())]):
        return f

    def still(c):
        """the settled picture of the clip, two thirds in"""
        if not c.is_file():
            return None
        n = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(c)], capture_output=True, text=True).stdout.strip()
        r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "1", "-ss", f"{float(n or 0) * .66:.2f}", "-i", str(c), "-frames:v", "1", "-vf", "scale=380:214:force_original_aspect_ratio=decrease,pad=380:214:-1:-1",
                            "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True)
        return Image.open(io.BytesIO(r.stdout)) if r.stdout else None
    with ThreadPoolExecutor(3) as ex:
        ims = list(ex.map(still, clips))
    s = Image.new("RGB", (cols * 390 + 10, -(-len(got) // cols) * 250 + 10), "#222")
    p = ImageDraw.Draw(s)
    for k, ((i, name, _, taken), im) in enumerate(zip(got, ims)):
        x, y = 10 + k % cols * 390, 10 + k // cols * 250
        if im:
            s.paste(im, (x, y))
        p.text((x + 2, y + 216), f"{i} {name}{'  (taken)' if taken else ''}"[:36], fill="#fff", font_size=20)
    f.parent.mkdir(parents=True, exist_ok=True)
    s.save(f, quality=86)
    return f


def take(st, style, reap, link, ids, like=(), said=""):
    """effects of the other channel join, each with parents of this kit. -> ([new ids], "" or why not)"""
    O, S = other(style, link), Path(style)
    D = {d["id"].lower(): d for d in PP.read_list(O / "effects.md")[0]}
    wrong = [i for i in ids if i.lower() not in D]
    if wrong or not ids:
        return [], f"{', '.join(wrong) or 'nothing'}: not in {(O / 'effects.md').as_posix()}, which holds {', '.join(d['id'] for d in D.values()) or 'no effect yet'}"
    eff, built, _, _ = ME.stock(style, reap)
    if like:
        like = like_ok(eff, built, like)
        if isinstance(like, str):
            return [], like
    exact = PP.jload(O / "moments.json") or {}
    no = [D[i.lower()]["id"] for i in ids if not (O / "hd" / f"{D[i.lower()]['id']}.mp4").is_file()]
    if no:
        return [], f"{', '.join(no)}: no clip of the moment in {(O / 'hd').as_posix()}: `channel moments` cuts it"
    why = open_for(st, style, reap)
    if why:
        return [], why
    start, new = PP.jload(O / "start.json") or {}, []
    for x in ids:
        d = D[x.lower()]
        q = exact.get(d["id"]) if isinstance(exact.get(d["id"]), dict) else {}
        i_like = list(like) or [p for p in near(eff, f"{d['name']} {d['what']}") if p in built][:3]
        m = q.get("moment") or PP.moment(d["reference"])
        ref = dict(d["reference"], clip_at=q.get("clip_at", round(min(1.0, float(d["reference"]["start"])), 3)))
        got = PP.MOMENT.fullmatch(m)
        if got:
            ref.update(video=got[1], start=PP.seconds(got[2]), end=PP.seconds(got[3]))
        o = {"from": "channel", "words": d["what"] or ME.plain(d), "link": link if "://" in link or link.startswith("@") else start.get("url") or "", "channel": start.get("channel") or slug(link), "moment": m}
        i = add(st, style, reap, o["words"], i_like, o, name=ME.plain(d), ref=dict(ref, clip="to come"))
        clip = S.resolve().parent / "other" / "_taken" / f"{i}.mp4"      # beside style/, never in it: a kit that is handed on holds nothing of theirs
        clip.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(O / "hd" / f"{d['id']}.mp4", clip)
        sheet = their_sheet(O, d["id"])
        if sheet:
            shutil.copy2(sheet, clip.with_suffix(".jpg"))
        p = PP.jload(S / "parts" / f"{i}.json")
        p["reference"]["clip"] = f"other/_taken/{i}.mp4"
        p.update({k: q[k] for k in ("box", "full_frame") if q.get(k)})
        PP.put(S / "parts" / f"{i}.json", PP.dump(p))
        save(S, dict(idea(S, i), folder=O.resolve().as_posix(), their_id=d["id"], clip=clip.as_posix(), sheet=clip.with_suffix(".jpg").as_posix() if sheet else "",
                     **({"chosen": said} if said else {})))
        brief(S, i)
        new.append(i)
    return new, ""


# ------------------------------------------------------------------------------------------------- shown, said, dropped
def ids_of(st, style, words):
    """the open own effects these words name; `all` = every one that is open"""
    open_ = [i for i in (st.get("more") or {}).get("ids") or [] if idea(style, i)]
    if len(words) == 1 and words[0].lower() == "all":
        return open_, ""
    low = {i.lower(): i for i in open_}
    bad = [w for w in words if w.lower() not in low]
    return [low[w.lower()] for w in words if w.lower() in low], f"{', '.join(bad)}: no open effect of the user's own. Open: {', '.join(open_) or 'none'}" if bad else ""


def print_of(style, i):
    """what the effect looks like now, as its proof says it; "" while it is not filmed"""
    d = PP.read_parts(style)[0].get(i)
    c = d and PP.current(style, d)
    return c["print"] if c else ""


def finished(style, f, to):
    """a raw still of a page -> the same with the kit's finish (look.json, or the look_finish.sh of an older kit), as the film will show it. -> "" or what went wrong"""
    import film_look
    from PIL import Image
    style, w = Path(style), Image.open(f).size
    with tempfile.TemporaryDirectory() as t:
        a, b = Path(t) / "a.mp4", Path(t) / "b.mp4"
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-loop", "1", "-i", str(f), "-frames:v", "4", "-r", "30", "-vf", f"scale={w[0] // 2 * 2}:{w[1] // 2 * 2}:out_color_matrix=bt709,format=yuv444p",
                            "-c:v", "libx264", "-crf", "3", "-preset", "veryfast", *film_look.TAGS, str(a)], capture_output=True, text=True)
        old = style / "look_finish.sh"
        try:
            if r.returncode:
                return r.stderr[-200:]
            if old.is_file() and shutil.which("bash"):
                r = subprocess.run(["bash", old.as_posix(), a.as_posix(), b.as_posix()], capture_output=True, text=True)
                if r.returncode:
                    return r.stderr[-200:]
            elif (style / "look.json").is_file():
                film_look.lay(a, [(b, ["-c:v", "libx264", "-crf", "4", "-preset", "veryfast"], False)], film_look.read(style / "look.json"), w[0] // 2 * 2, w[1] // 2 * 2, 30, 0, 4)
            else:                                                # a kit without a finish of its own: its films are the bare pages
                Image.open(f).convert("RGB").save(to, quality=95)
                return ""
        except (RuntimeError, OSError) as e:
            return str(e)[-200:]
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(b), "-frames:v", "1", "-q:v", "1", str(to)], capture_output=True, text=True)
        return r.stderr[-200:] if r.returncode else ""


def show(style, i, files, raw=False):
    """what the user is about to see. -> the names under which they can answer (a, b ...), or a sentence. raw: stills straight out of a page, the kit's finish is laid on them here"""
    q, gone = idea(style, i), [str(f) for f in files if not Path(f).is_file() or Path(f).suffix.lower() not in SEEN]
    if gone or not files:
        return f"no picture or clip: {', '.join(gone) or 'name the files'}"
    moving = any(Path(f).suffix.lower() in FILMS for f in files)
    if moving and not print_of(style, i):
        return f"{i} is not filmed as it is now: `compare.py prove {Path(style).name} --only {i}`, then show {Path(style).name}/proof/{i}/ours/clip.mp4"
    n, out = len(q["shown"]) + 1, []
    for k, f in enumerate(files):
        name = f"{n}{chr(97 + k)}" if len(files) > 1 else str(n)
        still = Path(f).suffix.lower() not in FILMS
        to = folder(style, i) / f"shown_{name}{'.jpg' if raw and still else Path(f).suffix.lower()}"
        why = finished(style, f, to) if raw and still else ""
        if why:
            return f"the kit's finish does not go on {f}: {why}. Without --raw the still is shown as it is"
        if not (raw and still):
            shutil.copy2(f, to)
        out.append((name, to.as_posix()))
    q["shown"].append(dict(at=ME.now(), files=[f for _, f in out], moving=moving, print=print_of(style, i) if moving else ""))
    save(style, q)
    return out


def said(style, i, words, yes):
    """-> "" or why the yes cannot count yet"""
    q = idea(style, i)
    if not q["shown"]:
        return f"{i}: nothing was shown to the user yet (`run.py idea --show {i} FILE ...`)"
    last = q["shown"][-1]
    if yes and not last["moving"]:
        yes, note = False, f"{i}: they said yes to a still. It counts as the choice of a draft; the yes that closes it belongs to the moving clip"
    else:
        note = ""
    q["said"].append(dict(at=ME.now(), about=len(q["shown"]), words=words, yes=bool(yes), print=last["print"] if yes else ""))
    save(style, q)
    return note


def drop(st, style, i, why):
    """out of the update; everything that was made for it stays in style/own/<ID>/dropped"""
    S, to = Path(style), folder(style, i) / "dropped"
    d = PP.read_parts(S)[0].get(i) or {}
    for f in [S / "parts" / f"{i}.json", PP.page(S, d) if d else None, *(S / "pack" / "devices").glob("*.py"), S / "proof" / i, S / "stills" / f"{i}.png"]:
        if f and f.exists() and (f.parent.name != "devices" or ME.owner(f.name, [i])):
            g = to / f.relative_to(S)
            g.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(g))
    st["more"]["ids"] = [x for x in st["more"]["ids"] if x != i]
    save(S, dict(idea(S, i), dropped=why or "the user does not want it"))


# ----------------------------------------------------------------------------------------------------- where each one stands
def stand(style, d, S="", kit=None):
    """(what is open, in words; the next command). ("", "") when the user's side is done"""
    i, q = d["id"], idea(style, d["id"])
    if not q:                                                    # made during a film: they have seen it there
        return "", ""
    s, now = Path(style).name, print_of(style, i)
    moving = [x for x in q["shown"] if x["moving"]]
    yes = next((x for x in reversed(q["said"]) if x["yes"]), None)
    after = q["said"] and q["said"][-1]
    if not q["shown"]:
        return "no draft was shown to the user yet", f"read {s}/own/{i}/BRIEF.md, build the page, two settled stills, then {S}/run.py idea --show {i} a.jpg b.jpg"
    if len(q["shown"]) > (after["about"] if after else 0):
        return f"the user has not answered to what was shown ({'the clip' if q['shown'][-1]['moving'] else 'the drafts'})", f"show them {', '.join(q['shown'][-1]['files'])} and store their words: {S}/run.py idea --said {i} \"...\" [--yes]"
    if not yes or after is not yes:
        return f"the user asked for a change: \"{PP.cell(after['words'])[:160]}\"" if moving else f"the user chose: \"{PP.cell(after['words'])[:160]}\"; the moving clip is still to be shown", \
            f"change the page, {S}/compare.py prove {s} --only {i}, look at it, then {S}/run.py idea --show {i} {s}/proof/{i}/ours/clip.mp4"
    if now and yes["print"] != now:
        return "it changed after the user's yes: show them the new clip", f"{S}/run.py idea --show {i} {s}/proof/{i}/ours/clip.mp4"
    return "", ""


def open_ones(st, style):
    eff = PP.read_parts(style)[0]
    return [eff[i] for i in (st.get("more") or {}).get("ids") or [] if i in eff and is_own(eff[i])] if st.get("more") and not st["more"].get("done") else []


def outside(style, d, page):
    """fonts and strong colours of the page that the kit does not have; `outside` in the part says which are meant (the user asked for them)"""
    import kit_check as K
    D = {k: v for k, v in K.devices(style).items() if k != d["id"] and not is_own(v)}
    f, c = K.off_tokens(PP.text(page), K.kit_tokens(style, D))
    ok = {str(k).lower() for k, v in (d.get("outside") or {}).items() if len(str(v).split()) >= 3}
    return [x for x in f if x.lower() not in ok], [x for x in c if x.lower() not in ok]


def build_rows(kit):
    """for the gate `build`: what keeps an effect of the user's own open besides what holds for every effect -> [(id, why)]"""
    out = []
    for i in kit.need:
        d = kit.effects[i]
        if i in kit.done or not is_own(d) or not kit.page[i].is_file():
            continue
        if kind(d) == "channel" and len([x for x in d.get("becomes") or [] if isinstance(x, (list, tuple)) and len(x) == 2 and all(str(y).strip() for y in x)]) < 3:
            out.append((i, "its part does not say what theirs becomes here (`becomes`: three pairs or more, [\"their amber line\", \"the marker of D01\"])"))
        fonts, colours = outside(kit.style, d, kit.page[i])
        for name, x in (("a font", fonts), ("a colour", colours)):
            if x:
                out.append((i, f"{name} this kit does not have: {', '.join(x[:5])}. Take one of the kit, or, when the user asked for it, `outside`: {{\"{x[0]}\": \"why\"}} in its part"))
    return out


# --------------------------------------------------------------------------- does it belong: eyes that built nothing
ASK = """# Which picture does not belong?

Every sheet `blind_N.jpg` in this folder shows six pictures, numbered 1 to 6. They should all come from the same channel. On some sheets one picture was
made by somebody else, on others none was. Look at each sheet and write one line for it. What the pictures are ABOUT does not count (this channel speaks about
many things); how they are made does: ground, light at the edges, colours, lettering, frames and shadows, how full the picture is, how finished it looks.

`- sheet 1: 4 | what gives it away, in a sentence` or `- sheet 1: none | what holds the six together, in a sentence`

Write your answers under this line, before you open SECOND.md.

## Answers

"""
SECOND = """# Does it do what was asked?

Only after ANSWERS.md is filled in. Each sheet `does_ID.jpg` shows one effect as it moves, from left to right and top to bottom{theirs}. Below
stands what it should do. Say whether somebody who only sees the effect would understand that, and what a viewer would see as a mistake (words cut, things that
cover each other, an empty corner, a jump, too fast to read).

`- D46: yes | what is seen, in a sentence` or `- D46: no | what is missing or wrong, in a sentence`

"""


def rounds(style):
    """a folder without its second page is one that was cut off while it was made: it does not count"""
    return sorted((p for p in (Path(style) / "review").glob("own-*") if (p / "SECOND.md").is_file()), key=lambda p: int(re.sub(r"\D", "", p.name) or 0))


def frames(clip, n=12, w=480, start=0.0, dur=None):
    """n pictures of a clip, evenly spread, in one start of ffmpeg"""
    import subprocess
    import numpy as np
    from PIL import Image
    if dur is None:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(clip)], stdin=subprocess.DEVNULL, capture_output=True, text=True)
        dur = float(r.stdout.strip() or 3)
    h = w * 9 // 16
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(clip), "-an", "-vf",
                        f"fps={n / dur:.5f},scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:-1:-1", "-frames:v", str(n), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdin=subprocess.DEVNULL, capture_output=True)
    k = len(r.stdout) // (w * h * 3)
    return [Image.fromarray(np.frombuffer(r.stdout, np.uint8, w * h * 3, j * w * h * 3).reshape(h, w, 3)) for j in range(k)], dur


def move_sheet(style, d, to):
    """the effect as it moves; for one that comes from another channel theirs stands above it"""
    from PIL import Image, ImageDraw
    rows, q = [], idea(style, d["id"])
    if q.get("clip") and Path(q["clip"]).is_file():
        r = d.get("reference") or {}
        rows.append(("the idea (another channel: the look differs, that is wanted)", *frames(q["clip"], 6, 480, float(r.get("clip_at") or 0), max(.5, float(r["end"]) - float(r["start"])))))
    rows.append((d["id"], *frames(Path(style) / "proof" / d["id"] / "ours" / "clip.mp4", 12)))
    cells = sum(-(-len(ims) // 6) for _, ims, _ in rows)
    s = Image.new("RGB", (6 * 486 + 6, cells * 276 + len(rows) * 30), "#303034")
    g, y = ImageDraw.Draw(s), 0
    for name, ims, dur in rows:
        g.text((8, y + 4), f"{name}, {dur:.1f} s", fill="#ffffff", font_size=20)
        y += 30
        for k, im in enumerate(ims):
            s.paste(im, (6 + k % 6 * 486, y + k // 6 * 276))
        y += -(-len(ims) // 6) * 276
    s.save(to, quality=88)


def new_round(style, effects, ids, seed=None):
    """the sheets for one reviewer: each new effect among real ones of the kit (kit_check.sheets), then what each should do. -> (folder, n) or why not.
    For each new effect there is a second sheet of the same kind with the channel's own effect it is modelled on (`own:D48`): a rare effect of the channel looks
    foreign beside five others too, so being picked out only counts against ours when theirs was not picked out"""
    import tempfile
    import kit_check as K
    S, D = Path(style), K.devices(style)
    items = []
    with tempfile.TemporaryDirectory() as tmp:
        for i in ids:
            im = K.picture(S, effects[i], tmp)
            if im is None:
                return f"{i}: no settled picture of it (`compare.py prove` makes it)"
            items.append((i, effects[i].get("like") or [], im.copy()))
        real = {k: im.copy() for k, d in D.items() if not is_own(d) and k not in ids and d.get("kind") not in ("transition", "camera") and (im := K.picture(S, d, tmp)) is not None}
    models = {i: next((x for x in effects[i].get("like") or [] if x in real), None) for i in ids}
    items += [(f"own:{i}", effects[i].get("like") or [], real[m].copy()) for i, m in models.items() if m]
    n = max([int(re.sub(r"\D", "", p.name)) for p in rounds(S)] or [0]) + 1
    end, f = S / "review" / f"own-{n}", S / "review" / f"making-own-{n}"                                   # under its name only when it is complete
    for old in (end, f):
        shutil.rmtree(old, ignore_errors=True)
    f.mkdir(parents=True)
    key = {}
    if K.sheets(items, real, f, seed if seed is not None else n):            # 0: too small a kit for a blind sheet, the second question alone has to do
        for p in f.glob("kit_blind_*.jpg"):
            p.rename(f / p.name.replace("kit_", ""))
        key = PP.jload(f / ".kit_key.json")
        (f / ".kit_key.json").unlink()
    PP.put(f / "key.json", PP.dump(dict(sheets=key, prints={i: print_of(S, i) for i in ids}, models=models)))
    PP.put(f / "ANSWERS.md", ASK + "".join(f"- sheet {k}: \n" for k in key))
    for i in ids:
        move_sheet(S, effects[i], f / f"does_{i}.jpg")
    PP.put(f / "SECOND.md", SECOND.replace("{theirs}", "; above it, where there is one, the moment of another channel it takes its idea from" if any(kind(effects[i]) == "channel" for i in ids) else "") +
           "".join(f"{i} should show: {effects[i].get('what')}\n" + "".join(f"    the user then said: {x['words']}\n" for x in idea(S, i).get("said") or [] if x["words"]) for i in ids) + "\n## Answers\n\n" + "".join(f"- {i}: \n" for i in ids))
    for k in range(20):                                          # Windows: a virus scanner may still hold a picture
        try:
            f.rename(end)
            break
        except PermissionError:
            if k == 19:
                raise
            time.sleep(.5)
    return end, len(key)


RARE = "picked out, but so was the channel's own"


def read_round(f):
    """-> ({id: (ok, note, print)}, [what is missing])"""
    key = PP.jload(f / "key.json") or {}
    said_, does, miss, out = {}, {}, [], {}
    for m in re.finditer(r"(?mi)^\s*-\s*sheet\s+(\d+)\s*:\s*(\d+|none)\b\s*\|?\s*(.*)$", PP.text(f / "ANSWERS.md").split("## Answers", 1)[-1]):
        said_[m[1]] = m[2].lower(), m[3].strip()
    for m in re.finditer(r"(?mi)^\s*-\s*([A-Z]{1,3}\d{1,3}[a-z]?)\s*:\s*(yes|no)\b\s*\|?\s*(.*)$", PP.text(f / "SECOND.md").split("## Answers", 1)[-1]):
        does[m[1].upper()] = m[2].lower(), m[3].strip()
    late = [n for n, a in (key.get("sheets") or {}).items() if n not in said_ or len(said_[n][1].split()) < 4]
    miss += [f"{f.as_posix()}/ANSWERS.md: no answer with a sentence for sheet {', '.join(late)}"] if late else []
    late = [i for i in key.get("prints") or {} if i.upper() not in does or len(does[i.upper()][1].split()) < 4]
    miss += [f"{f.as_posix()}/SECOND.md: no answer with a sentence for {', '.join(late)}"] if late else []
    if miss:
        return {}, miss
    spot = {a["scene"]: said_[n][1] for n, a in key["sheets"].items() if a["scene"] and said_[n][0] == str(a["at"])}
    for i, pr in key["prints"].items():
        ok, note = does[i.upper()]
        if i in spot and f"own:{i}" not in spot:
            out[i] = (False, f"somebody saw that it is not of this channel: {spot[i]}", pr)
        elif ok != "yes":
            out[i] = (False, f"it does not do what was asked: {note}", pr)
        else:
            out[i] = (True, f"{RARE} {(key.get('models') or {}).get(i)}: {spot[i]}" if i in spot else note, pr)
    return out, []


def verdicts(style):
    """{id: (ok, note, print, round)}, the last one counts; [what is missing in a round nobody has finished]"""
    out, open_, later = {}, [], set()
    for f in reversed(rounds(style)):
        got, miss = read_round(f)
        ids = set((PP.jload(f / "key.json") or {}).get("prints") or {})
        if miss and ids - later:
            open_ += [(f, x) for x in miss]
        for i, v in got.items():
            out.setdefault(i, (*v, f.name))
        later |= ids
    return out, open_


def review_rows(kit, ids):
    """for the gate `review` -> rows: no verdict yet, sent back, or the user has not said yes"""
    v, open_ = verdicts(kit.style)
    waiting = {i for f, _ in open_ for i in (PP.jload(f / "key.json") or {}).get("prints") or {}}
    by, rows = {}, [x for _, x in open_]
    for i in ids:
        now = print_of(kit.style, i)
        if i not in v or v[i][2] != now:
            if i not in waiting:
                by.setdefault("nobody has looked whether it belongs to this kit (`run.py review`)" if i not in v else "it changed after its review: `run.py review` once more", []).append(i)
        elif not v[i][0]:
            rows.append(f"{i}: {v[i][1][:220]}")
        left = stand(kit.style, kit.effects[i])[0]
        if left:
            by.setdefault(left, []).append(i)
    return rows + [f"{', '.join(q)}: {k}" for k, q in by.items()]


def told(kit, ids):
    """for the report to the user"""
    v, L = verdicts(kit.style)[0], []
    for i in ids:
        d, q = kit.effects[i], idea(kit.style, i)
        yes = next((x["words"] for x in reversed(q.get("said") or []) if x["yes"]), "")
        L.append(f"- **{i} {ME.plain(d)}** is not an effect of the channel: {about(d)}." + (f" You said: \"{PP.cell(yes)[:120]}\"." if yes else "") +
                 ("" if not (v.get(i, (0,))[0] and any(rounds(kit.style))) else " A reviewer picked it out among the channel's own effects, and just so the channel's own one it is modelled on."
                  if v[i][1].startswith(RARE) else " A reviewer could not pick it out among the channel's own effects."))
    return L


# ----------------------------------------------------------------------------------- how somebody finds out that a kit can grow
IDEAS = [(r"chart|graph|curve|\bbars?\b", "a chart that draws itself while the voice gives the numbers"),
         (r"\bmaps?\b|globe|countr(?:y|ies)|\broute", "a map that flies to a place and draws the way there"),
         (r"versus|\bvs\b|compar|side by side", "two things side by side, compared point by point"),
         (r"timeline|calendar|year (?:by|to) year|\beras?\b", "a timeline that travels from year to year"),
         (r"count(?:s|er|down|ing)|ticks|odometer", "a number that counts up or down to its value"),
         (r"rank|\btiers?\b|podium|bracket|leaderboard|\btop \d", "a ranking that fills up place by place"),
         (r"explod|cutaway|cut open|taken apart|\binside\b", "an object taken apart, every piece with its name"),
         (r"\bweb\b|network|\btree\b|diagram|connect", "who is linked to whom, drawn line by line"),
         (r"\bsizes?\b.*(?:compar|beside)|size_|\bscale of\b", "sizes lined up from small to huge"),
         (r"crowd|pictogram|out of (?:ten|10|100)|hundred", "a crowd of small figures that shows a share, like 9 out of 10"),
         (r"\bchat|messages?\b|comments?\b|\bposts?\b", "messages that come in one after the other"),
         (r"\bsteps?\b|\blist\b|checklist|point by point", "a list that builds point by point")]


def missing(style, reap, n=3):
    """what other channels often have and this kit does not, in words a person would use. A proposal by the words of its effects: the agent looks at the sheet"""
    eff, built, _, _ = ME.stock(style, reap)
    have = " \n".join(f"{ME.plain(eff[i])} {eff[i].get('what') or ''} {eff[i].get('trigger') or ''}" for i in built).lower()
    return [say for rx, say in IDEAS if not re.search(rx, have)][:n]


def invite(style, reap, run, kit, when="kit", ideas=True):
    """the block for the agent that tells the user how their kit gets effects its channel never had. when: kit (just finished), film (its first video), asked"""
    n = len(ME.stock(style, reap)[1])
    first = {"kit": f"Your kit is ready, with {n} effects. Want one it doesn't have?", "film": "Was there something you missed in this video? Your kit can get new effects.", "asked": f"Your kit holds {n} effects, and you can add as many as you like."}[when]
    L = [{"asked": "THE USER WANTS TO KNOW HOW THEIR KIT GROWS. Answer in their own language:"}.get(when, "TELL THE USER, in the same message and in their own language, that this kit can grow:"),
         f"  Say: \"{first} Send me a channel or a video you like, a picture, or just describe what you want to see, and I make it in your kit's style. You see drafts first, and nothing joins the kit before you say yes.\""]
    got = missing(style, reap) if ideas else []
    if got:
        L.append("  They have no idea what to ask for? This kit has nothing yet like: " + "; ".join(got) + f". Look at {Path(style).as_posix()}/kit_sheet.jpg first, and name only what fits their subject.")
    return L + [f"  Their words: {run} idea --dir {kit} \"what it should show, and what happens\"", f"  A channel or a video: {run} idea --dir {kit} --from LINK", f"  A picture or a clip: {run} idea --dir {kit} \"what they mean by it\" --picture FILE"]


def lines(st, style, S):
    """where every open one stands, for `run.py idea` alone"""
    L = []
    for d in open_ones(st, style):
        left, do = stand(style, d, S)
        v = verdicts(style)[0].get(d["id"])
        if not left and (not v or v[2] != print_of(style, d["id"])):
            left, do = "the user has said yes; nobody has looked yet whether it belongs to this kit", f"{S}/run.py review"
        elif not left and not v[0]:
            left, do = v[1], "change it, prove it, show it"
        L += [f"  {d['id']} {ME.plain(d)}: {about(d)}", f"      {left or 'done: `run.py finish` closes the update'}"] + ([f"      next: {do}"] if do else [])
    return L
