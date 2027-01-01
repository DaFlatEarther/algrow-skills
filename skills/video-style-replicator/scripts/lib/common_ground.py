"""common_ground.py - what the videos of a channel have in common in their editing, their sound and in what they show for their words, as spreads, and our film beside them

    analyze.py common measure --out reap [VIDEO ...] [--quick] [--no-words]     6 to 12 whole videos, oldest first (none named: those in reap/) -> reap/common/NAME.json. A minute for 5 minutes of video
    analyze.py common pairs NAME [0-60 300-360 ...] --out reap                  phrase by phrase: strips to read (NAME_1.jpg), the phrases (NAME.phrases.txt), the lines to fill in (NAME.rows)
    analyze.py common page --out reap --style style                             the spreads -> style/fingerprint.json ("common") and `## Common ground` in DNA.md, which every writer reads
    analyze.py common film FILM --style style [--words build/words.json]        our film as the last column. `run.py review` does it by itself

A number is common when 9 of 10 videos have it; what is written down is the narrowest spread that holds 9 of 10 of them, never one number. Half of the videos: often. One or two: left out.
Two groups of videos with nothing between them are a change of manner: the newer group counts, never the average. A number that jumps from video to video belongs to the subject: no rule.
Our film may lie outside in one or two numbers. From three on it is a REMARK with the largest gap first. Never a stop: this file knows no rule of any channel, only what it measured on this one."""
import argparse
import json
import math
import re
import statistics
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
HEAD, WORDS = "## Common ground", "### In words"
MOST, FEW, MANY = .9, 3, 12                      # share of the videos that makes a number common; so many numbers outside make a remark; so many of them are told in full

OURS = 25.0                                      # dB under the voice, as heard: so far down the mixer may set the music, whatever the channel does


# ---------------------------------------------------------------------------------------------------- the numbers
def _at(name, i=None, f=1.0):
    def get(r):
        v = (r.get("table") or {}).get(name)
        v = v if i is None or v is None else v[i]
        return None if v is None else round(float(v) * f, 2)
    return get


def _sound(name):
    return lambda r: (r.get("sound") or {}).get(name)


def _count(name):
    return lambda r: (r.get("sounds") or {}).get(name)


def _lights(r):
    return round(60 * len(r["lights"]) / r["seconds"], 2) if "lights" in r else None


def _place(r):
    p = r.get("places")
    return None if p is None else round(r["seconds"] / max(len(x["moments"]) for x in p), 1) if p else None


def _tail(r):
    w = r.get("words")
    return round(r["seconds"] - w[-1][2], 1) if w else None


def _phrases(k):
    return lambda r: (r.get("phrases") or {}).get(k)


# key: (what it is, unit, where it stands, smallest amount that counts, floor of a habit or None, too little -> do, too much -> do). `~` before the name: a twin of another one, shown but not counted
S = "s"
NUMBERS = {
    "cuts": ("cuts a minute", "", _at("cuts a minute"), 1, None, "give each noun its own picture", "let pictures stand until their words are over"),
    "shot": ("~the middle picture stands", S, _at("shot length 10/50/90 %", 1), .2, None, "", ""),
    "uneven": ("unevenness of the lengths (spread / mean)", "", _at("spread of length (sd/mean)"), .1, None, "quick rows where the voice lists, one long place where something happens", "fewer extremes"),
    "long": ("time in pictures over 5 s", "%", _at("share of time in shots over 5 s", None, 100), 3, None, "stay in one place and let things come into it", "cut inside the long ones"),
    "rows": ("rows of 3 or more pictures under 1.3 s, a minute", "", _at("rows of 3+ shots under 1.3 s a minute"), .2, .3, "a quick row where the voice lists", "fewer quick rows"),
    "things": ("things that come in while a picture stands, a minute", "", _at("things that come in inside a shot, a minute"), 2, None, "add things inside a picture, on their word", "let some pictures stand alone"),
    "in_long": ("in pictures over 5 s: a new thing every", S, _at("things in shots over 5 s, one every s"), .4, None, "fewer things in the long ones", "something new more often in the long ones"),
    "stands": ("3 s or more without a cut or anything new, a minute", "", _at("stands of 3 s+ without anything new, a minute"), .5, .5, "let a picture work alone now and then", "too many moments in which nothing happens"),
    "hard": ("changes that are a plain cut", "%", _at("share of hard cuts", None, 100), 3, None, "more plain cuts", "it mixes and wipes more often"),
    "push": ("camera goes in", "% of the pictures", _at("camera: push/pull/still/slide", 0, 100), 6, None, "more pictures that come nearer", "fewer pictures that come nearer"),
    "pull": ("camera goes out", "% of the pictures", _at("camera: push/pull/still/slide", 1, 100), 5, None, "some pictures that open up", "fewer that open up"),
    "still": ("camera stands", "% of the pictures", _at("camera: push/pull/still/slide", 2, 100), 6, None, "let some stand still", "more pictures move"),
    "speed": ("speed of a move, % of the size a second", "", _at("speed of push or pull, % a s, 10/50/90", 1), .4, None, "faster moves", "slower moves"),
    "flights": ("fast moves of the camera inside a picture, a minute", "", _at("fast flights inside a shot, a minute"), .4, .5, "a fast move to the thing that is named", "fewer fast moves"),
    "closer": ("a closer cut on the same picture, a minute", "", _at("closer cut on the same picture, a minute"), .3, .3, "cut closer on the same picture", "fewer closer cuts"),
    "back": ("pictures that were there before", "%", _at("shots whose picture was there before, share", None, 100), 3, 3, "let earlier pictures come back, changed", "fewer returns"),
    "place": ("the place that comes back most, one return every", S, _place, 8, 0, "it returns too often", "it returns too rarely"),
    "lights": ("a thing lights up in a strong colour and cools down, a minute", "", _lights, .4, .4, "colour a thing in its own shape on its word", "fewer things that light up"),
    "text": ("texts that arrive, a minute", "", _at("texts that arrive inside the shot, a minute"), 1, .5, "", ""),
    "text_h": ("height of an arriving text, % of the picture", "", _at("height of arriving text, % of the picture", 1), 1, None, "larger words", "smaller words"),
    "light": ("light of the picture, 0 to 255", "", _at("light 10/50/90 (0 to 255)", 1), 10, None, "brighter pictures", "darker pictures"),
    "colour": ("strength of the colours, 0 to 255", "", _at("colour strength 10/50/90", 1), 5, None, "stronger colours", "calmer colours"),
    "grey": ("pictures without colour", "%", _at("shots without colour, share", None, 100), 4, 4, "", ""),
    "dims": ("a picture goes dark while it stands, a minute", "", _at("picture goes dark while it stays, a minute"), .3, .3, "", ""),
    "start_cuts": ("cuts a minute in the first 10 s", "", _at("cuts a minute: first 10 s / 10 to 30 s / rest", 0), 6, None, "a quicker opening", "a calmer opening"),
    "start_things": ("things that come in, a minute, first 10 s", "", _at("things a minute: first 10 s / 10 to 30 s / rest", 0), 6, None, "more happens at once", "less at once"),
    "after_cuts": ("cuts a minute from 10 to 30 s", "", _at("cuts a minute: first 10 s / 10 to 30 s / rest", 1), 6, None, "", ""),
    "last": ("the last picture stands", S, _at("last shot s"), 1, None, "let the last picture stand", "end sooner"),
    "tail": ("picture and sound after the last word", S, _tail, 1, None, "the end needs its seconds without a voice", "end sooner after the last word"),
    "words": ("words a minute", "", _at("words a minute"), 8, None, "", ""),
    "pauses": ("the voice is silent", "% of the time", _at("pauses over 0.25 s, share of time", None, 100), 2, None, "more air between the sentences", "less air"),
    "halts": ("the voice stops for 0.8 s or more, a minute", "", _phrases("halts"), .3, .5, "let the voice stop where the picture answers", "fewer long stops of the voice"),
    "on_cut": ("sentences that begin with a cut", "%", _at("sentence starts with a cut, share", None, 100), 6, None, "more sentences begin with a new picture", "more cuts inside the sentences"),
    "in_word": ("cuts in the middle of a word", "%", _at("cuts in the middle of a word, share", None, 100), 4, None, "", "cut between the words"),
    "lead": ("the cut comes before its word", S, _at("cut minus start of the next word, ms", 1, -.001), .04, None, "cut a little earlier", "cut a little later"),
    "per_picture": ("~words in a picture", "", _at("words in a shot 10/50/90", 1), 1, None, "", ""),
    "phrase": ("words in a phrase", "", _phrases("words"), 1, None, "longer phrases", "shorter phrases"),
    "on_phrase": ("phrases that begin with something new to see", "%", _phrases("change"), 6, None, "a new picture or thing on the first word of a phrase", "more phrases that stay on their picture"),
    "music": ("music under the voice", "dB", _sound("music"), 2, None, "louder than the channel: the voice stays on top", "the music is too far away"),
    "pieces": ("pieces of music a minute", "", _sound("pieces"), .4, None, "a piece for each idea", "fewer pieces"),
    "stops": ("music that stops dead, a minute", "", _sound("stops"), .3, .3, "stop the music on the word that turns", "fewer stops"),
    "without": ("time without music", "%", _sound("without"), 3, 3, "leave more to the voice alone", "less silence"),
    "air": ("moments in which nothing is heard, a minute", "", _sound("air"), .5, .5, "", ""),
    "fx10": ("sounds a minute, first 10 s", "", _count("first10"), 6, None, "more small sounds at the start", "fewer sounds at the start"),
    "fx40": ("sounds a minute, first 40 s", "", _count("first40"), 4, None, "more small sounds at the start", "fewer sounds at the start"),
    "fx": ("sounds a minute, later", "", _count("later"), 3, None, "more sounds on what lands", "keep the sounds of what lands or breaks, leave the rest silent"),
}
SHOWS = dict(W="this very word", X="an example", R="the result or the proof", V="a comparison of sizes", J="a joke as answer", K="the opposite of the words", M="a figure of speech taken literally", O="nothing new")
SAYS = {"N": "names a thing", "#": "a number", "C": "a comparison", "L": "a claim", "A": "an aside", "S": "a set-up", "P": "a punch line", "B": "a bridge"}
SMILE = "wps0"


# ---------------------------------------------------------------------------------------------------- small helpers
def _j(p, d=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return d


def _w(p, x):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(x, ensure_ascii=False), encoding="utf-8")


def words_of(p):
    """any of the forms a word list has here -> [[word, start, end], ...] or None"""
    W = p if isinstance(p, (list, dict)) else _j(p) if p and Path(p).is_file() else None
    W = W.get("words") if isinstance(W, dict) else W
    return [[str(w.get("word") or w.get("w") or "").strip(), float(w["start"]), float(w["end"])] if isinstance(w, dict) else [str(w[0]).strip(), float(w[1]), float(w[2])] for w in W] if W else None


def n(x, unit=""):
    """a number as one says it"""
    x = 0.0 if abs(x) < 1e-9 else x
    s = f"{x:.0f}" if abs(x) >= 20 or abs(x - round(x)) < .005 else f"{x:.1f}" if abs(x) >= 2 else f"{x:.2f}".rstrip("0")
    return s + (f" {unit}" if unit else "")


SMALL_WORDS = {"and", "but", "so", "because", "that", "which", "who", "to", "for", "with", "if", "when", "while", "or", "as", "by", "in", "on", "from"}


def phrases(W):
    """[[word, start, end], ...] -> the phrases as they are spoken: 4 to 11 words, a stop, a comma or a breath ends one"""
    P, cur = [], []
    for w, nx in zip(W, [*W[1:], None]):
        cur.append(w)
        end = re.search(r"[.?!]['\"]?$", w[0]) and not re.match(r"^(\$?\d+\.|Mr\.|Dr\.|U\.S\.|St\.)$", w[0])
        if end or w[0][-1:] in ",;:" and len(cur) >= 4 or (nx[1] - w[2] if nx else 9) > .45 or len(cur) >= 11 and nx and nx[0].lower() in SMALL_WORDS:
            P.append(cur)
            cur = []
    Q = []
    for p in P:                                                          # one or two left-over words go with the phrase before
        if Q and len(p) <= 2 and not re.search(r"[.?!]$", Q[-1][-1][0]) and p[0][1] - Q[-1][-1][2] < .3:
            Q[-1] = Q[-1] + p
        else:
            Q.append(p)
    return Q


def phrase_numbers(W, changes):
    """how many words, and how many phrases begin with something new to see (from 0.3 s before to 0.1 s after the first word), beside what any word would have by chance"""
    P = phrases(W)
    if not P:
        return {}
    near = lambda t: any(-.3 <= c - t <= .1 for c in changes)            # noqa: E731
    rest = [w[1] for p in P for w in p[1:]]
    return dict(words=statistics.median(len(p) for p in P), halts=round(60 * sum(b[1] - a[2] >= .8 for a, b in zip(W, W[1:])) / max(1, W[-1][2] - W[0][1]), 1), change=round(100 * sum(near(p[0][1]) for p in P) / len(P)), chance=round(100 * sum(map(near, rest)) / max(1, len(rest))), n=len(P))


# ---------------------------------------------------------------------------------------------------- 1. measure
def one(video, out, quick=False, words=None):
    """one video -> its record, kept in `out`"""
    import priority
    priority.apply()
    import edit_numbers
    import sound_dna
    video, out = Path(video), Path(out)
    f, W = out / f"{video.stem}.json", words_of(words)
    r = _j(f) or {}
    if not r.get("cuts") or r.get("quick") and not quick or (W and not r.get("words")):
        r = {**r, **edit_numbers.numbers(video, W, quick)}
    if W:
        r["words"] = W
    if "sound" not in r:
        try:
            r["sound"] = {k: v for k, v in sound_dna.measure(video).items() if k != "at"}
        except Exception as e:                                           # noqa: BLE001  a video without sound has its editing all the same
            r["sound"] = dict(seen=False, why=str(e)[:120])
    r["name"] = video.stem
    r["phrases"] = phrase_numbers(r["words"], r["cuts"] + [x["t"] for x in r["arrivals"]]) if r.get("words") else {}
    _w(f, r)
    return r


def _age(x):
    """a date, or `3 months ago` -> a number that grows with time; None when nobody knows"""
    x = str(x or "")
    if m := re.match(r"(\d{4})-?(\d\d)-?(\d\d)", x):
        return int(m[1]) * 372 + int(m[2]) * 31 + int(m[3])
    if m := re.match(r"(\d+)\s*(day|week|month|year)", x):
        return -int(m[1]) * dict(day=1, week=7, month=31, year=372)[m[2]]
    return None


def files(reap, named=()):
    """whole videos, oldest first: those named, in that order; else those of the reap (a small copy is enough), by their dates -> [paths], is the order known"""
    if named:
        return [Path(v) for v in named], True
    reap, have = Path(reap), {}
    for f in [*sorted((reap / "full").glob("*.mp4")), *sorted((reap / "sweep").glob("*.mp4"))]:
        i = re.sub(r"_0$", "", f.stem)
        if "__" not in f.stem and not re.search(r"_\d+$", i):            # pieces of a long video say nothing about its beginning or its end
            have[i] = f                                                  # the small copy wins: it is read four times faster
    V = {}
    for p in ("start.json", "picks.json", "sweep.json"):
        d = _j(reap / p) or []
        for v in (d.get("videos") or d.get("picks") or []) if isinstance(d, dict) else d:
            if isinstance(v, dict) and v.get("id"):
                V.setdefault(v["id"], _age(v.get("upload_date") or v.get("published")))
    known = bool(have) and all(V.get(i) is not None for i in have)
    return [have[i] for i in (sorted(have, key=V.get) if known else have)], known


def cmd_measure(a):
    import host
    import priority
    host.end_with_it()
    F, known = files(a.out, a.videos)
    if not F:
        sys.exit(f"no whole video in {a.out}/full or {a.out}/sweep: name the files, oldest first")
    out, heard = Path(a.out) / "common", {}
    out.mkdir(parents=True, exist_ok=True)
    for p in (Path(a.out) / "said").glob("V*.json"):                      # the words `channel said` has read already
        if (d := _j(p)) and d.get("video"):
            heard[d["video"]] = d
    for f in F:
        w = out / f"{f.stem}.words.json"
        if a.words and (Path(a.words) / f"{f.stem}.json").is_file():
            _w(w, words_of(Path(a.words) / f"{f.stem}.json"))
        elif not w.is_file() and (d := heard.get(re.sub(r"_0$", "", f.stem))):
            _w(w, d["words"])
    _w(out / "order.json", dict(names=[f.stem for f in F], known=known, files={f.stem: str(f.resolve()) for f in F}))
    todo = [f for f in F if not (r := _j(out / f"{f.stem}.json")) or "sound" not in r]
    print(f"{len(F)} videos, {len(F) - len(todo)} read before", flush=True)
    import common_ground as me                                           # under its own name: a helper process has to find it again
    with ProcessPoolExecutor(max(1, min(3, priority.jobs() // 2))) as ex:
        for f, x in [(f, ex.submit(me.one, f, out, a.quick, out / f"{f.stem}.words.json")) for f in todo]:
            try:
                r = x.result()
                print(f"{f.stem}: {len(r['cuts'])} cuts in {r['seconds'] / 60:.1f} min", flush=True)
            except Exception as e:                                       # noqa: BLE001  one broken file must not cost the others
                print(f"{f.stem}: NOT READ, {type(e).__name__}: {str(e)[:160]}", flush=True)
    if not a.no_words:                                                   # last: the slow part. Without it only the numbers that need words are missing
        import said_seen
        for f in F:
            if not (out / f"{f.stem}.words.json").is_file():
                try:
                    _w(out / f"{f.stem}.words.json", said_seen._words(f, a.whisper_model, None)[0])
                except (Exception, SystemExit) as e:                     # noqa: BLE001
                    print(f"no words of {f.stem}: {str(e)[:120]}", flush=True)
                    break
    import edit_numbers
    for f in F:                                                          # the words came later than the pictures: only the table is made again
        r, W = _j(out / f"{f.stem}.json"), words_of(out / f"{f.stem}.words.json")
        if r and r.get("cuts") and W and not r.get("words"):
            r.update(words=W, table=edit_numbers.table(r, W), phrases=phrase_numbers(W, r["cuts"] + [x["t"] for x in r["arrivals"]]))
            _w(out / f"{f.stem}.json", r)
    if len(F) < 6:
        print(f"NOTE {len(F)} videos only. 6 to 12 whole ones of the look you copy, its newest two and its oldest two among them, tell a habit from a chance: `channel start --out {a.out} --more {6 - len(F)}`")
    if not known:
        print("NOTE nobody knows their dates: name the files, oldest first, or a change of manner cannot be seen")
    print(f"next: `common pairs NAME --out {a.out}` for two of them, then `common page --out {a.out} --style style`")


def behind(out):
    """measured in a process of its own while the list is written"""
    import host
    host.owner()                                                         # this command ends at once: the one it starts learns from here whose it is
    log = open(Path(out) / "common.log", "w", encoding="utf-8")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    return subprocess.Popen([sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "measure", "--out", str(out)], stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=flags)


# ---------------------------------------------------------------------------------------------------- 2. words against pictures
def cmd_pairs(a):
    """strips: one picture every half second (a picture that stands is skipped up to 1.5 s), red time = it changed, #n = phrase n begins here"""
    import textwrap

    from PIL import Image, ImageDraw, ImageFont
    out = Path(a.out) / "common"
    order = _j(out / "order.json") or {}
    r, src = _j(out / f"{a.name}.json"), (order.get("files") or {}).get(a.name)
    if not r or not r.get("words") or not src:
        sys.exit(f"{a.name}: measure it first, with its words (`common measure`). There are: {' '.join(order.get('names') or [])}")
    ends = [tuple(map(float, x.split("-"))) for x in a.spans] or [(0, r["seconds"])]
    P = [(k, p) for k, p in enumerate(phrases(r["words"]), 1) if any(s <= p[0][1] < e for s, e in ends)]
    first = {(p[0][1], p[0][0]): k for k, p in P}
    try:
        ft, fb = ImageFont.truetype("arial.ttf", 15), ImageFont.truetype("arialbd.ttf", 15)
    except OSError:
        ft = fb = ImageFont.load_default()
    W, H, C, T, cells, cuts = 284, 160, 9, 48, [], r["cuts"] + [x["t"] for x in r["arrivals"]]
    for s, e in ends:
        s, e = max(0, min([p[0][1] for _, p in P if s <= p[0][1] < e] or [s]) - .6), min(e + 1, r["seconds"])
        raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{s:.2f}", "-t", f"{e - s:.2f}", "-i", src, "-an", "-vf", f"fps=2,scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             stdin=subprocess.DEVNULL, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        shown = -9
        for k in range(len(raw) // (W * H * 3)):
            t = s + k / 2
            new = any(t - .5 < c <= t for c in cuts)
            if new or t - shown >= 1.5:
                cells.append([t, Image.frombytes("RGB", (W, H), raw[k * W * H * 3:(k + 1) * W * H * 3]), new])
                shown = t
        cells.append([e, None, False])
    pages, page = 0, C * 9
    real = [(c, cells[k + 1][0]) for k, c in enumerate(cells[:-1]) if c[1]]
    for k in range(0, len(real), page):
        part = real[k:k + page]
        im = Image.new("RGB", (C * W, -(-len(part) // C) * (H + T)), "white")
        d = ImageDraw.Draw(im)
        for i, ((t, pic, new), to) in enumerate(part):
            x, y = i % C * W, i // C * (H + T)
            said = " ".join((f"#{first[(w[1], w[0])]} " if (w[1], w[0]) in first else "") + w[0] for w in r["words"] if t <= w[1] < to)
            d.text((x + 3, y + 1), f"{int(t // 60)}:{t % 60:04.1f}", font=fb, fill=(210, 0, 0) if new else (120, 120, 120))
            for q, line in enumerate(textwrap.wrap(said, 34)[:3]):
                d.text((x + (48 if q == 0 else 3), y + 1 + q * 15), line, font=ft, fill=(0, 0, 0))
            im.paste(pic, (x, y + T))
        pages += 1
        im.save(out / f"{a.name}_{pages}.jpg", quality=80)
    (out / f"{a.name}.phrases.txt").write_text("\n".join(f"{k} | {int(p[0][1] // 60)}:{p[0][1] % 60:04.1f} | {' '.join(w[0] for w in p)}" for k, p in P) + "\n", encoding="utf-8")
    print(f"{len(P)} phrases, {pages} strips: {(out / a.name).as_posix()}_1.jpg ... Read the strips, never the text alone, then write {out.as_posix()}/{a.name}.rows, one line a phrase "
          "(references/common-ground.md says the letters):\n  number | what the words do N#CLASPB | what is seen | what it shows WXRVJKMO | the word it hangs on or - | what changes | who carries the smile w p s 0 or - | 1 if the picture tells more than the voice")


def rows(f):
    """the hand-written lines of one video -> shares in %, {} without them"""
    L = [[x.strip() for x in line.split("|")] for line in Path(f).read_text(encoding="utf-8").splitlines() if re.match(r"\s*\d+\s*\|", line)] if Path(f).is_file() else []
    bad = [x[0] for x in L if len(x) != 8 or x[1] not in SAYS or x[3] not in SHOWS]
    if bad:
        print(f"{Path(f).name}: lines {' '.join(bad[:12])} have another form (8 parts, known letters): left out")
    L = [x for x in L if x[0] not in bad]
    if len(L) < 20:
        return {}
    pc = lambda g: round(100 * sum(map(g, L)) / len(L))                   # noqa: E731
    return {"phrases read": len(L), **{f"shows {v}": pc(lambda x, k=k: x[3] == k) for k, v in SHOWS.items()}, "the picture tells more than the voice": pc(lambda x: x[7] == "1"),
            "the picture does not obey the words": pc(lambda x: x[3] in "JKM"), "a smile is meant": pc(lambda x: x[6] != "-"), "of the numbers, shown as a size": round(100 * sum(x[3] in "VR" for x in L if x[1] == "#") / max(1, sum(x[1] == "#" for x in L)))}


# ---------------------------------------------------------------------------------------------------- 3. the spreads
def spread(v, share=MOST):
    """the narrowest stretch that holds 9 of 10 of the values"""
    v, k = sorted(v), max(1, math.ceil(share * len(v) - 1e-9))
    return min(((v[i], v[i + k - 1]) for i in range(len(v) - k + 1)), key=lambda x: x[1] - x[0])


def manner(cols):
    """cols {key: [value per video, oldest first]} -> how many of the oldest videos are cut in another manner: many numbers in two groups with nothing between them, at one and the same place. Else 0"""
    N = max((len(v) for v in cols.values()), default=0)
    if N < 8:                                                            # with fewer a clean split of some number is chance
        return 0, []
    best = (0, [], 0)
    for k in range(3, N - 2):
        apart, gap = [], 0.0
        for key, v in cols.items():
            old, new = [x for x in v[:k] if x is not None], [x for x in v[k:] if x is not None]
            if len(old) >= 3 and len(new) >= 3 and (min(old) > max(new) or max(old) < min(new)):
                apart.append(key)
                gap += max(min(old) - max(new), min(new) - max(old)) / (max(old + new) - min(old + new) or 1)
        chance = 2 * len(cols) / math.comb(N, k)
        if len(apart) >= max(2, 3 * chance) and any(x in apart for x in ("cuts", "long", "words", "things")) and (len(apart), gap) > (len(best[1]), best[2]):
            best = (k, apart, gap)
    return best[:2]


def judge(v, small, floor):
    """values of the videos -> (class, low, high): common | often | rare | varies"""
    v = [x for x in v if x is not None]
    if floor is not None and floor > 0:
        k = sum(x >= floor for x in v) / len(v)
        if k < MOST:
            on = [x for x in v if x >= floor]
            return ("often", min(on), max(on)) if k >= .5 else ("rare", min(on, default=0), max(on, default=0))
    lo, hi = spread(v)
    return ("varies" if (abs(hi) + small) / (abs(lo) + small) > 3 and hi - lo > 3 * small else "common", lo, hi)


def study(R, hand=None, known=True):
    """[records, oldest first] -> everything the kit keeps"""
    names = [r["name"] for r in R]
    cols = {k: [d[2](r) for r in R] for k, d in NUMBERS.items()}
    cols = {k: v for k, v in cols.items() if sum(x is not None for x in v) >= max(2, len(R) / 2)}
    old, apart = manner({k: v for k, v in cols.items() if not NUMBERS[k][0].startswith("~")}) if known else (0, [])
    out = {}
    for k, v in cols.items():
        cls, lo, hi = judge(v[old:], *NUMBERS[k][3:5]) if sum(x is not None for x in v[old:]) >= 2 else ("varies", 0, 0)
        out[k] = dict(what=NUMBERS[k][0].lstrip("~"), unit=NUMBERS[k][1], cls=cls, low=lo, high=hi, each=v)
    H = {k: hand[k] for k in names if (hand or {}).get(k)}
    said = {k: [min(x[k] for x in H.values()), max(x[k] for x in H.values())] for k in next(iter(H.values()))} if H else {}
    return dict(videos=names, known=known, older_manner=old, apart=apart, numbers=out, said=said, read=list(H))


def table_md(C):
    L = [f"| | {' | '.join(x[:6] for x in C['videos'])} | spread |", "|" + "---|" * (len(C["videos"]) + 2)]
    return "\n".join(L + [f"| {v['what']}{', ' + v['unit'] if v['unit'] else ''} | {' | '.join('' if x is None else n(x) for x in v['each'])} | {v['cls']} {n(v['low'])} to {n(v['high'])} |" for v in C["numbers"].values()]) + "\n"


def lines(C):
    """what a writer reads"""
    N, old = len(C["videos"]), C["older_manner"]
    pick = lambda c: [v for v in C["numbers"].values() if v["cls"] == c]                              # noqa: E731
    say = lambda v: f"{v['what']}: {n(v['low'])} to {n(v['high'], v['unit'])}"                       # noqa: E731
    L = [f"{N} whole videos" + (", oldest to newest." if C["known"] else ", their order is not known.")]
    if old:
        w = [C["numbers"][k] for k in C["apart"][:3]]
        L[0] += (f" The newest {N - old} are made in another manner than the {old} before them ("
                 + "; ".join(f"{x['what']} {n(min(y for y in x['each'][old:] if y is not None))} to {n(max(y for y in x['each'][old:] if y is not None), x['unit'])}, before {n(min(y for y in x['each'][:old] if y is not None))} to {n(max(y for y in x['each'][:old] if y is not None), x['unit'])}" for x in w)
                 + "): only the newest count here.")
    L += ["Move freely inside a spread; the middle is no target. One or two numbers outside are fine. Three or more, and a viewer feels another channel: the largest gap first.", "",
          "**In nearly every video**", *(f"- {say(v)}" for v in pick("common"))]
    for c, t in (("often", "**In half of them or more, not in all**"), ("rare", "**In a few only, no habit of the channel**")):
        if pick(c):
            L += ["", t + ": " + "; ".join(say(v) if c == "often" else v["what"] for v in pick(c)) + "."]
    if pick("varies"):
        L += ["", "**Goes with the subject, no rule**: " + "; ".join(v["what"] for v in pick("varies")) + "."]
    if C["said"]:
        L += ["", f"**What a phrase gets to see** (read phrase by phrase in {len(C['read'])} videos, lowest and highest)"]
        L += [f"- {k}: {a} to {b} %" for k, (a, b) in C["said"].items() if k != "phrases read" and b >= 5]
    return L


TODO = ["- phrases with nothing to show: TODO: which ones, how long, what stands there",
        "- what the picture tells and the voice leaves out: TODO",
        "- when the picture does not obey the words: TODO: on which kind of line (or `never`)",
        "- a number becomes: TODO: a size beside what, or only a figure",
        "- sounds lie on: TODO: which events; and stay silent on: TODO",
        "- it never does: TODO"]


def into_dna(text, C):
    """DNA.md with its section written again; what people wrote under `### In words` stays"""
    m = re.search(r"(?ms)^## Common ground\b.*?(?=^##\s|\Z)", text)
    own = m[0].split(WORDS, 1)[1].strip() if m and WORDS in m[0] else "\n".join(TODO)
    new = "\n".join([HEAD, "", "<!-- the numbers are written by `analyze.py common page`; your own lines stand under `In words` and stay -->", *lines(C), "", WORDS, "", own, "", ""])
    return text[:m.start()] + new + text[m.end():] if m else text.rstrip() + "\n\n" + new


def records(out):
    out = Path(out)
    order = _j(out / "order.json") or {}
    names = order.get("names") or sorted(p.stem for p in out.glob("*.json") if not re.search(r"\.(words|heard)$|^(order|sounds)$", p.stem))
    R, S_ = [], _j(out / "sounds.json") or {}
    for k in names:
        r = _j(out / f"{k}.json")
        if r and r.get("cuts") is not None:
            R.append(dict(r, name=k, sounds=S_.get(k)))
    return R, bool(order.get("known"))


def cmd_page(a):
    out, style = Path(a.out) / "common", Path(a.style)
    R, known = records(out)
    if len(R) < 2:
        sys.exit(f"{len(R)} videos are measured in {out}: `common measure` first")
    C = study(R, {r["name"]: rows(out / f"{r['name']}.rows") for r in R}, known)
    f = style / "fingerprint.json"
    d = _j(f) or {}
    d["common"] = C
    _w(f, d)
    (out / "TABLE.md").write_text(table_md(C), encoding="utf-8")
    p = style / "DNA.md"
    p.write_text(into_dna(p.read_text(encoding="utf-8") if p.is_file() else "", C), encoding="utf-8")
    k = [v["cls"] for v in C["numbers"].values()]
    print("\n".join(lines(C)))
    print(f"\n-> `{HEAD}` in {p.as_posix()}, {f.as_posix()}, every value in {(out / 'TABLE.md').as_posix()}: {k.count('common')} common, {k.count('often')} often, {k.count('rare')} rare, {k.count('varies')} with the subject"
          + (f". TODO lines wait under `{WORDS}`: what no number knows" if "TODO" in p.read_text(encoding="utf-8").split(HEAD)[1] else "")
          + ("" if C["said"] else ". Nobody has read phrases against pictures yet: `common pairs`"))


# ---------------------------------------------------------------------------------------------------- 4. our film beside them
def outside(r, C):
    """the common numbers in which this film lies outside, the largest gap first -> [(gap, key, value, low, high, do)], how many were compared"""
    out, seen = [], 0
    for k, v in (C.get("numbers") or {}).items():
        d = NUMBERS.get(k)
        x = d[2](r) if d and v["cls"] == "common" and not d[0].startswith("~") else None
        if x is None:
            continue
        seen += 1
        lo, hi, small = v["low"], v["high"], d[3]
        room = max(.1 * (hi - lo), small / 2)                            # measuring noise
        if lo - room <= x <= hi + room:
            continue
        if k == "music" and hi < x <= OURS:                              # the skill keeps the voice on top (R27): quieter than the channel is its own choice, no gap
            continue
        off = lo - x if x < lo else x - hi
        out.append((round(off / max(hi - lo, small * 2), 2), k, x, lo, hi, d[5] if x < lo else d[6]))      # in widths of the channel's own spread
    return sorted(out, reverse=True), seen


def say_film(r, C):
    """the lines for the maker. Remarks, never a stop"""
    L, seen = outside(r, C)
    if not seen:
        return ["common ground: nothing to compare"]
    row = lambda q: f"  {NUMBERS[q[1]][0]}: film {n(q[2], NUMBERS[q[1]][1])}, the channel {n(q[3])} to {n(q[4])}" + (f". {q[5][0].upper()}{q[5][1:]}" if q[5] else "")      # noqa: E731
    if len(L) < FEW:
        return [f"common ground: {seen - len(L)} of {seen} numbers inside what the channel's videos share" + (f", {len(L)} outside: fine" if L else ""), *map(row, L)]
    return [f"REMARK common ground: {len(L)} of {seen} numbers lie outside what the channel's videos share. A viewer feels that. The largest gap first; what the story asks for may stay (nothing is stopped by this):", *map(row, L[:MANY]),
            *(["  and a little: " + "; ".join(NUMBERS[q[1]][0] for q in L[MANY:])] if L[MANY:] else [])]


def film(video, C, words=None, mix=None, quick=True):
    """our film, read by the same eye"""
    import edit_numbers
    import sound_dna
    W = words_of(words)
    r = edit_numbers.numbers(video, W, quick)
    r["words"], r["phrases"] = W, phrase_numbers(W, r["cuts"] + [x["t"] for x in r["arrivals"]]) if W else {}
    try:
        r["sound"] = sound_dna.measure(video)
    except Exception as e:                                               # noqa: BLE001
        r["sound"] = dict(seen=False, why=str(e)[:100])
    m = _j(f"{mix}.sound.json") if mix else None
    r["sounds"] = (m or {}).get("budget")
    return r


def cmd_film(a):
    C = (_j(Path(a.style) / "fingerprint.json") or {}).get("common")
    if not C:
        print("common ground: this kit has none (`analyze.py common`)")
        return
    r = film(a.name, C, a.words, a.mix, not a.full)
    print("\n".join(say_film(r, C)))
    if a.save:
        _w(a.save, dict(film={k: d[2](r) for k, d in NUMBERS.items()}, outside=outside(r, C)[0]))


# ---------------------------------------------------------------------------------------------------- the sounds of a mix, part by part
def budget(cues, seconds, again=.6):
    """how many sounds a viewer hears as one gesture each, a minute: first 10 s, first 40 s, later. The same kind again within 0.6 s belongs to the gesture before"""
    import sound_runs
    last, G = {}, []
    for c in sorted(sound_runs.listed(list(cues)), key=lambda c: float(c[1])):
        k, t = sound_runs.kind(c[0]), float(c[1])
        if t - last.get(k, -9) >= again:
            G.append(t)
        last[k] = t
    per = lambda a, b: round(60 * sum(a <= t < b for t in G) / (b - a), 1) if b > a else None      # noqa: E731
    return dict(first10=per(0, min(10, seconds)), first40=per(0, min(40, seconds)), later=per(40, seconds) if seconds > 50 else None)


def budget_lines(cues, seconds, C=None):
    """what the mixer prints about them, beside the channel when its sounds were counted"""
    import sound_runs
    B, L = budget(cues, seconds), []
    for k, key, name in (("first10", "fx10", "first 10 s"), ("first40", "fx40", "first 40 s"), ("later", "fx", "later")):
        v = ((C or {}).get("numbers") or {}).get(key)
        if B[k] is not None:
            L.append(f"{name} {n(B[k])}" + (f" (the channel {n(v['low'])} to {n(v['high'])}{': fewer' if B[k] > v['high'] * 1.1 else ''})" if v and v["cls"] != "rare" else ""))
    out = ["sounds a minute, heard as one gesture each: " + ", ".join(L)] if L else []
    many = {}
    for c in sound_runs.listed(list(cues)):
        many.setdefault(sound_runs.kind(c[0]), set()).add(str(c[0]))
    many = {k: sorted(v) for k, v in many.items() if len(v) > 1}
    return out + (["one gesture, several recordings (the same thing keeps the same sound): " + "; ".join(f"{k} = {', '.join(v[:4])}" for k, v in list(many.items())[:6])] if many else [])


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else list(argv)
    ap = argparse.ArgumentParser(prog="analyze.py common", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    q = sp.add_parser("measure"); q.add_argument("videos", nargs="*"); q.add_argument("--out", required=True); q.add_argument("--words", help="folder with NAME.json = [[word, start, end], ...]")
    q.add_argument("--quick", action="store_true", help="no texts and returns: four times faster"); q.add_argument("--no-words", action="store_true"); q.add_argument("--whisper-model", default="small"); q.set_defaults(f=cmd_measure)
    q = sp.add_parser("pairs"); q.add_argument("name"); q.add_argument("spans", nargs="*", help="0-60 300-360: only these seconds"); q.add_argument("--out", required=True); q.set_defaults(f=cmd_pairs)
    q = sp.add_parser("page"); q.add_argument("--out", required=True); q.add_argument("--style", default="style"); q.set_defaults(f=cmd_page)
    q = sp.add_parser("film"); q.add_argument("name", metavar="FILM"); q.add_argument("--style", required=True); q.add_argument("--words"); q.add_argument("--mix"); q.add_argument("--full", action="store_true", help="with texts and returns")
    q.add_argument("--save"); q.set_defaults(f=cmd_film)
    a = ap.parse_args(argv)
    import priority
    priority.apply()
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
