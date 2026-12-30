#!/usr/bin/env python3
"""
pod_side.py - the pod half of pod_pipeline.py (stdlib only; uploaded to /root/pp/pod_side.py by every sync).

    python3 pod_side.py fetch SLUG     sources with a public URL -> blobs/ (sha1-checked), prints the blobs it got
    python3 pod_side.py apply SLUG     manifest -> project/assets: links every uploaded asset, cuts + encodes every new
                                       clip in parallel (cache keyed by source sha1 + in/out + filters) -> apply.json
    python3 pod_side.py scan SLUG      scdet over every footage window of shots.json -> JSON on stdout
    python3 pod_side.py render SLUG    job.json -> parts at shot boundaries, rendered in parallel (failed/short parts
                                       re-rendered), finished per part as each lands, joined by stream copy, mix muxed
                                       -> out/final.mp4; progress in render.json
Layout: /root/pp/blobs/<sha1><ext>, /root/pp/cutcache/<key>.mp4, /root/pp/<slug>/{project,parts,out,cache}/
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path("/root/pp")
BLOBS = ROOT / "blobs"
CACHE = ROOT / "cutcache"
HFCACHE = ROOT / "hfcache"          # HyperFrames' extracted-frame cache, shared by snapshots, parts and re-renders
CONFORM = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30"
CUT_FFMPEG = "/root/pp/bin/ffmpeg" if os.path.exists("/root/pp/bin/ffmpeg") else "ffmpeg"   # ffmpeg 8.x (pod_pipeline up); Path.exists() raises for a user who may not read /root


def _ffver():
    try:
        return run([CUT_FFMPEG, "-version"]).stdout.split()[2]
    except (IndexError, OSError):
        return "?"


ENC_TAG = None
def _cpus():
    """the container's CPU quota (RunPod shows the whole host in nproc)"""
    try:
        q, p = Path("/sys/fs/cgroup/cpu.max").read_text().split()[:2]
        if q != "max":
            return max(1, int(int(q) / int(p)))
    except (OSError, ValueError):
        pass
    try:
        q = int(Path("/sys/fs/cgroup/cpu/cpu.cfs_quota_us").read_text())
        p = int(Path("/sys/fs/cgroup/cpu/cpu.cfs_period_us").read_text())
        if q > 0:
            return max(1, q // p)
    except (OSError, ValueError):
        pass
    return os.cpu_count() or 8


NPROC = _cpus()


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace", **kw)


def nframes(f):
    o = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets",
             "-of", "csv=p=0", str(f)]).stdout.strip()
    try:
        return int(o.split(",")[0])
    except ValueError:
        return 0


def link(src, dst):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() or dst.is_symlink():
        if dst.is_file() and os.path.samefile(src, dst):
            return
        dst.unlink()
    os.link(src, dst)


def sha1(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(4 << 20), b""):
            h.update(c)
    return h.hexdigest()


# ---------------------------------------------------------------- fetch
def fetch(slug):
    urls = json.loads((ROOT / slug / "fetch.json").read_text())
    tmp = BLOBS / ".dl"
    tmp.mkdir(parents=True, exist_ok=True)

    def one(item):
        blob, url = item
        out = tmp / blob
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (render-pod)"})
            with urllib.request.urlopen(req, timeout=60) as r, open(out, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            if sha1(out) == blob.split(".")[0]:
                os.replace(out, BLOBS / blob)
                return blob
        except Exception:  # noqa: BLE001
            pass
        out.unlink(missing_ok=True)
        return None
    with ThreadPoolExecutor(8) as ex:
        for b in ex.map(one, urls.items()):
            if b:
                print(b)


# ---------------------------------------------------------------- apply (assets + cuts)
def cut_key(c):
    global ENC_TAG
    ENC_TAG = ENC_TAG or "x264-crf18-g15-yuv420p-ffmpeg" + _ffver().split(".")[0].lstrip("n")
    return hashlib.sha1(json.dumps([c["blob"], c.get("ss"), c.get("dur"), c.get("vf") or "", ENC_TAG]).encode()).hexdigest()


def encode_cut(c):
    out = CACHE / (cut_key(c) + ".mp4")
    if out.exists():
        return "cached", c["name"], out
    vf = ((c.get("vf") or "").rstrip(",") + "," if c.get("vf") else "") + CONFORM
    pre = (["-ss", str(c["ss"])] if c.get("ss") is not None else []) + (["-t", str(c["dur"])] if c.get("dur") is not None else [])
    tmp = out.with_suffix(f".{os.getpid()}.tmp.mp4")
    r = run([CUT_FFMPEG, "-nostdin", "-v", "error", "-y", *pre, "-i", str(BLOBS / c["blob"]), "-an", "-vf", vf, "-c:v", "libx264",
             "-crf", "18", "-g", "15", "-pix_fmt", "yuv420p", "-threads", "4", str(tmp)])
    if r.returncode or not tmp.exists():
        tmp.unlink(missing_ok=True)
        return "failed", c["name"], r.stderr[-300:]
    os.replace(tmp, out)
    return "encoded", c["name"], out


def apply(slug):
    t = time.time()
    S = ROOT / slug
    man = json.loads((S / "manifest.json").read_text())
    A = S / "project" / "assets"
    A.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    missing = []
    for name, blob in man["assets"].items():
        if (BLOBS / blob).exists():
            link(BLOBS / blob, A / name)
        else:
            missing.append(name)
    cuts = man["cuts"]
    todo = [c for c in cuts if (BLOBS / c["blob"]).exists()]
    missing += [c["name"] for c in cuts if not (BLOBS / c["blob"]).exists()]
    res = {"encoded": 0, "cached": 0, "failed": []}
    with ThreadPoolExecutor(max(2, NPROC // 4)) as ex:
        for kind, name, out in ex.map(encode_cut, todo):
            if kind == "failed":
                res["failed"].append(f"{name}: {out}")
                continue
            res[kind] += 1
            link(out, A / f"{name}.mp4")
    res.update(missing=missing, secs=round(time.time() - t, 1), cuts=len(cuts), assets=len(man["assets"]))
    (S / "apply.json").write_text(json.dumps(res))
    print(json.dumps(res))


# ---------------------------------------------------------------- scan (source cuts inside footage windows)
def source_cuts(path, t0, t1, thr=10):
    r = run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t0 - 0.2):.3f}", "-to", f"{t1 + 0.2:.3f}", "-i", str(path),
             "-vf", f"scdet=threshold={thr},metadata=print:file=-", "-an", "-f", "null", "-"])
    base = max(0, t0 - 0.2)
    cuts = [base + float(m) for m in re.findall(r"lavfi\.scd\.time=([\d.]+)", r.stdout)]
    return [c for c in cuts if t0 + 0.04 < c < t1 - 0.04]


def scan(slug):
    P = ROOT / slug / "project"
    recs = json.loads((P / "shots.json").read_text())["shots"]
    wins = [(r["id"], w) for r in recs for w in ((r.get("meta") or {}).get("windows") or [])]

    def one(x):
        sid, w = x
        return [f"{sid}: source cut at {c:.2f} s inside {w['src']} {w['in']:.2f}-{w['out']:.2f} (a stray shot on screen): "
                "move the window" for c in source_cuts(P / w["src"], w["in"], w["out"])]
    with ThreadPoolExecutor(NPROC) as ex:
        blocking = [b for bs in ex.map(one, wins) for b in bs]
    print(json.dumps({"windows": len(wins), "blocking": blocking}))


# ---------------------------------------------------------------- render
CLIP_RE = re.compile(r'<div id="[^"]*" class="clip"[^>]*data-composition-src="[^"]*"[^>]*></div>\n?')


class Status:
    def __init__(self, f):
        self.f, self.d, self.lock = f, {"state": "running", "phases": {}, "retries": 0}, threading.Lock()

    def set(self, **kw):
        with self.lock:
            self.d.update(kw)
            tmp = self.f.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d))
            os.replace(tmp, self.f)


def split_parts(clips, total_f, n, fade_from_f):
    """part boundaries at shot starts no other shot lies over, as close as possible to k * total / n; never inside the ending's fade"""
    # a card that lights up over the end of the shot before it (R18) shares its first frames with that shot: cutting the film
    # there would leave that shot out of the second part, and the picture would vanish in one frame
    starts = sorted({c[0] for c in clips if 0 < c[0] < fade_from_f and not any(o[0] < c[0] < o[1] for o in clips)})
    cuts = []
    for k in range(1, n):
        target = total_f * k / n
        best = min((s for s in starts if s not in cuts and (not cuts or s > cuts[-1])), key=lambda s: abs(s - target), default=None)
        if best is not None:
            cuts.append(best)
    b = [0] + sorted(set(cuts)) + [total_f]
    return [(b[i], b[i + 1]) for i in range(len(b) - 1) if b[i + 1] > b[i]]


def part_index(idx, clips, f0, f1, fps, origin):
    """the shots in [f0, f1) on a timeline that starts at `origin` (<= f0; frames before f0 are an empty lead-in)"""
    keep = []
    for s, e, div in clips:
        if f0 <= s < f1:
            div = re.sub(r'data-start="[\d.]+"', f'data-start="{(s - origin) / fps:.8f}"', div, count=1)
            keep.append(div if div.endswith("\n") else div + "\n")
    body = CLIP_RE.sub("", idx)
    dur = (f1 - origin) / fps
    body = re.sub(r'(<main id="stage"[^>]*data-duration=")[\d.]+(")', rf"\g<1>{dur:.8f}\g<2>", body, count=1)
    body = re.sub(r'(<main id="stage"[^>]*>\n?)', lambda m: m.group(1) + "".join(keep), body, count=1)
    body = re.sub(r"tl\.set\(\{\},\{\},[\d.]+\)", f"tl.set({{}},{{}},{dur:.8f})", body)
    return body


def finish_cmd(src, out, want, have, job, fade_st, prelook=None, lead=0):
    """finish_film.py's chain on one segment: trim to `want` frames (clone at most 2 missing), look, grain, fade"""
    fps = job["fps"]
    pad = ",tpad=stop_mode=clone:stop=2" if have < want else ""
    inputs = ["-i", str(src)]
    if job.get("look"):
        inputs += ["-loop", "1", "-i", str(BLOBS / job["look"])]
    fc = f"[0:v]setpts=PTS-STARTPTS{pad},trim=start_frame={lead}:end_frame={lead + want},setpts=PTS-STARTPTS,fps={fps:g},format=yuv420p[cat0]"
    look = []
    if job.get("grade"):
        look.append(f"eq={job['grade']}")
    if job.get("vignette", 0) > 0 and not job.get("look"):
        import math
        look.append(f"vignette=angle={min(1.2, 0.15 + 0.85 * job['vignette']) * math.pi / 2:.4f}:mode=forward:eval=init")
    fc += ";[cat0]split=2[cat][raw]" if prelook else ";[cat0]null[cat]"
    chain = "[cat]" + (",".join(look) if look else "null")
    if job.get("look"):
        chain += "[lk0];[lk0][1:v]overlay=0:0:format=auto:shortest=1"
    if job.get("grain", 0) > 0:
        chain += f",noise=alls={job['grain']:g}:allf=t:all_seed=7"
    if fade_st is not None:
        chain += f",fade=t=out:st={fade_st:.4f}:d={job['fade']:.4f}:color=black"
    chain += ",format=yuv420p[v]"
    fc += ";" + chain
    thr = str(max(4, NPROC // 4))
    enc = ["-c:v", "libx264", "-preset", job.get("preset", "medium"), "-crf", str(job.get("crf", 16)), "-pix_fmt", "yuv420p",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv", "-threads", thr,
           "-r", f"{fps:g}"]
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", *inputs, "-filter_complex", fc, "-map", "[v]", *enc, "-frames:v", str(want),
           "-an", str(out)]
    if prelook:
        cmd += ["-map", "[raw]", *enc, "-frames:v", str(want), "-an", str(prelook)]
    return cmd


def render(slug):
    t0 = time.time()
    S = ROOT / slug
    P = S / "project"
    job = json.loads((S / "job.json").read_text())
    man = json.loads((S / "manifest.json").read_text())
    st = Status(S / "render.json")
    fps = job["fps"]
    out_dir, parts_dir, cache_dir = S / "out", S / "parts", S / "cache"
    for d in (out_dir, parts_dir):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    try:
        idx = (P / "index.html").read_text()
        total_f = round(float(re.search(r'id="stage"[^>]*data-duration="([\d.]+)"', idx).group(1)) * fps)
        clips = []
        for m in CLIP_RE.finditer(idx):
            div = m.group(0)
            s = round(float(re.search(r'data-start="([\d.]+)"', div).group(1)) * fps)
            e = s + round(float(re.search(r'data-duration="([\d.]+)"', div).group(1)) * fps)
            clips.append((s, e, div))
        heads = man.get("heads") or []
        head_f = [nframes(BLOBS / h["blob"]) for h in heads]
        film_f = sum(head_f) + total_f
        fade_from = film_f - round((job["black"] + job["fade"]) * fps)
        n = job["parts"] or max(2, min(8, NPROC // 6))
        workers = job["workers"] or max(2, min(8, NPROC // n))
        parts = split_parts(clips, total_f, n, fade_from - sum(head_f))
        st.set(frames=film_f, parts_info=[[a, b] for a, b in parts], workers=workers, nproc=NPROC,
               line=f"render {len(parts)} parts x {workers} workers on {NPROC} vCPU ({total_f} frames + {sum(head_f)} head)")
        segs = []          # (kind, src, want, film_offset_f)
        off = 0
        for h, f in zip(heads, head_f):
            segs.append(("head", BLOBS / h["blob"], f, off, 0))
            off += f
        for k, (a, b) in enumerate(parts):
            d = parts_dir / f"p{k}"
            d.mkdir()
            for item in P.iterdir():
                if item.name in ("renders", ".hyperframes", "index.html"):
                    continue
                if item.is_dir():
                    subprocess.run(["cp", "-al", str(item), str(d / item.name)], check=True)
                else:
                    os.link(item, d / item.name)
            # part timeline starts at its first shot. (A whole-second origin with a trimmed empty lead-in was tried to
            # keep the full render's 8-decimal starts; a local A/B test matched the draft WORSE, so it is off. The
            # lead-in path stays: origin < a renders a - origin empty frames that the finish trims.)
            origin = a
            (d / "index.html").write_text(part_index(idx, clips, a, b, fps, origin))
            segs.append(("part", d, b - a, off, a - origin))
            off += b - a
        progress = {}

        def fin(k, src, want, offset, lead=0):
            have = nframes(src) - lead
            end = offset + want
            fade_st = None
            if job.get("fade", 0) > 0 and end > fade_from >= offset:
                fade_st = (fade_from - offset) / fps
            pl = out_dir / f"pl{k:02d}.mp4" if job.get("prelook") else None
            cmd = finish_cmd(src, out_dir / f"f{k:02d}.mp4", want, have, job, fade_st, pl, lead)
            r = run((["nice", "-n", "19"] if segs[k][0] == "head" else []) + cmd)
            if r.returncode:
                raise RuntimeError(f"finish of segment {k} failed: {r.stderr[-800:]}")
            got = nframes(out_dir / f"f{k:02d}.mp4")
            if got != want:
                raise RuntimeError(f"segment {k}: finished {got} frames, {want} planned")
            return got

        def render_part(k, d, want, offset, lead=0):
            out = out_dir / f"r{k:02d}.mp4"
            tries = job.get("retries", 2) + 1
            for attempt in range(tries):
                tr = time.time()
                logf = d / f"render{attempt}.log"
                hf = "hyperframes" if shutil.which("hyperframes") else f"npx -y {job['hf']}"
                cmd = (f"cd {d} && HYPERFRAMES_NO_AUTO_INSTALL=1 HYPERFRAMES_NO_UPDATE_CHECK=1 {hf} render . "
                       f"--fps {fps} --quality {job['quality']} --workers {workers} --browser-gpu --output {out} "
                       f"--frames-cache-dir {HFCACHE} > {logf} 2>&1")
                p = subprocess.Popen(["bash", "-c", cmd])
                while p.poll() is None:
                    time.sleep(3)
                    try:
                        txt = logf.read_text(errors="replace").replace("\r", "\n")
                        m = re.findall(r"frame (\d+)/(\d+)", txt)
                        if m:
                            progress[k] = int(m[-1][0])
                    except OSError:
                        pass
                    done = sum(progress.values())
                    st.set(line=f"rendering: {done}/{total_f} frames ({time.time() - t0:.0f} s)")
                have = nframes(out) - lead if out.exists() else 0
                if p.returncode == 0 and abs(have - want) <= 0 or (p.returncode == 0 and 0 < want - have <= 2 and attempt == tries - 1):
                    progress[k] = want
                    st.d["phases"][f"render_p{k}"] = round(time.time() - tr, 1)
                    return out
                st.set(retries=st.d["retries"] + 1,
                       line=f"part {k}: exit {p.returncode}, {have}/{want} frames: rendering it again (attempt {attempt + 2})")
                out.unlink(missing_ok=True)
            raise RuntimeError(f"part {k} failed {tries} times; see {d}/render*.log")

        def seg(k):
            kind, src, want, offset, lead = segs[k]
            if kind == "part":
                src = render_part(k, src, want, offset, lead)
            tf = time.time()
            fin(k, src, want, offset, lead)
            st.d["phases"][f"finish_s{k}"] = round(time.time() - tf, 1)
            return k
        with ThreadPoolExecutor(len(segs)) as ex:
            list(ex.map(seg, range(len(segs))))
        t_join = time.time()
        if job.get("audio_expected") and not job.get("audio"):
            st.set(line="all parts finished; waiting for the mix")
            while not (S / "audio.json").exists():
                if time.time() - t_join > 1800:
                    raise RuntimeError("no mix uploaded within 30 min")
                time.sleep(1)
            job["audio"] = json.loads((S / "audio.json").read_text())["blob"]
        st.d["phases"]["wait_audio"] = round(time.time() - t_join, 1)
        t_join = time.time()
        (out_dir / "list.txt").write_text("".join(f"file 'f{k:02d}.mp4'\n" for k in range(len(segs))))
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(out_dir / "list.txt")]
        if job.get("audio"):
            cmd += ["-i", str(BLOBS / job["audio"]), "-map", "0:v", "-map", "1:a"]
        cmd += ["-c", "copy", "-movflags", "+faststart", str(out_dir / "final.mp4")]
        r = run(cmd)
        if r.returncode:
            raise RuntimeError("join failed: " + r.stderr[-800:])
        if job.get("prelook"):
            (out_dir / "list_pl.txt").write_text("".join(f"file 'pl{k:02d}.mp4'\n" for k in range(len(segs))))
            run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(out_dir / "list_pl.txt"),
                 "-c", "copy", "-movflags", "+faststart", str(out_dir / "final_prelook.mp4")])
        got = nframes(out_dir / "final.mp4")
        st.d["phases"].update(join=round(time.time() - t_join, 1), pod_total=round(time.time() - t0, 1))
        if got != film_f:
            raise RuntimeError(f"final has {got} frames, {film_f} planned")
        st.set(state="done", line=f"final.mp4: {got} frames, {(out_dir / 'final.mp4').stat().st_size / 1e6:.1f} MB "
                                  f"({time.time() - t0:.0f} s on the pod)")
    except Exception as e:  # noqa: BLE001
        st.set(state="failed", error=str(e)[-2000:])
        raise


def watch(slug):
    """stream render.json to the caller whenever it changes, until done / failed"""
    f, last, t = ROOT / slug / "render.json", None, time.time()
    while True:
        try:
            txt = f.read_text()
        except OSError:
            txt = json.dumps({"state": "waiting", "line": "the pod is cutting the last clips"})
        if txt != last:
            print(txt, flush=True)
            last = txt
            try:
                if json.loads(txt).get("state") in ("done", "failed"):
                    return
            except ValueError:
                pass
        if time.time() - t > 3600:
            return
        time.sleep(1)


if __name__ == "__main__":
    cmd, slug = sys.argv[1], sys.argv[2]
    {"fetch": fetch, "apply": apply, "scan": scan, "render": render, "watch": watch}[cmd](slug)
