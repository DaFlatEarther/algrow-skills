#!/usr/bin/env python3
"""
finish_film.py - the rendered parts -> one film: pre-rolls cut frame-exactly, the look applied to the JOINED film,
the ending faded to true black, the soundtrack muxed (gate rows 1, 4, 6 and the ending rule of editing-qa.md).

    python finish_film.py PROJECT --renders DIR --out final.mp4 [--audio mix.wav] [--pattern "part{k}.mp4"]
                          [--look STYLE/look.json] [--grade "contrast=1.04:saturation=1.02"] [--vignette 0.35] [--look-png vignette.png]
                          [--grain 3] [--fade 3.5] [--black 1.0] [--prelook final_prelook.mp4]
                          [--crf 16] [--preset medium] [--threads 4] [--encoder x264|gpu] [--check]

PROJECT/parts.json comes from hf_build.py: fps, total, and per part t0 / t1 / dur / pre (the pre-roll rendered before
the part, there only so the renderer's first seconds are settled). Each part render (DIR/part{k}.mp4) is decoded, its
first round(pre x fps) frames dropped and exactly round(dur x fps) frames kept (a render one frame short gets one
cloned frame, and the report says so: more than 2 frames missing fails), then all parts are joined in ONE encode with:
  1. --grade     an ffmpeg eq expression (contrast, brightness, saturation, gamma), the same on every frame
  2. vignette    ffmpeg vignette (angle from --vignette 0..1, computed once: constant from frame 0) or a PNG overlay
                 (--look-png, RGBA, the frame size)
  3. --grain     temporal noise strength (0 = none)
  4. the ending  a --fade s fade to black ending --black s before the end; those last frames are true black, grain-free
                 (mix_audio.py mix uses the same --fade / --black for the sound)
--look       the kit's look in one file (lib/film_look.py): the same values, and the lens fringes, laid on before the grade
A film made by fast_render.py does not need this step: its --look / --audio / --final lay the look on each piece and join without encoding.
No look is ever drawn per clip or per part in the page: a per-clip treatment arrives late after a cut and pops
(qa_gate: grade_pop), a full-frame CSS overlay renders as a solid ellipse on some GPU workers (qa_gate: shape).
--prelook also writes the joined film without the look (qa_gate.py --vignette-free reads the edge bands from it).
--check only reports the frame counts of the parts.

H.264 yuv420p BT.709, AAC 192 kbit/s. One encode of the whole film: run it on the render host or at low priority
(it is, on this machine: BELOW_NORMAL, --threads).
"""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))   # helper modules live in scripts/lib
import film_look  # noqa: E402
import recorded_audio
import frontdoor  # noqa: E402  (shared CPU priority + sub-commands)
if __name__ == "__main__":
    frontdoor.start("finish_film.py")
import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path
from priority import apply as lower_self, run as run_low  # noqa: E402  (shared priority: below normal, unthrottled)



def sh(cmd, **kw):
    return run_low(cmd, **kw)


def nframes(f):
    o = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets",
            "-of", "csv=p=0", str(f)], text=True).stdout.strip()
    try:
        return int(o.split(",")[0])
    except ValueError:
        return 0


def as_it_is(f, report, fps):
    """a whole film in one piece to which nothing is done: its picture is copied, only the sound is new (a film drawn in code: two minutes and a half became one second)"""
    r = report[0]
    if r["pre"] or r["missing"] or r["frames"] != r["keep"]:
        return False
    q = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name,pix_fmt,color_space,color_range,r_frame_rate", "-of", "json", str(f)],
                                  capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout or "{}").get("streams") or [{}]
    n, _, d = str(q[0].get("r_frame_rate") or "0/1").partition("/")
    return (q[0].get("codec_name"), q[0].get("pix_fmt"), q[0].get("color_space"), q[0].get("color_range")) == ("h264", "yuv420p", "bt709", "tv") and abs(float(n) / float(d or 1) - fps) < .01


def size_of(f):
    o = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(f)],
           text=True).stdout.strip().split(",")
    return int(o[0]), int(o[1])


def has_nvenc():
    """a real test encode: the encoder can be listed by ffmpeg and still fail (no card, old driver, no free session)"""
    r = sh(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "color=s=640x360:r=30:d=0.2", "-c:v", "h264_nvenc", "-f", "null", "-"])
    return r.returncode == 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--renders", help="folder of the part renders (default PROJECT/renders)")
    ap.add_argument("--pattern", default="part{k}.mp4")
    ap.add_argument("--out", required=True)
    ap.add_argument("--audio")
    ap.add_argument("--look", metavar="LOOK.json", help="the kit's look; --grade, --vignette, --look-png and --grain win over it")
    ap.add_argument("--grade", default="", help="ffmpeg eq options, e.g. contrast=1.04:saturation=1.02")
    ap.add_argument("--vignette", type=float, default=0.0, help="0 = none .. 1 = heavy")
    ap.add_argument("--look-png", help="an RGBA overlay of the frame size (a measured vignette)")
    ap.add_argument("--grain", type=float, default=0.0)
    ap.add_argument("--fade", type=float)
    ap.add_argument("--black", type=float)
    ap.add_argument("--prelook")
    ap.add_argument("--crf", type=int, default=16)
    ap.add_argument("--preset", default="medium")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--encoder", choices=("x264", "gpu"), default="x264",
                    help="gpu = NVENC when this machine has it (about 3.5x faster than x264 on 4 threads, larger file), else x264")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    for _o in (getattr(a, 'out', None), getattr(a, 'prelook', None)):
        if _o:
            Path(_o).resolve().parent.mkdir(parents=True, exist_ok=True)
    lower_self()
    if not a.check:
        import gatekeeper
        job = gatekeeper.before_join(a.project)        # the lock: a film job is joined only after a clean `run.py look`
    kit = film_look.read(a.look, grade=a.grade, vignette=a.vignette, png=a.look_png, grain=a.grain) if a.look else {}
    if kit:
        a.grade, a.vignette, a.look_png, a.grain = kit.get("grade", ""), kit.get("vignette", 0.), kit.get("png"), kit.get("grain", 0.)
    P = Path(a.project)
    import host
    host.no_export(P)
    pj = json.loads((P / "parts.json").read_text(encoding="utf-8"))
    fps = float(pj.get("fps", 30))
    parts = pj["parts"]
    fade = a.fade if a.fade is not None else float(pj.get("fade", 3.5))
    black = a.black if a.black is not None else float(pj.get("black", 1.0))
    rd = Path(a.renders) if a.renders else P / "renders"
    inputs, chains, report, total_frames = [], [], [], 0
    for j, p in enumerate(parts):
        f = rd / a.pattern.format(k=p["part"])
        if not f.exists():
            raise SystemExit(f"missing render: {f}")
        have = nframes(f)
        pre_n = int(round(float(p.get("pre", 0)) * fps))
        want = int(round(float(p["t1"]) * fps)) - int(round(float(p["t0"]) * fps))
        short = pre_n + want - have
        report.append({"part": p["part"], "file": f.name, "frames": have, "pre": pre_n, "keep": want, "missing": max(0, short)})
        if short > 2:
            raise SystemExit(f"part {p['part']}: {have} frames rendered, {pre_n + want} needed ({short} missing): render it again")
        inputs += ["-i", str(f)]
        pad = f",tpad=stop_mode=clone:stop=1" if short > 0 else ""
        chains.append(f"[{j}:v]setpts=PTS-STARTPTS{pad},trim=start_frame={pre_n}:end_frame={pre_n + want},setpts=PTS-STARTPTS,"
                      f"fps={fps:g},format=yuv420p[p{j}]")
        total_frames += want
    for r in report:
        print(f"part {r['part']}: {r['frames']} frames rendered, {r['pre']} pre-roll cut, {r['keep']} kept"
              + (f", {r['missing']} cloned at its end (LOOK)" if r["missing"] else ""))
    if a.check:
        return
    total = total_frames / fps
    W, H = size_of(rd / a.pattern.format(k=parts[0]["part"]))
    fc = ";".join(chains) + ";" + "".join(f"[p{j}]" for j in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=0[cat0]"
    look = []
    if a.grade:
        look.append(f"eq={a.grade}")
    if a.vignette > 0 and not a.look_png:
        look.append(f"vignette=angle={min(1.2, 0.15 + 0.85 * a.vignette) * math.pi / 2:.4f}:mode=forward:eval=init")
    extra_in = []
    if a.look_png:
        extra_in = ["-loop", "1", "-i", a.look_png]
    t_fade = max(0.0, total - black - fade)
    fc += ";[cat0]split=2[cat][raw]" if a.prelook else ";[cat0]null[cat]"
    if kit.get("fringe"):
        fc += ";" + film_look.fringes(kit, W, H, "cat", "fringed")
    chain = ("[fringed]" if kit.get("fringe") else "[cat]") + (",".join(look) if look else "null")
    if a.look_png:
        chain += f"[lk0];[lk0][{len(parts)}:v]overlay=0:0:format=auto:shortest=1"
    if a.grain > 0:
        chain += f",noise=alls={a.grain:g}:allf=t:all_seed=7"
    if fade > 0:
        chain += f",fade=t=out:st={t_fade:.4f}:d={fade:.4f}:color=black"
    chain += ",format=yuv420p[v]"
    fc += ";" + chain
    if a.encoder == "gpu" and not has_nvenc():
        print("no working NVENC on this machine: encoding with x264")
        a.encoder = "x264"
    codec = (["-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", str(a.crf + 2), "-b:v", "0",
              "-maxrate", "80M", "-bufsize", "120M", "-spatial-aq", "1", "-temporal-aq", "1", "-bf", "3"] if a.encoder == "gpu"
             else ["-c:v", "libx264", "-preset", a.preset, "-crf", str(a.crf), "-threads", str(a.threads)])
    enc = [*codec, "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
           "-color_range", "tv", "-r", f"{fps:g}"]
    asis = as_it_is(rd / a.pattern.format(k=parts[0]["part"]), report, fps) if len(parts) == 1 and not (look or a.look_png or a.grain or fade or black or a.prelook or kit) else False
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", *inputs, *extra_in]
    if a.audio:
        audio_sources=recorded_audio.verify(a.audio)
        cmd += ["-i", a.audio]
    cmd += ["-map", "0:v:0"] if asis else ["-filter_complex", fc, "-map", "[v]"]
    if a.audio:
        cmd += ["-map", f"{len(parts) + (1 if a.look_png else 0)}:a", "-c:a", "aac", "-b:a", "192k", "-af", f"apad,atrim=0:{total:.4f}"]
    cmd += [*(["-c:v", "copy"] if asis else enc), "-frames:v", str(total_frames), "-movflags", "+faststart", a.out]
    if a.prelook:
        cmd += ["-map", "[raw]", *enc, "-frames:v", str(total_frames), "-an", a.prelook]
    r = sh(cmd, text=True, errors="replace")
    if r.returncode:
        raise SystemExit("ffmpeg failed: " + r.stderr[-1500:])
    if a.audio:
        recorded_audio.record(a.out,audio_sources)
    got = nframes(a.out)
    print(f"-> {a.out}: {got} frames ({got / fps:.3f} s; planned {total_frames}), look: "
          f"{', '.join((['fringes'] if kit.get('fringe') else []) + look + (['png ' + Path(a.look_png).name] if a.look_png else []) + ([f'grain {a.grain:g}'] if a.grain else [])) or 'none'}, "
          f"fade to black {t_fade:.2f}-{t_fade + fade:.2f} s, black to {total:.2f} s" + (f"; pre-look copy {a.prelook}" if a.prelook else ""))
    if got != total_frames:
        sys.exit(1)
    gatekeeper.joined(job, a.out)


if __name__ == "__main__":
    main()
