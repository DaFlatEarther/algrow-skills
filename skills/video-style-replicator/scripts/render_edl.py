#!/usr/bin/env python3
"""
Assemble an edit with ffmpeg from an EDL (edit decision list). Route A of the skill (T1 devices).

    python render_edl.py EDL.json --out OUT.mp4 [--preview] [--keep]

EDL.json:
{
  "width": 1920, "height": 1080, "fps": 30,
  "voice": "voice.mp3",                 # optional: narration (the user's), starts at 0
  "music": "music.mp3", "music_db": -20, "duck": true,   # optional: bed, ducked under the voice
  "sfx": [{"src": "whoosh.wav", "at": 4.2, "db": -6}],   # optional: one-shots
  "grade": {"sat": 1.1, "contrast": 1.05, "gamma": 1.0, "bright": 0.0, "vignette": 0.25, "warm": 0.0},
  "grain": 0,                            # 0..30, film grain strength
  "captions": "captions.ass",            # optional: burnt-in subtitles (make them with render_edl.py captions)
  "clips": [                             # back to back on the main track, in order
    {"src": "broll/s001/mixkit_1.mp4", "dur": 2.3, "in": 0.0,
     "move": "zoom_in",                  # none | zoom_in | zoom_out | pan_left | pan_right | pan_up | pan_down | punch
     "zoom": 1.10,                       # end scale of the move (punch: instant scale for the whole clip)
     "fit": "cover",                     # cover (crop to fill) | contain (blurred fill behind)
     "speed": 1.0,                       # 0.5 = slow motion
     "transition": "cut", "tdur": 0.25,  # into this clip: cut | fade (crossfade) | dip (via black) | flash (via white)
     "color": "#101010"},                # src "color" = a plain card of that colour (for text-card devices)
    ...
  ],
  "overlays": [                          # on top, at absolute times (lower thirds, titles rendered with alpha)
    {"src": "overlays/title.webm", "start": 3.0, "dur": 2.0, "x": 0, "y": 0}
  ]
}
Paths are relative to the EDL file. Stills (jpg/png/webp) get the move over their duration.
--preview renders at 960x540 / veryfast for a quick look. The output always has the EDL's total length.
"""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))   # helper modules live in scripts/lib
import frontdoor  # noqa: E402  (shared CPU priority + sub-commands)
if __name__ == "__main__":
    frontdoor.start("render_edl.py", frontdoor.RENDER_EDL, "EDL.json --out OUT.mp4   (assemble the edit)")
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

IMG = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        sys.stderr.write(" ".join(map(str, cmd))[:600] + "\n" + p.stderr[-2500:] + "\n")
        raise SystemExit(f"ffmpeg failed ({p.returncode})")
    return p


def probe_dur(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(p.stdout.strip())
    except ValueError:
        return 0.0


def move_filter(c, W, H, dur, fps):
    """Scale to 'cover' at 2x, apply the move with a per-frame crop, scale back down (2x avoids crop jitter)."""
    mv, z = c.get("move", "none"), float(c.get("zoom", 1.08))
    W2, H2 = W * 2, H * 2
    if c.get("fit") == "contain":
        base = (f"split[a][b];[a]scale={W2}:{H2}:force_original_aspect_ratio=increase,crop={W2}:{H2},boxblur=40:2,"
                f"eq=brightness=-0.08[bg];[b]scale={W2}:{H2}:force_original_aspect_ratio=decrease[fg];"
                f"[bg][fg]overlay=(W-w)/2:(H-h)/2,")
    else:
        base = f"scale={W2}:{H2}:force_original_aspect_ratio=increase,crop={W2}:{H2},"
    p = f"(t/{dur:.3f})"  # 0 -> 1 over the clip
    if mv in ("zoom_in", "zoom_out"):
        s = f"(1+({z}-1)*{p})" if mv == "zoom_in" else f"({z}-({z}-1)*{p})"
        f = (f"scale=w='trunc({W2}*{s}/2)*2':h='trunc({H2}*{s}/2)*2':eval=frame,"
             f"crop={W2}:{H2}:x='(iw-{W2})/2':y='(ih-{H2})/2'")
    elif mv.startswith("pan_"):
        f = f"scale={int(W2 * z) // 2 * 2}:{int(H2 * z) // 2 * 2},"
        ex, ey = "(iw-ow)", "(ih-oh)"
        x = {"pan_left": f"{ex}*(1-{p})", "pan_right": f"{ex}*{p}"}.get(mv, f"{ex}/2")
        y = {"pan_up": f"{ey}*(1-{p})", "pan_down": f"{ey}*{p}"}.get(mv, f"{ey}/2")
        f += f"crop={W2}:{H2}:x='{x}':y='{y}'"
    elif mv == "punch":
        f = f"scale={int(W2 * z) // 2 * 2}:{int(H2 * z) // 2 * 2},crop={W2}:{H2}"
    else:
        f = "null"
    return base + f + f",scale={W}:{H}:flags=lanczos,fps={fps},format=yuv420p,setsar=1"


def render_clip(c, i, base, tmp, W, H, fps, dur, vcodec):
    out = tmp / f"c{i:04d}.mp4"
    src = c.get("src", "")
    if src == "color":
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
               f"color=c={c.get('color', '#000000').replace('#', '0x')}:s={W}x{H}:r={fps}:d={dur:.3f}"]
        vf = "format=yuv420p,setsar=1"
    else:
        path = (base / src).resolve()
        if not path.exists():
            raise SystemExit(f"clip {i}: missing {path}")
        speed = float(c.get("speed", 1.0))
        if path.suffix.lower() in IMG:
            cmd = ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(fps), "-t", f"{dur:.3f}", "-i", str(path)]
        else:
            need = dur * speed
            total = probe_dur(path)
            t_in = float(c.get("in", 0))
            if total and total - t_in < need - 0.05:     # too short: never loop, never hold the last frame
                if total >= need + 0.05:
                    t_in = max(0.0, total - need - 0.05)                    # 1. an earlier in-point
                elif total - 0.05 >= 0.8 * dur:
                    speed = max(0.8, (total - 0.05) / dur)                  # 2. slowed, at least 0.8x
                    t_in = 0.0
                else:
                    raise SystemExit(f"clip {i}: {path.name} has {total:.2f} s, the shot needs {need:.2f} s "
                                     f"(more than a 0.8x slow-down covers): pick a longer clip or shorten the shot")
                print(f"clip {i}: {path.name} too short from {float(c.get('in', 0)):.2f} s: in {t_in:.2f} s, speed {speed:.2f}")
            cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{t_in:.3f}", "-i", str(path)]
        vf = (f"setpts=PTS/{speed}," if speed != 1.0 and path.suffix.lower() not in IMG else "") + move_filter(c, W, H, dur, fps)
    cmd += ["-filter_complex" if ";" in vf or "[" in vf else "-vf", vf if "[" not in vf else f"[0:v]{vf}[v]"]
    if "[" in vf:
        cmd += ["-map", "[v]"]
    cmd += ["-t", f"{dur:.3f}", "-an", *vcodec, str(out)]
    run(cmd)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("edl")
    ap.add_argument("--out", required=True)
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--keep", action="store_true", help="keep the temp clip renders")
    a = ap.parse_args()
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg not on PATH")
    edl_path = Path(a.edl).resolve()
    E = json.loads(edl_path.read_text(encoding="utf-8"))
    base = edl_path.parent
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
    import host
    host.no_edl((base, Path(a.out).resolve().parent, Path.cwd()), sum(float(c["dur"]) for c in E["clips"]))
    W, H, fps = int(E.get("width", 1920)), int(E.get("height", 1080)), int(E.get("fps", 30))
    if a.preview:
        W, H = W // 2, H // 2
    vcodec = ["-c:v", "libx264", "-preset", "veryfast" if a.preview else "medium", "-crf", "23" if a.preview else "17",
              "-pix_fmt", "yuv420p"]
    out = Path(a.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / f"_{out.stem}_clips"
    tmp.mkdir(exist_ok=True)
    clips = E["clips"]

    # 1. each clip on its own (a crossfade needs the overlap: the clip is rendered longer by its transition)
    files, durs = [], []
    for i, c in enumerate(clips):
        d = float(c["dur"])
        nxt = clips[i + 1] if i + 1 < len(clips) else {}
        extra = float(nxt.get("tdur", 0.25)) if nxt.get("transition") == "fade" else 0.0
        files.append(render_clip(c, i, base, tmp, W, H, fps, d + extra, vcodec))
        durs.append(d)
        print(f"  clip {i + 1}/{len(clips)}  {c.get('src', '')[:60]}  {d:.2f}s", flush=True)
    total = sum(durs)

    # 2. join: crossfades with xfade, dips / flashes with fades, cuts back to back
    inputs, fc, last, t = [], [], None, 0.0
    for i, f in enumerate(files):
        inputs += ["-i", str(f)]
        c, td = clips[i], float(clips[i].get("tdur", 0.25))
        lab = f"[{i}:v]"
        if c.get("transition") in ("dip", "flash") and i > 0:
            col = "white" if c["transition"] == "flash" else "black"
            fc.append(f"{lab}fade=t=in:st=0:d={td / 2:.3f}:color={col}[f{i}]")
            lab = f"[f{i}]"
        nxt = clips[i + 1] if i + 1 < len(clips) else {}
        if nxt.get("transition") in ("dip", "flash"):
            col = "white" if nxt["transition"] == "flash" else "black"
            ntd = float(nxt.get("tdur", 0.25))
            fc.append(f"{lab}fade=t=out:st={durs[i] - ntd / 2:.3f}:d={ntd / 2:.3f}:color={col}[g{i}]")
            lab = f"[g{i}]"
        if last is None:
            last = lab
        elif c.get("transition") == "fade":
            fc.append(f"{last}{lab}xfade=transition=fade:duration={td:.3f}:offset={t:.3f}[x{i}]")
            last = f"[x{i}]"
        else:
            fc.append(f"{last}{lab}concat=n=2:v=1:a=0[x{i}]")
            last = f"[x{i}]"
        t += durs[i]

    # 3. overlays, grade, grain, captions
    k = len(files)
    for j, o in enumerate(E.get("overlays", [])):
        inputs += ["-itsoffset", f"{float(o['start']):.3f}", "-i", str((base / o["src"]).resolve())]
        st, en = float(o["start"]), float(o["start"]) + float(o.get("dur", 3))
        sc = "" if not a.preview else ",scale=iw/2:ih/2"
        fc.append(f"[{k}:v]format=rgba{sc}[o{j}]")
        fc.append(f"{last}[o{j}]overlay=x={int(o.get('x', 0)) // (2 if a.preview else 1)}:"
                  f"y={int(o.get('y', 0)) // (2 if a.preview else 1)}:enable='between(t,{st:.3f},{en:.3f})':eof_action=pass[ov{j}]")
        last, k = f"[ov{j}]", k + 1
    g = E.get("grade") or {}
    post = []
    if g:
        post.append(f"eq=saturation={g.get('sat', 1)}:contrast={g.get('contrast', 1)}:gamma={g.get('gamma', 1)}:"
                    f"brightness={g.get('bright', 0)}")
        if g.get("warm"):
            w = float(g["warm"])
            post.append(f"colorbalance=rm={w * 0.3:.3f}:bm={-w * 0.3:.3f}:rh={w * 0.2:.3f}:bh={-w * 0.2:.3f}")
        if g.get("vignette"):
            post.append(f"vignette=angle={0.2 + 0.6 * float(g['vignette']):.3f}")
    if E.get("grain"):
        post.append(f"noise=alls={int(E['grain'])}:allf=t")
    if E.get("captions"):
        cap = str((base / E["captions"]).resolve()).replace("\\", "/").replace(":", "\\:")
        post.append(f"subtitles='{cap}'" + (f":original_size={W * 2}x{H * 2}" if a.preview else ""))
    if post:
        fc.append(f"{last}{','.join(post)}[vout]")
        last = "[vout]"

    # 4. audio: voice, ducked music, sfx
    aud, amix = [], []
    if E.get("voice"):
        inputs += ["-i", str((base / E["voice"]).resolve())]
        aud.append(f"[{k}:a]aresample=48000[va]")
        amix.append("[va]")
        vk, k = k, k + 1
    if E.get("music"):
        inputs += ["-stream_loop", "-1", "-i", str((base / E["music"]).resolve())]
        aud.append(f"[{k}:a]aresample=48000,volume={E.get('music_db', -20)}dB[mu]")
        if E.get("voice") and E.get("duck", True):
            aud.append("[va]asplit[va][vsc]")
            aud.append("[mu][vsc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[md]")
            amix.append("[md]")
        else:
            amix.append("[mu]")
        k += 1
    for s in E.get("sfx", []):
        inputs += ["-i", str((base / s["src"]).resolve())]
        ms = int(float(s["at"]) * 1000)
        aud.append(f"[{k}:a]aresample=48000,volume={s.get('db', -6)}dB,adelay={ms}|{ms}[s{k}]")
        amix.append(f"[s{k}]")
        k += 1
    if amix:
        aud.append(f"{''.join(amix)}amix=inputs={len(amix)}:normalize=0:duration=longest,"
                   f"atrim=0:{total:.3f},alimiter=limit=0.95[aout]")
    graph = ";".join(fc + aud)
    cmd = ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", last]
    if amix:
        cmd += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-t", f"{total:.3f}", "-r", str(fps), *vcodec, "-movflags", "+faststart", str(out)]
    run(cmd)
    if not a.keep:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"-> {out}  ({probe_dur(out):.2f}s, expected {total:.2f}s)")


if __name__ == "__main__":
    main()
