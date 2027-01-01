#!/usr/bin/env python3
"""
pod_pipeline.py - route C (shot book) on the pod: no clip is ever encoded on this PC, nothing big is uploaded at the end.

Builders register CUT LISTS (source file + in point + length + crop) instead of encoding clips. Each `sync` uploads the
new source media (content-addressed: sha1, so a file used by 3 sections goes up once), the project's text files and the
cut lists, then the pod cuts and encodes every new clip in parallel, in the background. When the book is ready,
`render` splits the film at shot boundaries into N parts, renders them in parallel on the pod (a failed or short part
is rendered again automatically), applies the finish (look PNG, grain, fade) per part as each part lands, joins the
parts by stream copy, muxes the mix and downloads ONLY final.mp4 (parallel ranged download).

    # once per film, at film minute 0 (pod-dev.mjs does the pod; this script never reads the API key)
    python pod_pipeline.py up --state myfilm                     # 32 vCPU GPU pod, self-destruct after --hours (3)

    # in a builder's shot file / cut script, INSTEAD of ffmpeg -c:v libx264 ... assets/c3_x.mp4:
    from pod_pipeline import Cuts
    C = Cuts(PROJECT, "c3")                                     # -> PROJECT/build/cuts/c3.json
    C.cut("c3_room", r"...broll/c3/SOURCE.mp4", ss=0.3, dur=2.3, vf="crop=568:320:70:40")
    C.check("c3_room")                                       # optional: scdet + strip on the SOURCE window, decode only
    C.save()                                                    # (cut() saves too) the shot uses "c3_room" as before

    # as each section is booked (or any time: it is incremental and idempotent; it returns in seconds when nothing changed)
    python pod_pipeline.py sync PROJECT --state myfilm [--head clip1.mp4 --head clip2.mp4]

    # the book is ready (shotbook.py book passed): render + finish + download, nothing else
    python pod_pipeline.py render PROJECT --state myfilm --audio mix.wav --look-png vignette.png --grain 2 --fade 0.4 \\
           --black 0 --out final.mp4 [--parts 6] [--workers 5] [--prelook]

    python pod_pipeline.py scan PROJECT --state myfilm           # source-cut scan of every footage window, on the pod
    python pod_pipeline.py snap PROJECT --state myfilm --at 1,2.5 [--out DIR]   # stills on the pod's copy
    python pod_pipeline.py status PROJECT --state myfilm
    python pod_pipeline.py down --state myfilm                   # reap the pod

Cut entry: {"name": "c3_room", "src": "<local path>", "ss": 0.3, "dur": 2.3, "vf": "crop=...", "url": "<optional>"}
  ss/dur null = the whole file. vf = filters BEFORE the house conform (scale+crop to 1920x1080, fps 30). The pod runs
  exactly the builders' command: ffmpeg -ss SS -t DUR -i SRC -an -vf "VF,scale=1920:1080:force_original_aspect_ratio=
  increase,crop=1920:1080,fps=30" -c:v libx264 -crf 18 -g 15 -pix_fmt yuv420p assets/NAME.mp4
  "url": if the source came from a public URL, the pod fetches it itself (datacenter bandwidth) and checks the sha1;
  the upload is the fallback.

What goes up: cut-list sources (whole files, once per hash), every non-clip file of PROJECT/assets (images, page
captures, fonts, gsap; once per hash), the project's text (index.html, compositions/, theme.css, *.json: a few MB
gzipped), --head renders (already approved parts that come before the book, e.g. clip 1 and 2), and at render time the
mix as AAC 192k (the same single AAC encode finish_film.py would do, made locally in ~5 s: ~14 MB instead of a 166 MB
WAV). Never an encoded video clip.

The finish is finish_film.py's, applied per part: same look PNG overlay, eq grade / vignette, temporal grain, fade to
black ending --black s before the end, H.264 CRF 16 preset medium BT.709, AAC 192k, +faststart. The audio receipt is
checked locally first (recorded_audio.verify on the mix) and written next to the final file after the download
(recorded_audio.record), so qa_gate / run.py see the same receipt as with finish_film.py.

Local work (sha1 of new files, tar streams, one AAC encode) runs below normal priority. Times of every phase are
appended to PROJECT/build/pod_pipeline_times.json.
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = Path(os.environ.get("CODE_VIDEO_STUDIO", str(Path.home() / "code-video-studio")))
POD_DEV = STUDIO / "tools" / "pod-dev.mjs"
GIT_BIN = Path(r"C:/Program Files/Git/usr/bin")
SSH = str(GIT_BIN / "ssh.exe") if (GIT_BIN / "ssh.exe").exists() else "ssh"
SSH_KEY = str(Path.home() / ".ssh" / "runpod_ed25519")
SSH_OPTS = ["-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR",
            "-o", "ServerAliveInterval=15", "-o", "ConnectTimeout=20", "-o", "Compression=no"]
ROOT = "/root/pp"                 # on the pod: blobs/, cutcache/, <slug>/
HF = "hyperframes@0.8.162"
CONFORM = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30"
CUT_ENC = "-c:v libx264 -crf 18 -g 15 -pix_fmt yuv420p"
TEXT_EXT = {".html", ".css", ".json", ".js", ".txt", ".md"}
T0 = time.time()


def log(m):
    print(f"[{time.time() - T0:6.1f}s] {m}", flush=True)


def low():
    try:
        from priority import apply
        apply("below")
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- cut lists (builder side)
class Cuts:
    """a section's cut list: PROJECT/build/cuts/<section>.json"""

    def __init__(self, project, section):
        self.f = Path(project) / "build" / "cuts" / f"{section}.json"
        self.section = section
        self.rows = {}
        if self.f.exists():
            for c in json.loads(self.f.read_text(encoding="utf-8")).get("cuts", []):
                self.rows[c["name"]] = c

    def cut(self, name, src, ss=None, dur=None, vf="", url=None):
        if name.endswith(".mp4"):
            name = name[:-4]
        src = Path(src).resolve()
        if not src.exists():
            raise FileNotFoundError(src)
        self.rows[name] = dict(name=name, src=str(src).replace("\\", "/"), ss=None if ss is None else float(ss),
                               dur=None if dur is None else float(dur), vf=(vf or "").strip().rstrip(","), **({"url": url} if url else {}))
        self.save()
        return name

    def save(self):
        self.f.parent.mkdir(parents=True, exist_ok=True)
        self.f.write_text(json.dumps({"section": self.section, "cuts": list(self.rows.values())}, indent=1), encoding="utf-8")

    def check(self, name, strip=None):
        """scdet hits inside the window + a 2 fps strip, decoded from the SOURCE (no encode)"""
        c = self.rows[name]
        vf = (c["vf"] + "," if c["vf"] else "") + CONFORM
        pre = (["-ss", str(c["ss"])] if c["ss"] is not None else []) + (["-t", str(c["dur"])] if c["dur"] is not None else [])
        r = subprocess.run(["ffmpeg", "-v", "error", *pre, "-i", c["src"], "-an", "-vf",
                            vf + ",scale=480:-2,scdet=threshold=10,metadata=print:file=-", "-f", "null", "-"],
                           capture_output=True, text=True, errors="replace")
        hits = [float(x) for x in re.findall(r"lavfi\.scd\.time=([\d.]+)", r.stdout)]
        hits = [h for h in hits if 0.04 < h < (c["dur"] or 1e9) - 0.04]
        if strip:
            subprocess.run(["ffmpeg", "-v", "error", "-y", *pre, "-i", c["src"], "-an", "-vf", vf + ",fps=2,scale=320:-1,tile=6x1",
                            "-frames:v", "1", str(strip)])
        return hits


# ---------------------------------------------------------------- pod access
def pod_state(name):
    f = STUDIO / "tools" / (f".pod-dev-{name}.json" if name else ".pod-dev.json")
    if not f.exists():
        raise SystemExit(f"no pod state {f.name}: python pod_pipeline.py up --state {name}")
    s = json.loads(f.read_text())
    if not s.get("ip"):
        raise SystemExit(f"pod {s.get('id')} has no ssh address yet")
    return s


def ssh_argv(s, cmd):
    return [SSH, "-i", SSH_KEY, "-p", str(s["port"]), *SSH_OPTS, f"root@{s['ip']}", cmd]


def sh(s, cmd, timeout=600, tries=3, check=True):
    """run a shell command on the pod (retried on ssh failures)"""
    for k in range(tries):
        try:
            r = subprocess.run(ssh_argv(s, cmd), capture_output=True, text=True, errors="replace", timeout=timeout,
                               stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            r = None
        if r is not None and (r.returncode != 255):
            if check and r.returncode:
                raise RuntimeError(f"pod command failed ({r.returncode}): {cmd[:200]}\n{r.stderr[-1500:]}")
            return r.stdout
        time.sleep(2 + 3 * k)
    raise RuntimeError(f"ssh to the pod failed {tries} times: {cmd[:120]}")


def put_bytes(s, data, remote):
    p = subprocess.run(ssh_argv(s, f"mkdir -p $(dirname {remote}) && cat > {remote}.tmp && mv {remote}.tmp {remote}"),
                       input=data, capture_output=True, timeout=300)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors="replace")[-500:])


def tar_stream(s, items, remote_dir, gz=False):
    """items = [(local_path, arcname)] -> one ssh stream, extracted under remote_dir (atomic per stream)"""
    inc = f"{remote_dir}/.in{os.getpid()}_{threading.get_ident() % 100000}"
    cmd = f"mkdir -p {inc} && tar -x{'z' if gz else ''}f - -C {inc} && cp -alf {inc}/. {remote_dir}/ && rm -rf {inc}"
    p = subprocess.Popen(ssh_argv(s, cmd), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        with tarfile.open(fileobj=p.stdin, mode="w|gz" if gz else "w|", bufsize=1 << 20) as tf:
            for path, arc in items:
                tf.add(str(path), arcname=arc, recursive=False)
        p.stdin.close()
    except BrokenPipeError:
        pass
    out, err = p.communicate(timeout=3600)
    if p.returncode:
        raise RuntimeError(f"upload stream failed: {err.decode(errors='replace')[-500:]}")


def upload_blobs(s, files, streams=4):
    """files = {sha1+ext: local path}; K parallel tar streams balanced by size"""
    if not files:
        return 0
    groups = [[] for _ in range(max(1, min(streams, len(files))))]
    sizes = [0] * len(groups)
    for blob, path in sorted(files.items(), key=lambda kv: -os.path.getsize(kv[1])):
        k = sizes.index(min(sizes))
        groups[k].append((path, blob))
        sizes[k] += os.path.getsize(path)
    with ThreadPoolExecutor(len(groups)) as ex:
        list(ex.map(lambda g: tar_stream(s, g, f"{ROOT}/blobs"), groups))
    return sum(sizes)


def download(s, remote, local, streams=4):
    """ranged parallel download of one pod file (byte ranges over K ssh streams), sha1-checked"""
    size, digest = sh(s, f"stat -c %s {remote} && sha1sum {remote} | cut -d' ' -f1").split()
    size = int(size)
    n = max(1, min(streams, size // (8 << 20) or 1))
    step = -(-size // n)
    parts = [Path(f"{local}.part{k}") for k in range(n)]

    def get(k):
        off, ln = k * step, min(step, size - k * step)
        cmd = f"tail -c +{off + 1} {remote} | head -c {ln}"
        for t in range(3):
            with open(parts[k], "wb") as fo:
                r = subprocess.run(ssh_argv(s, cmd), stdout=fo, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
            if r.returncode == 0 and parts[k].stat().st_size == ln:
                return
            time.sleep(2)
        raise RuntimeError(f"download range {k} failed")
    with ThreadPoolExecutor(n) as ex:
        list(ex.map(get, range(n)))
    h = hashlib.sha1()
    with open(local, "wb") as fo:
        for p in parts:
            with open(p, "rb") as fi:
                for chunk in iter(lambda: fi.read(1 << 20), b""):
                    h.update(chunk)
                    fo.write(chunk)
            p.unlink()
    if h.hexdigest() != digest:
        raise RuntimeError("download sha1 mismatch")
    return size


# ---------------------------------------------------------------- hashing (cached by size + mtime)
class Hashes:
    def __init__(self, project):
        self.f = Path(project) / "build" / ".pod_pipeline" / "hashes.json"
        self.d = json.loads(self.f.read_text()) if self.f.exists() else {}

    def __call__(self, path):
        p = Path(path)
        st = p.stat()
        key = str(p.resolve())
        v = self.d.get(key)
        if v and v[0] == st.st_size and v[1] == st.st_mtime_ns:
            return v[2]
        h = hashlib.sha1()
        with open(p, "rb") as fi:
            for chunk in iter(lambda: fi.read(4 << 20), b""):
                h.update(chunk)
        self.d[key] = [st.st_size, st.st_mtime_ns, h.hexdigest()]
        return self.d[key][2]

    def save(self):
        self.f.parent.mkdir(parents=True, exist_ok=True)
        self.f.write_text(json.dumps(self.d))


def blob_name(h, path):
    return h + Path(path).suffix.lower()


def slug_of(project, slug=None):
    if slug:
        return slug
    p = Path(project).resolve()
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", f"{p.parent.name}-{p.name}")[:60]


def times_log(project, row):
    f = Path(project) / "build" / "pod_pipeline_times.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    rows = json.loads(f.read_text()) if f.exists() else []
    rows.append(dict(row, at=time.strftime("%Y-%m-%d %H:%M:%S")))
    f.write_text(json.dumps(rows, indent=1))


# ---------------------------------------------------------------- sync
def collect(project, cuts_dir, heads):
    """-> manifest (what the pod project needs) + {blob: local path}"""
    pr = Path(project)
    H = Hashes(project)
    need, assets, cuts, head_rows = {}, {}, [], []
    clip_names = set()
    for f in sorted(Path(cuts_dir).glob("*.json")):
        for c in json.loads(f.read_text(encoding="utf-8")).get("cuts", []):
            b = blob_name(H(c["src"]), c["src"])
            need[b] = c["src"]
            cuts.append(dict(c, blob=b, section=f.stem))
            clip_names.add(c["name"] + ".mp4")
    for p in sorted((pr / "assets").glob("*")) if (pr / "assets").exists() else []:
        if p.is_file() and p.name not in clip_names:
            if p.suffix.lower() == ".mp4":
                print(f"  WARN assets/{p.name} is a local video file: register it as a cut instead (uploaded as is)")
            b = blob_name(H(p), p)
            need[b] = str(p)
            assets[p.name] = b
    for k, h in enumerate(heads or []):
        b = blob_name(H(h), h)
        need[b] = str(h)
        head_rows.append(dict(file=str(h), blob=b))
    H.save()
    dup = len(cuts) and len({c["blob"] for c in cuts})
    return dict(assets=assets, cuts=cuts, heads=head_rows), need, dup


def text_items(project):
    pr = Path(project)
    out = []
    for p in pr.rglob("*"):
        rel = p.relative_to(pr)
        if not p.is_file() or rel.parts[0] in ("assets", "renders", "snaps", "node_modules", ".hyperframes") or \
                (len(rel.parts) > 1 and rel.parts[1] == ".pod_pipeline"):
            continue
        if p.suffix.lower() in TEXT_EXT:
            out.append((p, str(rel).replace("\\", "/")))
    return out


def push_text(s, slug, project, files, post=""):
    """ONE ssh call: the project's text + pod_side.py + json files (manifest, job) -> the pod, then `post` (detached)"""
    import io
    inc = f"{ROOT}/{slug}/.in{os.getpid()}"
    cmd = (f"mkdir -p {inc} {ROOT}/{slug}/project && tar -xzf - -C {inc} && mv {inc}/_pp/pod_side.py {ROOT}/pod_side.py && "
           f"cp -f {inc}/_pp/*.json {ROOT}/{slug}/ && rm -rf {inc}/_pp && cp -alf {inc}/. {ROOT}/{slug}/project/ && rm -rf {inc}")
    if "job.json" in files:
        cmd += f" && rm -f {ROOT}/{slug}/render.json {ROOT}/{slug}/audio.json"
    if post:
        cmd += f" && cd {ROOT} && (setsid nohup sh -c '{post}' > /dev/null 2>&1 < /dev/null &)"
    p = subprocess.Popen(ssh_argv(s, cmd), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    with tarfile.open(fileobj=p.stdin, mode="w|gz") as tf:
        for path, arc in text_items(project):
            tf.add(str(path), arcname=arc, recursive=False)
        extra = {"_pp/pod_side.py": (HERE / "lib" / "pod_side.py").read_bytes()}
        extra.update({f"_pp/{k}": json.dumps(v).encode() for k, v in files.items()})
        for arc, data in extra.items():
            ti = tarfile.TarInfo(arc)
            ti.size, ti.mtime = len(data), int(time.time())
            tf.addfile(ti, io.BytesIO(data))
    p.stdin.close()
    _, err = p.communicate(timeout=600)
    if p.returncode:
        raise RuntimeError(f"text push failed: {err.decode(errors='replace')[-800:]}")


def apply_cmd(slug):
    return f"flock {ROOT}/{slug}.lock python3 pod_side.py apply {slug} > {ROOT}/{slug}/apply.log 2>&1"


def do_sync(a, s=None, wait=False, extra=None, job=None):
    """hash -> list the pod's blobs -> upload the new ones (parallel streams) -> one call: text + manifest [+ job], then the
    pod cuts (and renders, with a job) in the background. extra = {blob: local path} uploaded with the rest."""
    low()
    t = time.time()
    s = s or pod_state(a.state)
    slug = slug_of(a.project, a.slug)
    man, need, _ = collect(a.project, a.cuts or Path(a.project) / "build" / "cuts", a.head)
    need.update(extra or {})
    t_hash = time.time() - t
    have = set(sh(s, f"mkdir -p {ROOT}/blobs/.dl {ROOT}/{slug} && ls {ROOT}/blobs").split())
    # sources with a public URL: the pod fetches them itself (sha1-checked); what it cannot get goes up
    urls = {c["blob"]: c["url"] for c in man["cuts"] if c.get("url") and c["blob"] not in have}
    if urls:
        push_text(s, slug, a.project, {"fetch.json": urls})
        have |= set(sh(s, f"cd {ROOT} && python3 pod_side.py fetch {slug}", timeout=1800, check=False).split())
    todo = {b: p for b, p in need.items() if b not in have}
    t1 = time.time()
    nbytes = upload_blobs(s, todo, a.streams)
    t_up = time.time() - t1
    t2 = time.time()
    files = {"manifest.json": man}
    post = apply_cmd(slug)
    if job:
        files["job.json"] = job
        post = (f"{post}; flock {ROOT}/{slug}.lock python3 pod_side.py render {slug} "
                f"> {ROOT}/{slug}/render.log 2>&1")
    push_text(s, slug, a.project, files, post)
    t_push = time.time() - t2
    row = dict(step="sync" + ("+launch" if job else ""), slug=slug, files_up=len(todo), mb_up=round(nbytes / 1e6, 1),
               files_known=len(need) - len(todo), hash_s=round(t_hash, 1), upload_s=round(t_up, 1), push_s=round(t_push, 1),
               wall_s=round(time.time() - t, 1), cuts=len(man["cuts"]),
               mbps=round(nbytes / 1e6 / t_up, 2) if t_up > 0.5 and nbytes else None)
    log(f"sync {slug}: {len(todo)} new files ({nbytes / 1e6:.1f} MB in {t_up:.0f} s), {len(need) - len(todo)} already on the pod, "
        f"{len(man['cuts'])} cuts, text pushed; the pod {'cuts, then renders' if job else 'cuts in the background'}")
    times_log(a.project, row)
    if wait:
        wait_apply(s, slug)
    return s, slug, man


def wait_apply(s, slug, quiet=False):
    """one blocking call: returns when no apply runs for this slug"""
    t = time.time()
    out = sh(s, f"sleep 1; flock {ROOT}/{slug}.lock cat {ROOT}/{slug}/apply.json", timeout=3600, check=False)
    try:
        j = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        j = {}
    if j.get("failed"):
        raise SystemExit(f"pod cuts failed: {j['failed']}")
    if not quiet:
        log(f"pod cuts ready ({j.get('encoded', 0)} encoded, {j.get('cached', 0)} cached, waited {time.time() - t:.0f} s)")
    return j


def watch(s, slug, t_max=3600):
    """one long ssh session streaming render.json changes (reconnects if it drops)"""
    t0, last, st = time.time(), "", {}
    while time.time() - t0 < t_max:
        p = subprocess.Popen(ssh_argv(s, f"cd {ROOT} && python3 pod_side.py watch {slug}"), stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True)
        for ln in p.stdout:
            try:
                st = json.loads(ln)
            except ValueError:
                continue
            if st.get("line") and st["line"] != last:
                last = st["line"]
                log(last)
            if st.get("state") in ("done", "failed"):
                p.kill()
                return st
        p.wait()
        time.sleep(2)
    raise SystemExit("pod render over the time limit")


# ---------------------------------------------------------------- render
def encode_audio(mix, total, out):
    """the one AAC encode of the mix (what finish_film.py does in its final mux), here, ~5 s"""
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mix), "-vn", "-af", f"apad,atrim=0:{total:.4f}", "-c:a", "aac",
                        "-b:a", "192k", str(out)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-800:])


def nframes(f):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout.strip()
    return int(o.split(",")[0] or 0)


def prep_audio(a, s, slug):
    """receipt check + ONE AAC encode of the mix + upload; the pod's join is waiting for audio.json"""
    import recorded_audio
    rows = recorded_audio.verify(a.audio)             # credited sources, unchanged since the mix
    idx = (Path(a.project) / "index.html").read_text(encoding="utf-8")
    frames = round(float(re.search(r'id="stage"[^>]*data-duration="([\d.]+)"', idx).group(1)) * a.fps)
    total = (frames + sum(nframes(h) for h in a.head or [])) / a.fps
    m4a = Path(a.project) / "build" / ".pod_pipeline" / "mix.m4a"
    m4a.parent.mkdir(parents=True, exist_ok=True)
    encode_audio(a.audio, total, m4a)
    blob = hashlib.sha1(m4a.read_bytes()).hexdigest() + ".m4a"
    upload_blobs(s, {blob: str(m4a)}, 1)
    put_bytes(s, json.dumps({"blob": blob}).encode(), f"{ROOT}/{slug}/audio.json")
    return rows


def do_render(a):
    low()
    import recorded_audio  # noqa: F401  (fails early if the helper is missing)
    t = time.time()
    phases = {}
    s = pod_state(a.state)
    slug = slug_of(a.project, a.slug)
    extra, look_blob = {}, None
    if a.look_png:
        look_blob = hashlib.sha1(Path(a.look_png).read_bytes()).hexdigest() + ".png"
        extra[look_blob] = a.look_png
    job = dict(parts=a.parts, workers=a.workers, fps=a.fps, quality=a.quality, retries=a.retries, audio=None,
               audio_expected=bool(a.audio), look=look_blob, grade=a.grade, vignette=a.vignette, grain=a.grain, fade=a.fade,
               black=a.black, crf=a.crf, preset=a.preset, prelook=a.prelook, hf=HF)
    s, slug, man = do_sync(a, s, extra=extra, job=job)  # last section's files + look, then cut -> render on the pod
    phases["sync_launch"] = round(time.time() - t, 1)
    rows = None
    if a.audio:                                         # while the pod renders: the mix goes up
        t1 = time.time()
        rows = prep_audio(a, s, slug)
        phases["audio_prep_overlapped"] = round(time.time() - t1, 1)
    t3 = time.time()
    st = watch(s, slug)
    if st.get("state") == "failed":
        raise SystemExit(f"pod render failed: {st.get('error')}\n" + sh(s, f"tail -30 {ROOT}/{slug}/render.log", check=False))
    phases["pod_until_final"] = round(time.time() - t, 1)
    phases.update({f"pod_{k}": v for k, v in (st.get("phases") or {}).items()})
    t4 = time.time()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    size = download(s, f"{ROOT}/{slug}/out/final.mp4", out, a.streams)
    phases["download"] = round(time.time() - t4, 1)
    if rows is not None:
        recorded_audio.record(out, rows)
    got = nframes(out)
    want = st.get("frames")
    phases["total"] = round(time.time() - t, 1)
    log(f"-> {out} ({size / 1e6:.1f} MB, {got} frames, planned {want}); "
        + ", ".join(f"{k} {v}s" for k, v in phases.items() if not k.startswith(("pod_render_p", "pod_finish_s"))))
    times_log(a.project, dict(step="render", slug=slug, out=str(out), mb=round(size / 1e6, 1), frames=got, planned=want,
                              parts=st.get("parts_info"), workers=st.get("workers"), retries=st.get("retries"),
                              preset=a.preset, **phases))
    if want and got != want:
        raise SystemExit(f"final has {got} frames, {want} planned")
    if not (a.head or a.grade or a.look_png):           # a browser on a rented machine can lose the transparency of a cut-out for some pictures, and reports nothing
        import film_true
        if film_true.say(a.project, out):
            raise SystemExit(f"repair it here, a minute: python {Path(film_true.__file__).as_posix()} {Path(a.project).as_posix()} {out.as_posix()} --repair {out.with_name(out.stem + '_whole.mp4').as_posix()}")


# ---------------------------------------------------------------- scan / snap / status / up / down
def do_scan(a):
    s = pod_state(a.state)
    slug = slug_of(a.project, a.slug)
    wait_apply(s, slug, quiet=True)
    out = sh(s, f"python3 {ROOT}/pod_side.py scan {slug}", timeout=1800)
    rep = json.loads(out)
    f = Path(a.project) / "build" / "pod_scan.json"
    f.write_text(json.dumps(rep, indent=1))
    for b in rep["blocking"]:
        print("  BLOCK", b)
    log(f"scan: {rep['windows']} footage windows, {len(rep['blocking'])} with a source cut -> {f}")
    sys.exit(1 if rep["blocking"] else 0)


def do_snap(a):
    s = pod_state(a.state)
    slug = slug_of(a.project, a.slug)
    do_sync(a, s, wait=True)
    rdir = f"{ROOT}/{slug}/_snap{os.getpid()}"
    sh(s, f"cd {ROOT}/{slug}/project && HYPERFRAMES_EXTRACT_CACHE_DIR={ROOT}/hfcache HYPERFRAMES_NO_AUTO_INSTALL=1 HYPERFRAMES_NO_UPDATE_CHECK=1 npx -y {HF} snapshot . "
          f"--browser-gpu --timeout 300000 --no-end --describe false --keep -o {rdir} --at {a.at} > {rdir}.log 2>&1 && "
          f"cd {rdir} && for f in *.png; do ffmpeg -loglevel error -y -i \"$f\" -q:v 3 \"${{f%.png}}.jpg\" && rm \"$f\"; done",
       timeout=1800)
    out = Path(a.out or Path(a.project) / "snaps")
    out.mkdir(parents=True, exist_ok=True)
    p = subprocess.run(ssh_argv(s, f"cd {rdir} && tar -cf - *.jpg && rm -rf {rdir} {rdir}.log"), capture_output=True)
    import io
    with tarfile.open(fileobj=io.BytesIO(p.stdout)) as tf:
        tf.extractall(out)
    log(f"snapshots -> {out}")


def do_status(a):
    s = pod_state(a.state)
    slug = slug_of(a.project, a.slug)
    print(sh(s, f"cat {ROOT}/{slug}/apply.json {ROOT}/{slug}/render.json 2>/dev/null; echo; du -sh {ROOT}/blobs {ROOT}/cutcache 2>/dev/null; "
                f"nproc; nvidia-smi --query-gpu=name,utilization.gpu --format=csv,noheader", check=False))


def node_pod_dev(args, state):
    env = dict(os.environ, POD_DEV_STATE=state)
    return subprocess.run(["node", str(POD_DEV), *args], cwd=str(STUDIO), env=env).returncode


def do_up(a):
    rc = node_pod_dev(["up", "--vcpu", str(a.vcpu), "--hours", str(a.hours)] + (["--gpus", a.gpus] if a.gpus else []), a.state)
    if rc:
        sys.exit(rc)
    s = pod_state(a.state)
    # cuts use ffmpeg 8.x like the builders' PCs (7.x starts many -ss cuts one frame earlier); renders keep pod-dev's ffmpeg
    print(sh(s, "mkdir -p /root/pp/bin && cd /tmp && for v in 8.1 8.0; do curl -fsSL -o ff8.tar.xz https://github.com/BtbN/"
                "FFmpeg-Builds/releases/download/latest/ffmpeg-n$v-latest-linux64-gpl-$v.tar.xz && break; done && tar -xJf "
                "ff8.tar.xz && cp ffmpeg-n*-linux64-gpl-*/bin/ffmpeg ffmpeg-n*-linux64-gpl-*/bin/ffprobe /root/pp/bin/ && "
                "/root/pp/bin/ffmpeg -version | head -1; python3 --version", timeout=900, check=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    def common(p, project=True):
        if project:
            p.add_argument("project")
        p.add_argument("--state", default="vsr", help="pod-dev state name (POD_DEV_STATE): one pod per film")
        p.add_argument("--slug", help="the project's folder name on the pod (default: parent-project)")
        p.add_argument("--cuts", help="cut-list folder (default PROJECT/build/cuts)")
        p.add_argument("--head", action="append", help="an approved render that comes BEFORE the book (repeat, in order)")
        p.add_argument("--streams", type=int, default=4, help="parallel ssh streams for uploads and the download")
    p = sp.add_parser("up")
    common(p, project=False)
    p.add_argument("--vcpu", type=int, default=32)
    p.add_argument("--hours", type=float, default=3)
    p.add_argument("--gpus")
    p = sp.add_parser("down")
    common(p, project=False)
    common(sp.add_parser("sync"))
    p = sp.add_parser("render")
    common(p)
    p.add_argument("--out", required=True)
    p.add_argument("--audio", help="the mix (mix_audio.py), with its .audio.json receipt")
    p.add_argument("--look-png")
    p.add_argument("--grade", default="")
    p.add_argument("--vignette", type=float, default=0.0)
    p.add_argument("--grain", type=float, default=0.0)
    p.add_argument("--fade", type=float, default=3.5)
    p.add_argument("--black", type=float, default=1.0)
    p.add_argument("--crf", type=int, default=16)
    p.add_argument("--preset", default="faster", help="x264 preset of the finish (finish_film.py: medium; faster = 1.6x, "
                   "SSIM 0.991 vs medium with grain 2, slightly smaller file)")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--quality", default="looks")
    p.add_argument("--parts", type=int, default=0, help="parallel part renders (default: vCPUs / 6, 2..8)")
    p.add_argument("--workers", type=int, default=0, help="Chrome workers per part (default: vCPUs / parts, 2..8)")
    p.add_argument("--retries", type=int, default=2, help="re-renders of a failed or short part")
    p.add_argument("--prelook", action="store_true", help="also make final_prelook.mp4 ON THE POD (not downloaded)")
    common(sp.add_parser("scan"))
    common(sp.add_parser("status"))
    p = sp.add_parser("snap")
    common(p)
    p.add_argument("--at", required=True)
    p.add_argument("--out")
    a = ap.parse_args()
    if a.cmd == "up":
        return do_up(a)
    if a.cmd == "down":
        sys.exit(node_pod_dev(["down"], a.state))
    if a.cmd == "sync":
        return do_sync(a)
    if a.cmd == "render":
        import origin_check
        import host
        host.no_export(a.project)
        origin_check.require(a.project)              # rule R20: placeholder text filling the frame
        import gatekeeper
        job = gatekeeper.before_join(a.project)      # the lock of every render script: a film job only after a clean `run.py look`
        code = do_render(a)
        gatekeeper.joined(job, a.out)
        return code
    if a.cmd == "scan":
        return do_scan(a)
    if a.cmd == "snap":
        return do_snap(a)
    if a.cmd == "status":
        return do_status(a)


if __name__ == "__main__":
    main()
