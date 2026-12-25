"""An object or a person taken out of its photo, with a sheet to look at.

    python source.py cutout IN.jpg [IN2.jpg ...] --out DIR [--model NAME] [--max 2400]

The model is birefnet-general-lite, or isnet-general-use when only that one is on this computer. When the model runs out of
memory, or its process dies, the pictures that are left go to isnet-general-use by themselves (about 1 GB of memory instead
of 4). A model that is on the disk, wherever rembg ever put it, is used from there and never fetched again; `--model` names
another one (read its licence first: bria-rmbg may not be used in commercial work).
Writes DIR/<name>.png (the old background's colour taken out of the edge when pymatting is installed) and DIR/_cutouts.jpg,
every result on green with its faults named by asset_check.py. LOOK at it: hair, hands, thin parts, a side that fades out.
Needs: rembg, onnxruntime."""
import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIRST, SMALL = "birefnet-general-lite", "isnet-general-use"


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


def work(files, out, name, most):
    """the child process: one model, picture after picture; prints a line per finished file"""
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
    s = new_session(name, sess_opts=so)
    for p in files:
        im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
        im.thumbnail((most, most), Image.LANCZOS)
        a = np.asarray(s.predict(im)[0].convert("L")).astype(np.float64) / 255
        a = np.clip((a - .04) / .92, 0, 1)
        rgb = np.asarray(im).astype(np.float64) / 255
        try:
            from pymatting import estimate_foreground_ml
            rgb = estimate_foreground_ml(rgb, a)
        except Exception:  # noqa: BLE001  (not installed: the edge keeps a little of the old background)
            pass
        Image.fromarray((np.dstack([np.clip(rgb, 0, 1), a]) * 255).round().astype(np.uint8), "RGBA").save(Path(out) / (Path(p).stem + ".png"))
        print("done", p, flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="source.py cutout", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+"); ap.add_argument("--out", required=True); ap.add_argument("--model")
    ap.add_argument("--max", type=int, default=2400, help="longest side of the result, px"); ap.add_argument("--child", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.child:
        return work(a.files, a.out, a.child, a.max)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    first = a.model or (SMALL if on_disk(SMALL) and not on_disk(FIRST) else FIRST)
    left = list(a.files)
    for name in dict.fromkeys((first, SMALL)):
        print(f"{len(left)} picture(s) with {name}" + ("" if on_disk(name) else ": not on this computer yet, it is fetched once"), flush=True)
        p = subprocess.run([sys.executable, str(Path(__file__).resolve()), *left, "--out", str(out), "--max", str(a.max), "--child", name],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
        done = {x[5:].strip() for x in p.stdout.splitlines() if x.startswith("done ")}
        left = [f for f in left if f not in done]
        if not left:
            break
        why = (p.stderr.strip().splitlines() or ["the process died, most often for lack of memory"])[-1][:200]
        print(f"  {name} stopped after {len(done)}: {why}", flush=True)
    made = [out / (Path(f).stem + ".png") for f in a.files if f not in left]
    if made:
        sheet(made, out / "_cutouts.jpg")
    if left:
        sys.exit("not cut: " + ", ".join(left))
    return 0


def sheet(made, path):
    sys.path.insert(0, str(HERE.parent))
    import asset_check as ac
    from PIL import Image, ImageDraw
    W, H, cols = 560, 520, min(4, len(made)); s = Image.new("RGB", (W * cols, H * -(-len(made) // cols)), "#1faa4b"); d = ImageDraw.Draw(s)
    for i, f in enumerate(made):
        r, im = ac.one(f); im.thumbnail((W - 20, H - 80)); x, y = i % cols * W, i // cols * H
        s.paste(im, (x + (W - im.width) // 2, y + 10), im); d.text((x + 10, y + H - 60), f.name[:44], fill="#fff", font_size=20)
        d.text((x + 10, y + H - 32), ", ".join(k for k, _ in r) or "no fault measured", fill="#ffe14d", font_size=20)
        print(f"  {f}: " + ("; ".join(f"{k} ({w})" for k, w in r) or "no fault measured"))
    s.save(path, quality=88); print(f"-> LOOK at {path}")


if __name__ == "__main__":
    sys.exit(main())
