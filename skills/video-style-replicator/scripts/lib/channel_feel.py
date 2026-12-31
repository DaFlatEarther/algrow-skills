"""channel_feel.py - was the channel understood, and does the plan move like it? Four things no sheet of effects shows:

    pace              pictures a minute. Film and channel are counted by the same eye (first_look.py's cuts), before and after the render
    word and picture  why each picture stands on its words: `channel said` puts them side by side, DNA.md says it with real lines
    new ideas         a film that only uses the effects of the kit is a copy with another subject: scenes of its own are counted too
    editing           which of ten ways of cutting the channel uses, how often, and whether the plan uses them (references/cuts-that-carry.md)
    running object    the one thing that carries the film and comes back changed (a sum that shrinks, a line of years, a road with stages), or none

Used by pack_gates.py (the list), shotbook.py (the plan) and fingerprint.py (the finished film)."""
import re
from pathlib import Path

NEW = 2.0                    # new effects a minute a film needs beside those of the kit: with the kit alone it looks like the channel's old videos with other words
EVEN = .85                   # a film whose pictures all stand about as long as each other moves like a slide show: at least this share of the channel's lowest spread
UNEVEN = "the pictures all stand about as long as each other. Three to six quick ones in a row (0.8 to 1 s each) where the voice lists things, and one or two scenes of 6 to 12 s a minute in one place, with something happening every 2 s"
EDITS = ("acts", "row", "played", "stop", "back", "stays", "carries", "flight", "many", "closer")        # references/cuts-that-carry.md
NONE = re.compile(r"^\W*(none|no|without)\b", re.I)


def section(text, name):
    m = re.search(rf"(?ms)^##\s+{name}\b[^\n]*\n(.*?)(?=^##\s|\Z)", text or "", re.I)
    return m[1].strip() if m else None


def cuts(text):
    """`23 cuts a minute` in DNA.md -> 23.0"""
    m = re.search(r"(\d+(?:[.,]\d+)?) cuts (?:a|per) minute", text or "")
    return float(m[1].replace(",", ".")) if m else 0.0


def returns(text):
    """`- returns: every 35 s` under `## Running object` -> 35.0; 0 when the channel has none"""
    s = section(text, "Running object")
    m = re.search(r"every\s+(\d+(?:[.,]\d+)?)(?:\s*(?:to|-)\s*(\d+(?:[.,]\d+)?))?\s*s", s or "")
    return 0.0 if not m or NONE.match(s) else (float(m[1].replace(",", ".")) + float((m[2] or m[1]).replace(",", "."))) / 2


def hold(text):
    """`- hold: 1.5 s` under `## Ending`: how long the last picture stands after the last word; None when it was not measured"""
    m = re.search(r"hold:\s*(\d+(?:[.,]\d+)?)\s*s", section(text, "Ending") or "")
    return float(m[1].replace(",", ".")) if m else None


def edits(text):
    """`- acts: 2.9 a minute | ...` under `## Editing` in DNA.md -> {"acts": 2.9}; {} when it says plain cuts; None when nobody measured it"""
    s = section(text, "Editing")
    if s is None:
        return None
    return {k.lower(): float(n.replace(",", ".")) for k, n in re.findall(r"(?mi)^\s*-\s*(\w+)\s*:\s*(\d+(?:[.,]\d+)?)\s*(?:a|per) min", s) if k.lower() in EDITS}


def edits_of(row):
    """the ways one shot of the plan uses: `"edit": "acts: the car turns green"`, more of them with `;`"""
    v = row.get("edit") or ""
    return {m[1].lower() for x in (v if isinstance(v, list) else str(v).split(";")) if (m := re.match(r"\W*(\w+)", str(x))) and m[1].lower() in EDITS}


def edit_lines(rows, text, total):
    """the channel's own ways of cutting that this plan leaves out"""
    want = edits(text)
    if not want or total < 60:
        return []
    got = dict.fromkeys(EDITS, 0)
    for r in rows:
        for k in edits_of(r):
            got[k] += 1
    less = [(k, n, got[k], max(1, round(n * total / 60))) for k, n in sorted(want.items(), key=lambda x: -x[1]) if n >= .3 and got[k] < max(1, int(.5 * n * total / 60))]
    return [f"editing: the channel cuts in ways this plan hardly uses: {', '.join(f'`{k}` {h} times (the channel would {w})' for k, _, h, w in less)}. Say them where the line has them, "
            "`\"edit\": \"acts: the car turns green\"` (references/cuts-that-carry.md)"] if less else []


def whole(reap):
    """how many videos of the channel lie here from their first to their last second"""
    import common_ground
    return len(common_ground.files(reap)[0])


def dna_rows(text, reap):
    """what is missing in DNA.md before anything is built. A film can copy forty effects well and still not feel like the channel: these are the reasons"""
    miss, said = [], Path(reap) / "said"
    if not said.is_dir() or not any(said.glob("V*.txt")):
        miss.append(f"nobody has read what the voice says over the pictures: `analyze.py channel said --out {Path(reap).as_posix()}`, then look at said/V1_1.jpg (a channel without a voice: `- no voice` in DNA.md)")
        if re.search(r"(?mi)^-\s*no voice\b", text):
            miss = []
    w = section(text, "Word and picture")
    if w is None and not re.search(r"(?mi)^-\s*no voice\b", text):
        miss.append("DNA.md has no `## Word and picture`: why each kind of picture stands on its words (it shows the noun, proves the claim, makes the joke, moves the running object on)")
    elif w is not None and len(re.findall(r"[\"\u201c\u00ab][^\"\u201d\u00bb\n]{8,}[\"\u201d\u00bb]", w)) < 3:
        miss.append("DNA.md, Word and picture: at least three real lines of the channel in quotes, each with the picture it got (reap/said/V1.txt)")
    r = section(text, "Running object")
    if r is None:
        miss.append("DNA.md has no `## Running object`: the one thing that carries a whole film and comes back changed, with `- returns: every 35 s`; or `none: why`, after two whole videos were looked at")
    elif not NONE.match(r) and not returns(text):
        miss.append("DNA.md, Running object: how often it comes back (`- returns: every 35 s`)")
    if not cuts(section(text, "Pace") or ""):
        miss.append("DNA.md, Pace: `N cuts a minute`, as `channel start` measured it")
    if edits(text) is None:
        miss.append("DNA.md has no `## Editing`: which of the ten ways of references/cuts-that-carry.md the channel uses and how often (`- acts: 2.9 a minute | what it does`), or `- editing: plain cuts`")
    s = section(text, "Sound")
    if s is None:
        miss.append("DNA.md has no `## Sound`: `analyze.py soundtrack reap/full/*.mp4 --out style/sound.json` prints it, half a minute a video: level, pieces of music, dead stops, dead air a minute. Then say which sound belongs to which thing")
    elif "TODO" in s:
        miss.append("DNA.md, Sound: what no number knows is still TODO: what one piece of music belongs to, on which words it stops, the kinds of effects a minute, the sound that belongs to one thing (or `none`)")
    c, out = section(text, "Common ground"), Path(reap).as_posix()
    if c is None and whole(reap) >= 3:                                   # one or two videos share nothing one could measure
        miss.append(f"DNA.md has no `## Common ground`: what 6 to 12 videos of the channel share, as spreads: `analyze.py common measure --out {out}` (it runs by itself behind `channel start`), "
                    f"`common pairs NAME --out {out}`, then `common page --out {out} --style {Path(reap).parent.as_posix()}/style` (references/common-ground.md)")
    elif c and "TODO" in c:
        miss.append("DNA.md, Common ground: `### In words` still has TODO: what no number knows, from the phrases read against the pictures (references/common-ground.md)")
    if hold(text) is None:
        miss.append("DNA.md has no `## Ending`: what the last 20 s of two or three videos share, with `- hold: 1.5 s`, the seconds the last picture stands after the last word")
    return miss


def pictures(row):
    """pictures inside one shot of the plan: `"pictures": 4`, else 1"""
    try:
        return max(1, int(row.get("pictures") or 1))
    except (TypeError, ValueError):
        return 1


def spread(rows):
    """how uneven the pictures of a plan stand (spread / mean), the number fingerprint.py measures on the film"""
    L = [(r["end"] - r["start"]) / pictures(r) for r in rows for _ in range(pictures(r))]
    m = sum(L) / len(L) if L else 0
    return (sum((x - m) ** 2 for x in L) / len(L)) ** .5 / m if m else 0.0


def plan_rows(rows, dna):
    """-> (stops, warnings) for the plan, while every change is free"""
    text = Path(dna).read_text("utf-8") if dna and Path(dna).is_file() else ""
    total = sum(r["end"] - r["start"] for r in rows)
    stop, warn, want = [], [], cuts(text)
    if want and total > 20:
        got = 60 * sum(pictures(r) for r in rows) / total
        if got < .75 * want:
            long_ = sorted((r for r in rows if pictures(r) == 1), key=lambda r: r["start"] - r["end"])[:8]
            line = (f"{got:.0f} pictures a minute, the channel shows {want:.0f}: a shot that holds several pictures says so (`\"pictures\": 4`); these stand longest with one: "
                    + ", ".join(f"{r['id']} {r['end'] - r['start']:.0f} s" for r in long_))
            (stop if got < .5 * want else warn).append(line)
        elif got > 1.3 * want:
            line = f"{got:.0f} pictures a minute, the channel shows {want:.0f}: too fast. Let pictures stand until their words are over"
            (stop if got > 1.7 * want else warn).append(line)
    warn += edit_lines(rows, text, total)
    every = returns(text)
    if every and total > 1.5 * every:
        on = [r for r in rows if r.get("running")]
        if not on:
            stop.append("the channel's films hang on one running object (DNA.md) and this plan has none: choose it first, then `\"running\": \"its state now\"` in every shot where it is seen")
        else:
            t = [0.0, *sorted(r["start"] for r in on), total]
            gaps = [(b - a, a) for a, b in zip(t, t[1:]) if b - a > 2 * every]
            if gaps:
                warn.append(f"the running object stays away for {max(gaps)[0]:.0f} s from second {max(gaps)[1]:.0f} on, the channel brings it back every {every:.0f} s")
            same = [b["id"] for a, b in zip(on, on[1:]) if str(a["running"]).strip().lower() == str(b["running"]).strip().lower()]
            if same:
                warn.append(f"the running object comes back unchanged in {', '.join(same[:6])}: each time it has moved on")
    if total > 60 and any(r.get("reference_device") or r.get("reference_devices") for r in rows):
        fresh = {str(r["new_effect"]).split()[0] for r in rows if r.get("new_effect")}
        want_new = max(1, round(total / 60 * NEW))
        if not fresh:
            stop.append(f"every scene is an effect of the kit with another subject: that is a copy, not a new video in the style. At least {want_new} scenes get an idea the channel never had, out of this very script "
                        "(`\"new_effect\": \"N01 route app: the way to the Moon as in a navigation app, this route has tolls\"`; steps/2-plan.md, New ideas in the style)")
        elif len(fresh) < want_new:
            warn.append(f"{len(fresh)} new ideas ({', '.join(sorted(fresh))}) in {total:.0f} s, {want_new} is the least: which lines have a gag or a picture of their own that the kit does not know?")
    return stop, warn
