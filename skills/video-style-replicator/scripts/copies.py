#!/usr/bin/env python3
"""
copies.py - the two copies of a finished film that people really use: one to upload, one small enough for a chat.

    python copies.py out/final.mp4 [--out DIR] [--hd-mb 200] [--small-mb 9.5] [--encoder auto|nvenc|x264]
    python copies.py out/final.mp4 --no-hd | --no-small        only one of them

final_1080p.mp4   1080 lines, under --hd-mb. The graphics card makes it when it can (h264_nvenc), else libx264.
final_720p.mp4    720 lines, under --small-mb, made from the 1080p copy (a master of 400 MB is slow to read twice).
                  libx264 in two passes with the same settings: at 0.3 Mb/s it looks much better than the graphics card.
Both are checked: same length as the film, whole up to their last second, sound there and as loud as in the film, size under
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
                "vdur": float(v.get("duration") or 0), "adur": float((a or {}).get("duration") or 0)}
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


def big(src, out, limit, card, f):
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


def little(src, out, limit, f):
    akb = max(32, min(128, round(limit * 8000 / f["dur"] / 5 / 8) * 8)) if f["audio"] else 0
    kb = room(limit, f["dur"], akb)
    for go in (1, 2, 3):
        with tempfile.TemporaryDirectory() as tmp:
            same = ["-map", "0:v:0", "-vf", fit(720), "-c:v", "libx264", "-preset", "medium", "-b:v", f"{kb:.0f}k", "-maxrate", f"{kb * 3:.0f}k", "-bufsize", f"{kb * 6:.0f}k",
                    "-g", "250", "-passlogfile", str(Path(tmp) / "p")]            # both passes with one preset, or the second one refuses the first one's notes
            run(["-i", src, *same, "-pass", "1", "-an", "-f", "null", os.devnull])
            run(["-i", src, *same, "-pass", "2", "-map", "0:a:0?", "-c:a", "aac", "-b:a", f"{akb}k", "-movflags", "+faststart", out])
        mb = out.stat().st_size / 1e6
        if mb <= limit:
            break
        kb *= 0.97 * limit / mb
    return kb, go


def faults(film, copy, limit, level):
    """what is wrong with a copy, one sentence each"""
    import yt_fast
    g, bad = facts(copy), []
    if not g:
        return ["not a readable video"]
    if abs(g["dur"] - film["dur"]) > 0.15:
        bad.append(f"{g['dur']:.2f} s long, the film has {film['dur']:.2f} s")
    if film["audio"]:
        if not g["audio"]:
            bad.append("no sound")
        else:
            if film["adur"] and g["adur"] and abs(g["adur"] - film["adur"]) > 0.15:
                bad.append(f"its sound is {g['adur']:.2f} s long, the film's {film['adur']:.2f} s")
            now = loud(copy)
            if level is not None and (now is None or abs(now - level) > 1):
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
    ap.add_argument("--no-small", action="store_true")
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
    hd, small, made = out / f"{src.stem}_1080p.mp4", out / f"{src.stem}_720p.mp4", []
    if src.resolve() in (hd.resolve(), small.resolve()):
        raise SystemExit(f"{src.name} is a copy already: give the film it was made from")
    card = a.encoder != "x264" and nvenc()
    if a.encoder == "nvenc" and not card:
        raise SystemExit("h264_nvenc does not work on this machine")
    with ThreadPoolExecutor(3) as ex:
        level = ex.submit(loud, src) if f["audio"] else None
        if not a.no_hd:
            t = time.time()
            how = big(src, hd, a.hd_mb, card, f)
            made.append((hd, a.hd_mb, time.time() - t, how))
        if not a.no_small:
            t = time.time()
            kb, go = little(hd if not a.no_hd else src, small, a.small_mb, f)
            made.append((small, a.small_mb, time.time() - t, f"{kb:.0f} kb/s for the picture" + (f", {go} tries" if go > 1 else "")))
            if kb < 150:
                print(f"  {f['dur'] / 60:.0f} minutes in {a.small_mb:g} MB: moving pictures will look soft and blocky, give more --small-mb or send a part")
        level = level and level.result()
        bad = list(ex.map(lambda m: faults(f, m[0], m[1], level), made))
    for (p, limit, secs, how), why in zip(made, bad):
        g = facts(p)
        print(f"{'ok  ' if not why else 'BAD '} {p}: {g.get('w')}x{g.get('h')}, {g.get('dur', 0):.2f} s, {g.get('mb', 0):.1f} MB of {limit:g}, {how}, {secs:.0f} s" + "".join(f"\n     {w}" for w in why))
    print(f"copies made and checked in {time.time() - t0:.0f} s")
    return 1 if any(bad) else 0


if __name__ == "__main__":
    sys.exit(main())
