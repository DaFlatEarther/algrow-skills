"""An object or a person taken out of its photo, with a sheet to look at.

    python source.py cutout IN.jpg [IN2.jpg ...] --out DIR [--model NAME] [--max 2400]
    python source.py cutout --batch LIST.txt --out DIR [--wait 600]         one job for a whole film, in the background

--batch   a text file with one picture a line (`PHOTO.jpg` or `PHOTO.jpg > name`, # for a remark). Start it in the first minutes
          of a film: it reads the list again after each picture, so whoever finds a photo adds a line, and with --wait SECONDS it
          stays for new lines that long. The model is loaded once. A line `END` ends it. DIR/_batch.txt says what is ready.
A picture that was cut out before (the same file content, model and size) comes from the store in a moment. One model works at a
time on this machine, a second call waits. It takes a quarter of the CPU threads, 4 at most (--threads N), or the graphics card
when onnxruntime has a provider for it (onnxruntime-gpu, onnxruntime-directml; --cpu leaves it alone).

The model is birefnet-general-lite, or isnet-general-use when only that one is on this computer. When the model runs out of
memory, or its process dies, the pictures that are left go to isnet-general-use by themselves (about 1 GB of memory instead
of 4). A model that is on the disk, wherever rembg ever put it, is used from there and never fetched again; `--model` names
another one (read its licence first: bria-rmbg may not be used in commercial work).
Writes DIR/<name>.png (the old background's colour taken out of the edge when pymatting is installed) and DIR/_cutouts.jpg,
every result on green with its faults named by asset_check.py, and a question where only the eye can tell: a second thing that
came along (two large parts, or one that hangs on at a narrow place), a piece that stayed in the photo. LOOK at it: hair, hands,
thin parts, a side that fades out. Needs: rembg, onnxruntime."""
import argparse
import hashlib
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import priority  # noqa: E402

FIRST, SMALL = "birefnet-general-lite", "isnet-general-use"
STORE, STORE_MB = priority.POWER_FILE.parent / "cutouts", 1500
CARDS = ("CUDAExecutionProvider", "ROCMExecutionProvider", "DmlExecutionProvider")


def on_disk(name):
    """the model file, in any folder rembg uses or has used"""
    homes = [os.environ.get("REMBG_HOME"), os.environ.get("U2NET_HOME"), Path.home() / ".rembg", Path.home() / ".u2net",
             os.path.join(os.environ["XDG_DATA_HOME"], "rembg") if os.environ.get("XDG_DATA_HOME") else None]
    for h in filter(None, homes):
        h = Path(h).expanduser()
        for f in sorted(h.rglob("*.onnx")) if h.is_dir() else []:
            if f.stem in (name, name + "-2.0") and f.stat().st_size > 1e6:
                return f
    return None


def work(name, most, threads, cpu):
    """the child process: one model; reads a line "PHOTO|RESULT.png" at a time, and prints one when it is done"""
    import numpy as np
    import onnxruntime as ort
    from PIL import Image, ImageOps
    from rembg import new_session
    from rembg.sessions import sessions_class
    f = on_disk(name)
    if f:                                                  # whatever the version of rembg and its folders: this file
        for c in sessions_class:
            if c.name() == name:
                c.download_models = classmethod(lambda cls, *a, **k: str(f))
    so = ort.SessionOptions()
    so.enable_cpu_mem_arena = so.enable_mem_pattern = False     # else the memory of one picture is kept for the next, and grows
    so.intra_op_num_threads, so.inter_op_num_threads = threads, 1
    so.add_session_config_entry("session.intra_op.allow_spinning", "0")      # a thread that waits lets the others have the processor
    card = [] if cpu else [c for c in CARDS if c in ort.get_available_providers()]
    try:
        s = new_session(name, sess_opts=so, providers=[*card, "CPUExecutionProvider"])
    except Exception as e:  # noqa: BLE001  (a card without its libraries, or without memory)
        if not card:
            raise
        print(f"note {card[0]} does not work here ({str(e).splitlines()[0][:120]}): the processor does it", flush=True)
        s = new_session(name, sess_opts=so, providers=["CPUExecutionProvider"])
    print(f"on {s.inner_session.get_providers()[0].replace('ExecutionProvider', '')}", flush=True)
    for line in sys.stdin:
        p, _, out = line.rstrip("\r\n").rpartition("|")
        try:
            im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
        except Exception as e:  # noqa: BLE001
            print(f"bad {p}|{str(e)[:150]}", flush=True)
            continue
        im.thumbnail((most, most), Image.LANCZOS)
        a = np.asarray(s.predict(im)[0].convert("L")).astype(np.float64) / 255
        a = np.clip((a - .04) / .92, 0, 1)
        rgb = np.asarray(im).astype(np.float64) / 255
        try:
            from pymatting import estimate_foreground_ml
            rgb = estimate_foreground_ml(rgb, a)
        except Exception:  # noqa: BLE001  (not installed: the edge keeps a little of the old background)
            pass
        tmp = f"{out}.{os.getpid()}.png"
        Image.fromarray((np.dstack([np.clip(rgb, 0, 1), a]) * 255).round().astype(np.uint8), "RGBA").save(tmp)
        os.replace(tmp, out)
        print("done", p, flush=True)


class Model:
    """the child with its model, kept from picture to picture"""

    def __init__(self, name, most, threads, cpu):
        self.name, self.err = name, []
        env = dict(os.environ, OMP_NUM_THREADS=str(threads), NUMBA_NUM_THREADS=str(threads), OPENBLAS_NUM_THREADS=str(threads), PYTHONIOENCODING="utf-8")
        self.p = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--child", name, "--max", str(most), "--threads", str(threads), "--out", "-"] + ["--cpu"] * cpu,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", env=env)
        self.said = queue.Queue()
        threading.Thread(target=lambda: ([self.said.put(x.strip()) for x in self.p.stdout], self.said.put(None)), daemon=True).start()
        threading.Thread(target=lambda: self.err.extend(x.strip() for x in self.p.stderr if x.strip()), daemon=True).start()

    def cut(self, photo, out):
        """"" when it is done, "bad ..." for a picture nobody can read, else None: the model died"""
        try:
            self.p.stdin.write(f"{photo}|{out}\n")
            self.p.stdin.flush()
        except OSError:
            return None
        while True:
            x = self.said.get()
            if x is None:
                self.p.wait()
                return None
            if x.startswith("done "):
                return ""
            if x.startswith("bad "):
                return x
            print(f"  {x}", flush=True)

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(20)
        except (OSError, subprocess.TimeoutExpired):
            self.p.kill()


def kept(photo, name, most):
    """where the result of this picture is kept: named by its content, the model and the size"""
    return STORE / f"{hashlib.sha1(Path(photo).read_bytes() + f'|{name}|{most}|2'.encode()).hexdigest()[:24]}.png"


def tidy():
    room = STORE_MB * 1e6
    for f in sorted(STORE.glob("*.png"), key=lambda f: -f.stat().st_mtime):
        room -= f.stat().st_size
        if room < 0:
            f.unlink(missing_ok=True)


def lines(path):
    """the list: [(photo, name of the result)], and whether it says END"""
    out, base = [], Path(path).resolve().parent
    for x in Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines():
        x = x.strip()
        if x == "END":
            return out, True
        if x and not x.startswith("#"):
            f, _, n = x.partition(" > ")
            f = f.strip().strip('"')
            if os.name == "nt" and f[:1] == "/" and f[2:3] == "/" and f[1].isalpha():        # /c/Users/...: what Git Bash writes for C:/Users/...
                f = f"{f[1]}:{f[2:]}"
            f = Path(f)
            out.append((str(f if f.is_absolute() or f.exists() else base / f), n.strip().removesuffix(".png") or f.stem))
    return out, False


def main(argv=None):
    ap = argparse.ArgumentParser(prog="source.py cutout", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*"); ap.add_argument("--out", required=True); ap.add_argument("--model")
    ap.add_argument("--max", type=int, default=2400, help="longest side of the result, px"); ap.add_argument("--child", help=argparse.SUPPRESS)
    ap.add_argument("--batch", metavar="LIST", help="a text file with one picture a line"); ap.add_argument("--wait", type=float, default=0, help="with --batch: seconds to stay for new lines")
    ap.add_argument("--threads", type=int, default=0, help="CPU threads (default a quarter, 4 at most)"); ap.add_argument("--cpu", action="store_true", help="never the graphics card")
    a = ap.parse_args(argv)
    n = a.threads or max(1, min(4, priority.threads() // 4))
    if a.child:
        return work(a.child, a.max, n, a.cpu)
    if not a.files and not a.batch:
        ap.error("which pictures? name them, or give a list with --batch")
    priority.apply()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); STORE.mkdir(parents=True, exist_ok=True)
    first = a.model or (SMALL if on_disk(SMALL) and not on_disk(FIRST) else FIRST)
    names, made, failed, seen, model, last, photo = list(dict.fromkeys((first, SMALL))), [], {}, set(), None, time.time(), {}
    t0, stored = time.time(), 0

    def todo():
        L, end = lines(a.batch) if a.batch else ([], True)
        return [x for x in [(f, Path(f).stem) for f in a.files] + L if x not in seen], end

    def ready(f, name, src):
        shutil.copyfile(src, out / f"{name}.png")
        os.utime(src)
        made.append(out / f"{name}.png")
        photo[made[-1]] = f
        if a.batch:
            with open(out / "_batch.txt", "a", encoding="utf-8") as b:
                b.write(f"{name}.png  from {f}\n")
    lock = None
    try:
        while True:
            new, end = todo()
            if not new:
                if end or time.time() - last > a.wait:
                    break
                if model and time.time() - last > 60:      # its memory is free while nothing comes
                    model.close(); model = None
                if lock and not model:
                    lock.__exit__(None, None, None); lock = None
                time.sleep(2)
                continue
            f, name = new[0]
            last = time.time()
            if not Path(f).is_file():
                failed[f] = "no such file"; seen.add(new[0]); continue
            k = kept(f, names[0], a.max)
            if k.exists():
                stored += 1; seen.add(new[0]); ready(f, name, k); continue
            if not lock:
                lock = priority.slot("vsr_cutout", 1, 3600); lock.__enter__()
            if not model:
                print(f"{len(new)} picture(s) with {names[0]}, {n} threads" + ("" if on_disk(names[0]) else ": not on this computer yet, it is fetched once"), flush=True)
                model = Model(names[0], a.max, n, a.cpu)
            r = model.cut(f, k)
            if r is None:                                  # most often for lack of memory: the small model does the rest
                why = (model.err or ["the process died, most often for lack of memory"])[-1][:200]
                print(f"  {names[0]} stopped after {len(made) - stored}: {why}", flush=True)
                model = None
                if len(names) > 1:
                    names.pop(0); continue
                failed.update({x[0]: why for x in new}); break
            seen.add(new[0]); last = time.time()
            if r:
                failed[f] = r[4:].partition("|")[2]
            else:
                ready(f, name, k); print(f"  {name}.png  {time.time() - t0:.0f} s", flush=True)
    finally:
        if model:
            model.close()
        if lock:
            lock.__exit__(None, None, None)
    tidy()
    if made:
        sheet(list(dict.fromkeys(made)), out / "_cutouts.jpg", photo)
        print(f"{len(made)} cut-outs in {time.time() - t0:.0f} s, {stored} of them from the store")
    if failed:
        sys.exit("not cut: " + ", ".join(f"{f} ({w})" for f, w in failed.items()))
    return 0


def doubt(im, photo=None):
    """questions for the eye: did a second thing come along, did a piece of the thing stay in its photo?"""
    import numpy as np
    from PIL import Image, ImageOps
    from scipy import ndimage as nd
    im = im.convert("RGBA")
    im.thumbnail((600, 600))
    a, out = np.asarray(im)[..., 3], []
    thing = np.pad(a > 128, 1)
    parts = lambda m: sorted(np.bincount(nd.label(m)[0].ravel())[1:].tolist(), reverse=True)  # noqa: E731
    S = parts(thing)
    if not S:
        return ["nothing is left of it"]
    deep, all_ = nd.distance_transform_edt(thing), S[0]
    apart = [x for x in S if x > .02 * all_]
    hung = max(([x for x in parts(deep > r * all_ ** .5) if x > .04 * all_] for r in (.02, .03, .04)), key=len)      # what falls off when the edge is taken away
    if len(apart) > 1:
        out.append(f"{len(apart)} separate parts: is this one thing?")
    elif len(hung) > 1:
        out.append(f"a part ({hung[1] / all_:.0%}) hangs on at a narrow place: is this one thing?")
    if photo:
        p = np.asarray(ImageOps.exif_transpose(Image.open(photo)).convert("RGB").resize(im.size), int)
        gone, solid = nd.binary_erosion(a < 20, iterations=3), a > 128
        ground = np.median(p[gone], 0) if gone.any() else 0
        if gone.any() and np.median(np.abs(p[gone] - ground)) < 8:                 # a plain ground: what is not like it, with the thing on three sides, belongs to the thing
            sides = sum(np.maximum.accumulate(solid, x).astype(int) + np.flip(np.maximum.accumulate(np.flip(solid, x), x), x) for x in (0, 1))
            lost = max(parts(gone & (np.abs(p - ground).max(2) > 70) & (sides > 2)), default=0) / all_
            if lost > .02:
                out.append(f"a piece ({lost:.0%}) inside it stayed in the photo: is it torn?")
    return out


def sheet(made, path, photo=None):
    sys.path.insert(0, str(HERE.parent))
    import asset_check as ac
    from PIL import Image, ImageDraw
    W, H, cols = 560, 520, min(4, len(made)); s = Image.new("RGB", (W * cols, H * -(-len(made) // cols)), "#1faa4b"); d = ImageDraw.Draw(s)
    for i, f in enumerate(made):
        r, im = ac.one(f); ask = doubt(im, (photo or {}).get(f)); im.thumbnail((W - 20, H - 80)); x, y = i % cols * W, i // cols * H
        s.paste(im, (x + (W - im.width) // 2, y + 10), im); d.text((x + 10, y + H - 60), f.name[:44], fill="#fff", font_size=20)
        d.text((x + 10, y + H - 32), ", ".join([k for k, _ in r] + ask) or "no fault measured", fill="#ffe14d", font_size=20)
        print(f"  {f}: " + ("; ".join([f"{k} ({w})" for k, w in r] + ask) or "no fault measured"))
    s.save(path, quality=88); print(f"-> LOOK at {path}")


if __name__ == "__main__":
    sys.exit(main())
