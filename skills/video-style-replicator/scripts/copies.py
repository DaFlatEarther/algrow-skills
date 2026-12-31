#!/usr/bin/env python3
"""
copies.py - the two files of a finished film that people really use: one to upload, one small enough for a chat.

    python copies.py out/final.mp4 [--out DIR] [--hd-mb 200] [--small-mb 9.5] [--encoder auto|nvenc|x264]
    python copies.py out/final.mp4 --from 157.9-167.5,371.5-383.7      the excerpt shows these seconds of the film: choose its best scenes
    python copies.py out/final.mp4 --no-hd | --no-small                only one of them

final_1080p.mp4     1080 lines, under --hd-mb. The graphics card makes it when it can (h264_nvenc), else libx264.
                    Given final_1080p.mp4 itself, it is that copy already and only the small file is made. One that `fast_render.py --send` has just made
                    beside the film stays as it is (as new as the film, as long, the same pictures, under the limit); --again makes it all the same.
final_720p.mp4      a film of 3 minutes or less: all of it in 720 lines, under --small-mb.
final_excerpt.mp4   a longer film: about 30 s at good quality, under --small-mb (10 minutes in 9.5 MB would be blocky). Without --from its
                    opening. Every piece starts and ends with a sentence when words.json is there (--words, or found in ../build/), two
                    pieces are joined by a blend of 0.25 s in picture and sound. --whole makes the small copy of the whole film all the same.
The small files are made from the 1080p copy (a master of 400 MB is slow to read twice), with libx264 in two passes.
All are checked: the length they must have, whole up to their last second, sound there and as loud as in the film, size under
the limit. A copy that comes out too big is made once more with less. MB = 1,000,000 bytes. Exit 1 when a check fails.
The film itself is never changed. 4 minutes of film: about 1 minute on a PC with a graphics card.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import priority  # noqa: E402

FF = ["ffmpeg", "-nostdin", "-v", "error", "-y"]


def eval_rate(r):
    a, _, b = str(r or "30/1").partition("/")
    return float(a) / float(b or 1) if float(b or 1) and float(a) else 30.0


def facts(f):
    """length, size and streams of a video file; {} when it cannot be read"""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,bit_rate,pix_fmt,duration:format=duration",
                        "-of", "json", str(f)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    try:
        j = json.loads(r.stdout)
        s = {x["codec_type"]: x for x in reversed(j["streams"])}
        v, a = s["video"], s.get("audio")
        return {"dur": float(j["format"]["duration"]), "mb": Path(f).stat().st_size / 1e6, "w": int(v["width"]), "h": int(v["height"]), "codec": v["codec_name"],
                "pix": v.get("pix_fmt"), "audio": a and a["codec_name"], "audio_kb": int((a or {}).get("bit_rate") or 0) / 1000,
                "fps": eval_rate(v.get("r_frame_rate")), "vdur": float(v.get("duration") or 0), "adur": float((a or {}).get("duration") or 0)}
    except (ValueError, KeyError, TypeError):
        return {}


def loud(f):
    """mean and highest level of the sound in dB, or None"""
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "info", "-i", str(f), "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True,
                       errors="replace", stdin=subprocess.DEVNULL)
    m = re.search(r"mean_volume: (-?[\d.]+|-inf)", r.stderr)
    return float(m.group(1)) if m else None


def nvenc():
    return subprocess.run(FF + ["-f", "lavfi", "-i", "color=s=640x360:d=0.2", "-c:v", "h264_nvenc", "-f", "null", "-"], capture_output=True,
                          stdin=subprocess.DEVNULL).returncode == 0


def run(args):
    p = subprocess.run(FF + [str(x) for x in args], capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL)
    if p.returncode:
        raise SystemExit("ffmpeg: " + p.stderr.strip()[-400:])


def fit(h):
    """h lines high at most, never made bigger; both sides even (a vertical film keeps its shape)"""
    return f"scale='if(gte(iw,ih),-2,min({h},iw))':'if(gte(iw,ih),min({h},ih),-2)':flags=lanczos,setsar=1,format=yuv420p"


def room(limit_mb, dur, audio_kb):
    """kb/s left for the picture. The file's own tables take about 7 kb/s, and an encoder may miss its rate by 1 or 2 %"""
    return max(40.0, limit_mb * 8000 * 0.98 / dur - audio_kb - 7)


def same_film(src, hd, limit, f):
    """is hd the copy of this very film already? As new as it (--final and --send are written side by side), as long, small enough, and eight pictures of both are alike"""
    try:
        if hd.stat().st_mtime < Path(src).stat().st_mtime - 60:
            return False
    except OSError:
        return False
    g = facts(hd)
    if not g or abs(g["dur"] - f["dur"]) > .1 or bool(g["audio"]) != bool(f["audio"]) or g["mb"] > limit or min(g["w"], g["h"]) != min(1080, f["w"], f["h"]):
        return False

    def pic(x):
        v, k = x
        return subprocess.run(FF[:-1] + ["-ss", f"{f['dur'] * (k + .5) / 8:.3f}", "-i", str(v), "-an", "-frames:v", "1", "-vf", "scale=32:18:flags=area,format=gray", "-f", "rawvideo", "-"], capture_output=True, stdin=subprocess.DEVNULL).stdout
    with ThreadPoolExecutor(4) as ex:
        P = list(ex.map(pic, [(v, k) for k in range(8) for v in (src, hd)]))
    return all(len(a) == len(b) == 576 and sum(abs(x - y) for x, y in zip(a, b)) / 576 < 4 for a, b in zip(P[::2], P[1::2]))


def big(src, final, limit, card, f):
    """written beside its place and moved there when it is whole: nobody reads half a file"""
    out = final.with_name(f".{final.stem}.new.mp4")
    try:
        said = big_(src, out, limit, card, f)
        os.replace(out, final)
        return said
    finally:
        out.unlink(missing_ok=True)


def big_(src, out, limit, card, f):
    akb = min(320, f["audio_kb"] or 192)
    sound = ["-c:a", "copy"] if f["audio"] == "aac" and f["audio_kb"] <= 330 else ["-c:a", "aac", "-b:a", "192k"]
    ends = ["-map", "0:v:0", "-map", "0:a:0?", "-movflags", "+faststart", out]
    if f["mb"] <= limit * .98 and f["codec"] == "h264" and f["pix"] == "yuv420p" and min(f["w"], f["h"]) <= 1080:
        run(["-i", src, "-c:v", "copy", *sound, *ends])
        return "small enough already: its picture is the film's own"
    own = f["mb"] * 8000 / f["dur"]                # never more than the film itself has
    kb = min(room(limit, f["dur"], akb), max(own, 4000), 40000)
    for go in (1, 2, 3):
        if card:
            c = ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-multipass", "qres", "-b:v", f"{kb:.0f}k", "-maxrate", f"{kb * 2:.0f}k",
                 "-bufsize", f"{kb * 4:.0f}k", "-spatial-aq", "1", "-bf", "3"]
        else:
            c = ["-c:v", "libx264", "-preset", "fast", "-crf", "18", "-maxrate", f"{kb:.0f}k", "-bufsize", f"{kb * 3:.0f}k"]
        run(["-i", src, "-vf", fit(1080), *c, "-g", "60", *sound, *ends])
        mb = out.stat().st_size / 1e6
        if mb <= limit:
            break
        kb *= 0.96 * limit / mb
    return ("graphics card" if card else "processor") + (f", {go} tries" if go > 1 else "")


def twice(ins, pic, snd, out, kb, limit, preset="medium"):
    """libx264 in two passes; pic and snd = the arguments that make the picture and the sound. -> (kb/s, tries)"""
    for go in (1, 2, 3):
        with tempfile.TemporaryDirectory() as tmp:
            same = [*pic, "-c:v", "libx264", "-preset", preset, "-b:v", f"{kb:.0f}k", "-maxrate", f"{kb * 3:.0f}k", "-bufsize", f"{kb * 6:.0f}k",
                    "-g", "250", "-passlogfile", str(Path(tmp) / "p")]            # both passes with one preset, or the second one refuses the first one's notes
            run([*ins, *same, "-pass", "1", "-an", "-f", "null", os.devnull])
            run([*ins, *same, "-pass", "2", *snd, "-movflags", "+faststart", out])
        mb = out.stat().st_size / 1e6
        if mb <= limit:
            break
        kb *= 0.97 * limit / mb
    return kb, go


def little(src, out, limit, f):
    akb = max(32, min(128, round(limit * 8000 / f["dur"] / 5 / 8) * 8)) if f["audio"] else 0
    return twice(["-i", src], ["-map", "0:v:0", "-vf", fit(720)], ["-map", "0:a:0?", "-c:a", "aac", "-b:a", f"{akb}k"], out, room(limit, f["dur"], akb), limit)


BLEND = 0.25


def sentences(words):
    """[(start, end, last word, end of the word before, start of the word after)]: a sentence ends on . ! ? or before a pause"""
    said = [(str(w.get("word") or w.get("w") or w.get("text") or ""), float(w["start"]), float(w["end"])) for w in words if w.get("start") is not None and w.get("end") is not None]
    dots, out, a = any(re.search(r"[.!?\u2026]", w) for w, _, _ in said), [], 0
    for i, (w, s, e) in enumerate(said):
        gap = said[i + 1][1] - e if i + 1 < len(said) else 9
        if re.search(r"[.!?\u2026][\"'\u201d\u2019)]*$", w) if dots and gap < 1.2 else gap > .35:
            out.append((said[a][1], e, w, said[a - 1][2] if a else 0.0, said[i + 1][1] if i + 1 < len(said) else 1e9))
            a = i + 1
    return out


def cuts(asked, sents, dur, fps=30.0, seconds=30.0, reach=1.2, shots=()):
    """the pieces of the excerpt, [(from, to, what it ends on)] in whole frames: what was asked for, moved to the nearest start and end of a sentence
    when there is one within `reach` s; nothing asked for: the opening, up to the sentence end nearest to `seconds`. shots = the seconds at which a
    picture begins: a blend must not catch the last frames of the one before or the first of the next"""
    out = []
    if not asked:
        near = [s for s in sents if .6 * seconds <= s[1] <= 1.25 * seconds]
        asked, reach = [(0.0, min(near, key=lambda s: abs(s[1] - seconds))[1] if near else min(seconds, dur))], min(reach, .01)
    for a, b in asked:
        s = min(sents, key=lambda s: abs(s[0] - a), default=None)
        e = min(sents, key=lambda s: abs(s[1] - b), default=None)
        say = ""
        if s and a > 0 and abs(s[0] - a) <= reach:
            a = max(s[0] - .2, min(s[3] + .02, s[0]))
        if e and abs(e[1] - b) <= reach and e[1] > a:
            b, say = min(e[1] + .4, max(e[4] - .02, e[1])), e[2]
        a = min([x for x in shots if a < x <= a + BLEND + .05], default=a)
        b = max([x for x in shots if max(b - .4, e[1] if say else 0) <= x < b], default=b)
        a, b = max(0.0, a), min(b, dur)
        if b - a < 3 * BLEND:
            raise SystemExit(f"--from {a:.1f}-{b:.1f}: too short, or not inside the film ({dur:.1f} s)")
        out.append((round(a * fps) / fps, round(b * fps) / fps, say))
    return out


def ranges(text):
    """157.9-167.5,371.5-383.7 or 2:37.9-2:47.5 -> [(157.9, 167.5), (371.5, 383.7)]"""
    sec = lambda v: sum(float(x) * 60 ** k for k, x in enumerate(reversed(v.strip().split(":"))))
    try:
        return [(sec(a), sec(b)) for a, b in (p.split("-") for p in text.split(",") if p.strip())]
    except ValueError:
        raise SystemExit(f"--from {text}: write it as 157.9-167.5,371.5-383.7 (seconds of the film)") from None


def find_words(film, given):
    for p in [Path(given)] if given else [film.parent.parent / "build" / "words.json", film.parent / "build" / "words.json", film.parent / "words.json"]:
        try:
            j = json.loads(p.read_text(encoding="utf-8-sig"))
            return j.get("words", []) if isinstance(j, dict) else j
        except (OSError, ValueError):
            if given:
                raise SystemExit(f"{p}: no words file") from None
    return []


def find_shots(film):
    """the seconds at which the film's pictures begin, from the project beside it"""
    for p in (film.parent.parent / "project" / "shots.json", film.parent / "project" / "shots.json"):
        try:
            import film_rate
            rate = film_rate.of(p.parent)
            return [x.get("cut_f", x["start_f"]) / rate for x in json.loads(p.read_text(encoding="utf-8"))["shots"]]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return []


def excerpt(src, out, limit, f, parts):
    """the pieces, joined: under the limit, in 1080 lines when there is enough room for it, else in 720"""
    total = sum(b - a for a, b, _ in parts) - BLEND * (len(parts) - 1)
    akb = 128 if f["audio"] else 0
    kb = min(room(limit, total, akb), max(1.5 * (f["mb"] * 8000 / f["dur"]), 3000))
    ins, v, s, at = [], [], [], 0.0
    for i, (a, b, _) in enumerate(parts):
        ins += ["-ss", f"{max(0, a - .004):.3f}", "-t", f"{b - a:.3f}", "-i", src]
        v.append(f"[{i}:v:0]setpts=PTS-STARTPTS,fps={f['fps']:g},{fit(1080 if kb >= 1800 else 720)},settb=AVTB[v{i}]")
        s.append(f"[{i}:a:0]asetpts=PTS-STARTPTS,aresample=48000[a{i}]")
    lv, ls = "v0", "a0"
    for i in range(1, len(parts)):
        at += parts[i - 1][1] - parts[i - 1][0] - BLEND
        v.append(f"[{lv}][v{i}]xfade=transition=fade:duration={BLEND}:offset={at:.3f}[x{i}]")
        s.append(f"[{ls}][a{i}]acrossfade=d={BLEND}:c1=qsin:c2=qsin[y{i}]")
        lv, ls = f"x{i}", f"y{i}"
    s.append(f"[{ls}]afade=t=out:st={total - BLEND:.3f}:d={BLEND}[snd]")
    v.append(f"[{lv}]format=yuv420p[pic]")                         # xfade may hand over 4:4:4, which phones and Discord do not play
    pic = ["-filter_complex", ";".join(v), "-map", "[pic]"]
    snd = ["-filter_complex", ";".join(s), "-map", "[snd]", "-c:a", "aac", "-b:a", f"{akb}k"] if akb else ["-an"]
    kb, go = twice(ins, pic, snd, out, kb, limit, "fast")
    return kb, go, total


def faults(film, copy, limit, level, total=None):
    """what is wrong with a copy, one sentence each; total = the seconds an excerpt must have"""
    import yt_fast
    g, bad = facts(copy), []
    if not g:
        return ["not a readable video"]
    must, whose = (total, "it should have") if total else (film["dur"], "the film has")
    if abs(g["dur"] - must) > 0.15:
        bad.append(f"{g['dur']:.2f} s long, {whose} {must:.2f} s")
    if film["audio"]:
        if not g["audio"]:
            bad.append("no sound")
        else:
            sound = total or film["adur"]
            if sound and g["adur"] and abs(g["adur"] - sound) > 0.15:
                bad.append(f"its sound is {g['adur']:.2f} s long, not {sound:.2f} s")
            now = loud(copy)
            if level is not None and (now is None or abs(now - level) > (8 if total else 1)):      # one passage may be quieter than the film
                bad.append(f"its sound is at {now} dB, the film's at {level} dB")
    if g["mb"] > limit:
        bad.append(f"{g['mb']:.1f} MB, over {limit:g} MB")
    why = yt_fast.short(copy)
    return bad + ([why] if why else [])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film")
    ap.add_argument("--out", metavar="DIR", help="default: beside the film")
    ap.add_argument("--hd-mb", type=float, default=200)
    ap.add_argument("--small-mb", type=float, default=9.5)
    ap.add_argument("--encoder", choices=("auto", "nvenc", "x264"), default="auto", help="for the 1080p copy")
    ap.add_argument("--no-hd", action="store_true")
    ap.add_argument("--again", action="store_true", help="make the 1080p copy also when an up to date one is there")
    ap.add_argument("--no-small", action="store_true")
    ap.add_argument("--from", dest="parts", metavar="A-B,C-D", help="the seconds of the film the excerpt shows")
    ap.add_argument("--seconds", type=float, default=30, help="how long the excerpt is without --from")
    ap.add_argument("--whole", action="store_true", help="a small copy of the whole film, however long it is")
    ap.add_argument("--words", help="words.json of the film's voice, for the ends of the sentences")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    priority.apply()
    src, t0 = Path(a.film), time.time()
    f = facts(src)
    if not f:
        raise SystemExit(f"{src}: not a readable video")
    if not f["audio"]:
        print("  the film has no sound: the copies have none either")
    out = Path(a.out) if a.out else src.parent
    out.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[_-](1080p?|1440p?|2160p?|4k|uhd|master)$", "", src.stem, flags=re.I)
    part = bool(a.parts) or f["dur"] > 180 and not a.whole
    kept = False
    hd, small, made = out / f"{stem}_1080p.mp4", out / f"{stem}_{'excerpt' if part else '720p'}.mp4", []
    if src.resolve() == hd.resolve():
        a.no_hd = True
        print(f"  {src.name} is the 1080p copy already ({f['mb']:.0f} MB): only the small file is made")
    elif not a.no_hd and not a.again and same_film(src, hd, a.hd_mb, f):
        a.no_hd = kept = True
        print(f"  {hd.name} is up to date ({hd.stat().st_size / 1e6:.0f} MB): it stays, only the small file is made")
    if re.search(r"_(720p|excerpt)$", src.stem) or src.resolve() == small.resolve():
        raise SystemExit(f"{src.name} is a copy already: give the film it was made from")
    parts = cuts(ranges(a.parts) if a.parts else [], sentences(find_words(src, a.words)), f["dur"], f["fps"], a.seconds, shots=find_shots(src)) if part and not a.no_small else []
    card = not a.no_hd and a.encoder != "x264" and nvenc()
    if a.encoder == "nvenc" and not card and not a.no_hd:
        raise SystemExit("h264_nvenc does not work on this machine")
    with ThreadPoolExecutor(3) as ex:
        level = ex.submit(loud, src) if f["audio"] else None
        if not a.no_hd:
            t = time.time()
            how = big(src, hd, a.hd_mb, card, f)
            made.append((hd, a.hd_mb, time.time() - t, how, None))
        if not a.no_small:
            t = time.time()
            sharp, total = hd if kept or not a.no_hd else src, None
            if part:
                kb, go, total = excerpt(sharp, small, a.small_mb, facts(sharp) or f, parts)
                clock = lambda v: f"{int(v // 60)}:{v % 60:04.1f}"
                print("  the excerpt: " + ", ".join(f"{clock(x)} to {clock(y)}" + (f" (ends on '{w}')" if w else " (no sentence ends near there)") for x, y, w in parts)
                      + ("" if a.parts else ". It is the opening: choose better scenes with --from"))
            else:
                kb, go = little(sharp, small, a.small_mb, f)
            made.append((small, a.small_mb, time.time() - t, f"{kb:.0f} kb/s for the picture" + (f", {go} tries" if go > 1 else ""), total))
            if kb < 150:
                print(f"  {f['dur'] / 60:.0f} minutes in {a.small_mb:g} MB: moving pictures will look soft and blocky, give more --small-mb or leave --whole out")
        level = level and level.result()
        bad = list(ex.map(lambda m: faults(f, m[0], m[1], level, m[4]), made))
    for (p, limit, secs, how, _), why in zip(made, bad):
        g = facts(p)
        print(f"{'ok  ' if not why else 'BAD '} {p}: {g.get('w')}x{g.get('h')}, {g.get('dur', 0):.2f} s, {g.get('mb', 0):.1f} MB of {limit:g}, {how}, {secs:.0f} s" + "".join(f"\n     {w}" for w in why))
    print(f"copies made and checked in {time.time() - t0:.0f} s")
    return 1 if any(bad) else 0


if __name__ == "__main__":
    sys.exit(main())
