"""
film_look.py - the look of the finished film (lens fringes, grade, vignette, grain, the fade at the end) as one ffmpeg filter for ANY stretch
of the film: a picture gets the same look whichever piece it is in, so pieces can be finished one by one and joined without encoding.

The look is a small file of the kit, style/look.json; every line may be left out:

    {"fringe": [[4, 2], [8, 4]],                 lens fringes: how many pixels wider and higher the green and the blue picture are than the red one
     "grade": "contrast=1.04:saturation=1.02",   ffmpeg eq
     "vignette": 0.35,                           0 none .. 1 heavy; not together with a png
     "png": "look.png",                          a measured vignette: RGBA, the frame size, beside this file
     "grain": 2,                                 strength of the noise
     "footage": {"vignette": 0.16}}              only on plain full-frame footage, laid on by `plain()` of the film (shots/film.py): what the devices of the kit already draw themselves

    python film_look.py measure STYLE [--hd reap/hd] [--sheet look/look_sheet.jpg]     measures all of it on the channel's own sharp clips, writes STYLE/look.json and the sheet
        original | ours without | ours with. In the hour of the kit: once the sharp clips are there (minute 15), and once more when the clips of the devices are filmed: then what the
        devices shade themselves is taken off, so that nothing comes twice. --dry only prints.

The order is always this one: fringes, grade, vignette, png, grain, fade. fast_render.py and finish_film.py take it with --look and the same values
one by one (--grade, --vignette, --look-png, --grain).
"""
import hashlib
import json
import math
import subprocess
from pathlib import Path

NAMES = ("fringe", "grade", "vignette", "png", "grain")
BLOCK_S = 10                                          # the grain starts again, with another seed, every 10 s of the film's own clock
TAGS = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def read(file=None, **own):
    """look.json and the values given one by one (they win) -> the look, only with what does something"""
    L = {}
    if file:
        f = Path(file)
        L = json.loads(f.read_text(encoding="utf-8-sig"))
        odd = set(L) - set(NAMES) - {"footage"}
        if odd:
            raise SystemExit(f"{f}: {', '.join(sorted(odd))} is no part of a look: {', '.join(NAMES)}")
        if L.get("png"):
            L["png"] = str(f.resolve().parent / L["png"])
    L.update({k: v for k, v in own.items() if v})
    if L.get("png"):
        if not Path(L["png"]).is_file():
            raise SystemExit(f"{L['png']} not found")
        L.pop("vignette", None)
    if L.get("fringe") and (len(L["fringe"]) != 2 or any(len(x) != 2 or min(x) < 0 or any(v % 2 for v in x) for x in L["fringe"])):
        raise SystemExit("fringe: [[wider, higher] of green, [wider, higher] of blue], even numbers of pixels")
    return {k: L[k] for k in NAMES if L.get(k)}


def angle(v):
    """how steep ffmpeg's vignette is for a strength 0..1: the light at a distance r (corner = 1) is cos(angle * r) ^ 4"""
    return min(1.2, .15 + .85 * float(v)) * math.pi / 2


def footage_css(file):
    """the shading of plain footage from look.json as a CSS background, '' when there is none"""
    try:
        v = (json.loads(Path(file).read_text(encoding="utf-8-sig")).get("footage") or {}).get("vignette")
    except (OSError, ValueError):
        return ""
    if not v:
        return ""
    stops = ",".join(f"rgba(0,0,0,{1 - math.cos(angle(v) * r) ** 4:.3f}) {r * 100:.0f}%" for r in (0, .2, .35, .5, .65, .8, .9, 1))
    return f"radial-gradient(circle farthest-corner at 50% 50%,{stops})"


def stamp(L):
    """a short name of this look: other values or another png = another name"""
    x = dict(L)
    if x.get("png"):
        x["png"] = hashlib.sha1(Path(x["png"]).read_bytes()).hexdigest()
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:10] if L else "plain"


def ending(total, fade, black):
    """the second in which the fade begins"""
    return max(0.0, total - black - fade)


def grain(k, W, H, fps, first, n):
    """[gr] = noise on a grey ground for the pictures first .. first + n of the film. Its state depends on the film's clock only"""
    block, out, x = max(1, round(BLOCK_S * fps)), [], first
    while x < first + n:
        b, end = x // block, min(first + n, (x // block + 1) * block)
        out.append(f"nullsrc=s={W}x{H}:r={fps},format=yuv420p,lutyuv=y=128:u=128:v=128,noise=alls={k:g}:allf=t:all_seed={7 + b},"
                   f"trim=start_frame={x - b * block}:end_frame={end - b * block},setpts=PTS-STARTPTS[gn{len(out)}]")
        x = end
    clock = f"settb=1/({fps}),setpts=N[gr]"                                        # both sides count pictures, or the merge takes the neighbour's noise
    return ";".join(out) + ";" + "".join(f"[gn{i}]" for i in range(len(out))) + (f"concat=n={len(out)}," if len(out) > 1 else "") + clock


def fringes(L, W, H, src, to):
    """[src] -> [to]: green and blue a few pixels bigger than red, as an old lens draws them"""
    (gw, gh), (bw, bh) = L["fringe"]
    side = lambda p, w, h, x: f"extractplanes={p},format=gray" + (f",scale={W + w}:{H + h}:flags=bicubic,crop={W}:{H}" if w or h else "") + f",setsar=1[{x}]"
    return (f"[{src}]format=gbrp,split=3[fa][fb][fc];[fa]{side('r', 0, 0, 'fr')};[fb]{side('g', gw, gh, 'fg')};[fc]{side('b', bw, bh, 'fu')};"
            f"[fg][fu][fr]mergeplanes=0x001020:gbrp[{to}]")


def graph(L, W, H, fps, first, n, fade_at=None, fade=0.0, src="0:v", png="1:v"):
    """[src] -> [v]: the look on n pictures that begin at picture `first` of the film. fade_at: the film second where the fade to black begins"""
    out, at = [], src
    if L.get("fringe"):
        out.append(fringes(L, W, H, at, "fringed"))
        at = "fringed"
    row = ([f"eq={L['grade']}"] if L.get("grade") else []) + (
        [f"vignette=angle={min(1.2, 0.15 + 0.85 * float(L['vignette'])) * math.pi / 2:.4f}:mode=forward:eval=init"] if L.get("vignette") else [])
    if row:
        out.append(f"[{at}]{','.join(row)}[graded]")
        at = "graded"
    if L.get("png"):
        out.append(f"[{at}][{png}]overlay=format=gbrp[laid]")
        at = "laid"
    if L.get("grain"):
        out.append(f"[{at}]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,settb=1/({fps}),setpts=N[flat];" + grain(float(L["grain"]), W, H, fps, first, n) + ";[flat][gr]blend=all_mode=grainmerge:shortest=1[grained]")
        at = "grained"
    end = ["scale=out_color_matrix=bt709:out_range=tv", "format=yuv420p"]
    if fade_at is not None and fade > 0 and (first + n) / float(fps) > fade_at:
        s = float(first / fps)
        end += [f"setpts=PTS+{s:.6f}/TB", f"fade=t=out:st={fade_at:.4f}:d={fade:.4f}:color=black", "setpts=PTS-STARTPTS"]
    return ";".join(out + [f"[{at}]{','.join(end)}[v]"])


def lay(src, outs, L, W, H, fps, first, n, fade_at=None, fade=0.0, threads=4, small=1080):
    """one piece through the look, into each of outs = [(file, encoder arguments, copy to send: at most `small` lines)] at once"""
    g, k = graph(L, W, H, fps, first, n, fade_at, fade), len(outs)
    g += f";[v]split={k}" + "".join(f"[o{i}]" for i in range(k)) if k > 1 else ";[v]null[o0]"
    end = []
    for i, (f, args, low) in enumerate(outs):
        to = f"o{i}"
        if low and min(W, H) > small:
            g += f";[{to}]scale={f'-2:{small}' if W >= H else f'{small}:-2'}:flags=lanczos,setsar=1[s{i}]"
            to = f"s{i}"
        end += ["-map", f"[{to}]", "-an", *args, *TAGS, "-frames:v", str(n), "-f", "mp4", str(f)]
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-threads", str(threads), "-i", str(src)] + (["-i", L["png"]] if L.get("png") else [])
                       + ["-filter_complex_threads", str(threads), "-filter_complex", g, *end], stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise RuntimeError(f"{Path(src).name}: the look failed: {r.stderr.strip()[-500:]}")


# ------------------------------------------------------------------------------------------------- measured on the channel
# How light falls from the middle (1) to the corner in pictures nobody has shaded: 73 downloads of news, interviews, vines and stock (477 frames of footage, 30 of white pages)
RINGS, AT = [(0, .3), (.3, .5), (.5, .7), (.7, .85), (.85, 1.01)], (.2, .4, .6, .775, .92)
PLAIN = {"footage": (1, 1.018, 1.04, 1.023, .966), "page": (1, .97, .97, .965, .935)}
HIDE = 0x08000000 if __import__("os").name == "nt" else 0


def _raw(f, vf, w, h, *more, first=()):
    import numpy as np
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", *map(str, first), "-i", str(f), "-an", *map(str, more), "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       stdin=subprocess.DEVNULL, capture_output=True, creationflags=HIDE).stdout
    return np.frombuffer(r[:len(r) // (w * h * 3) * w * h * 3], np.uint8).reshape(-1, h, w, 3)


def _luma(a):
    import numpy as np
    return a @ np.array([.2126, .7152, .0722]) / 255


def on_ground(L):
    """a card, a window or a web page on a plain ground: three corners or more are one and the same flat tone. That tone is a colour of the layout, not the shade a vignette leaves: it gave a
    channel without one dark corners in every film"""
    import numpy as np
    h, w, s = *L.shape, 14
    C = [L[y:y + s, x:x + s] for y in (2, h - s - 2) for x in (2, w - s - 2)]
    M = sorted(c.mean() for c in C if c.std() < .008)
    return len(M) > 2 and min(M[k + 2] - M[k] for k in range(len(M) - 2)) < .02


def kind(a):
    """page (white in the middle), dark (a scene on black: its light is drawn, it says nothing about shading), footage (something everywhere), other. a = 480 x 270 rgb"""
    import numpy as np
    L = _luma(a)
    if np.median(L[90:180, 160:320]) > .72 and ((a.max(2).astype(int) - a.min(2)) / 255).mean() < .12:
        return "page"
    if np.median(L) < .06:
        return "dark"
    if on_ground(L):
        return "other"
    return "footage" if (L[:264].reshape(4, 66, 6, 80).std(axis=(1, 3)) > .02).mean() > .9 and np.median(L) > .1 else "other"


def fall(frames):
    """mean light in five rings from the middle to the corner, the middle = 1"""
    import numpy as np
    y, x = np.mgrid[0:270, 0:480]
    R = np.hypot(x - 239.5, y - 134.5) / np.hypot(240, 135)
    v = np.array([[_luma(a)[(R >= p) & (R < q)].mean() for p, q in RINGS] for a in frames])
    return v.mean(0) / max(v.mean(0)[0], .004)


def flat(pictures):
    """how much light the corners have on a plain page of the channel (ground of one colour up to the edge), beside the middle of its edges: 1 = all of it.
    None = too few such pages. What stands on a page cannot fool this, as it does fool the average of whole pictures"""
    import numpy as np
    got = []
    for x in pictures:
        y = _luma(x)
        h, w = y.shape
        s, m, n = 8, h // 2, w // 2
        corners = [y[a:a + s, b:b + s] for a in (3, h - s - 3) for b in (3, w - s - 3)]
        edges = [y[3:3 + s, n - 4:n + 4], y[-s - 3:-3, n - 4:n + 4], y[m - 4:m + 4, 3:3 + s], y[m - 4:m + 4, -s - 3:-3]]
        if min(p.mean() for p in edges) > .25 and max(p.std() for p in corners + edges) < .006:
            got.append(np.mean([p.mean() for p in corners]) / np.mean([p.mean() for p in edges[:2]]))
    return float(np.median(got)) if len(got) >= 3 else None


def strength(drop):
    """the vignette 0..1 whose light falls like `drop` (rings, middle = 1)"""
    err = lambda v: sum((math.cos(angle(v) * r) ** 4 / math.cos(angle(v) * AT[0]) ** 4 - d / drop[0]) ** 2 for r, d in zip(AT, drop)) if v else sum((1 - d / drop[0]) ** 2 for d in drop)
    v = min((k / 100 for k in range(0, 101)), key=err)
    return v if 1 - drop[-1] / drop[0] > .05 else 0.0


def wider(a, c):
    """by how many pixels channel c (1 green, 2 blue) of a 1920 wide frame is wider than its red: features drift outwards on both sides"""
    import numpy as np
    r, g = (np.diff(a[:, :, k].astype(np.float32), axis=1) for k in (0, c))
    out = []
    for x0, x1 in ((80, 460), (1460, 1840)):
        p = r[:, x0:x1]
        if np.abs(p).mean() < .7:                                            # nothing sharp there
            return None
        s = [float((p * g[:, x0 + d:x1 + d]).sum()) for d in range(-8, 9)]
        k = int(np.argmax(s))
        if not 0 < k < 16:
            return None
        out.append(k - 8 + .5 * (s[k - 1] - s[k + 1]) / (s[k - 1] - 2 * s[k] + s[k + 1] or 1))
    return (out[1] - out[0]) / (2 * (1650 - 960) / 1920)


def noise(f, at):
    """how restless the smooth parts of one picture are, in levels of 255 (Immerkaer's filter: it answers to grain, not to edges and soft light), in the calmest blocks"""
    import numpy as np
    a = _raw(f, "crop=1282:706:320:188", 1282, 706, "-frames:v", 1, first=("-ss", at))
    if not len(a):
        return None
    x = _luma(a[0]) * 255
    h = np.diff(np.diff(np.diff(np.diff(x, axis=0), axis=0), axis=1), axis=1)
    d, m = np.abs(h).reshape(44, 16, 80, 16).mean(axis=(1, 3)) * math.sqrt(math.pi / 2) / 6, x[1:-1, 1:-1].reshape(44, 16, 80, 16).mean(axis=(1, 3))
    d = d[(m > 14) & (m < 235)]
    return float(np.percentile(d, 20)) if d.size > 200 else None


NOISE_STEP = .64                                       # levels of 255 one step of "grain" adds (ffmpeg noise alls=1), measured on a grey picture


def measure(a):
    import statistics
    from concurrent.futures import ThreadPoolExecutor
    import numpy as np
    style = Path(a.style).resolve()
    hd = Path(a.hd) if a.hd else next((p for p in (style.parent / "reap" / "hd", style / "reap" / "hd") if p.is_dir()), None)
    clips = sorted(hd.glob("*.mp4")) if hd else []
    if len(clips) < 5:
        raise SystemExit("no sharp clips of the channel (reap/hd/*.mp4): `run.py channel moments` first, or --hd FOLDER")
    small = lambda f: (f, _raw(f, "scale=480:270", 480, 270, "-fps_mode", "passthrough", "-frames:v", 12, first=("-skip_frame", "nokey")))
    with ThreadPoolExecutor(5) as ex:
        ref = list(ex.map(small, clips))
        kinds = {}
        for f, F in ref:
            for x in F:
                kinds.setdefault(kind(x), []).append((f, x))
        print(f"{len(clips)} sharp clips: " + ", ".join(f"{len(v)} pictures {k}" for k, v in sorted(kinds.items())))
        total, corner = {}, {}
        for k in ("footage", "page"):
            L = [x for _, x in kinds.get(k, [])]
            n = len({f for f, _ in kinds.get(k, [])})
            if k == "footage" and 0 < n < 12:                                     # ten scenes with their own light fall as they like: no filter can be read out of them
                print(f"footage that fills the frame: {n} clips, too few to tell dark corners from the light of the scenes (12)")
            elif len(L) >= 12:
                d = fall(L) / np.array(PLAIN[k])
                total[k] = strength(d)
                corner[k] = d[-1]
                print(f"{k}: the corners have {d[-1] * 100:.0f} % of the light a plain picture has there: vignette {total[k]:.2f}")
        # what the devices of the kit shade themselves: the same moment of the same effect, theirs and ours
        pairs = [(f, o) for f in clips for o in [style / "proof" / f.stem / "ours" / "clip.mp4"] if o.is_file()]
        rest, ours = {}, dict(ex.map(lambda p: (p[0], _raw(p[1], "fps=1,scale=480:270", 480, 270)), pairs)) if pairs else {}
        theirs = dict(ref)
        for f, o in ours.items():
            t = theirs[f]
            if len(t) and len(o):
                k = max(map(kind, o), key=[kind(x) for x in o].count)
                u, v = [x for x in t if kind(x) == k], [x for x in o if kind(x) == k]
                if u and k in ("page", "footage"):
                    rest.setdefault(k, []).append(fall(u) / fall(v))
        both = [x for v in rest.values() for x in v]
        if len(both) >= 6:
            left = np.median(np.array(both), axis=0)
            every = strength(left)
            print(f"{len(both)} effects of the kit beside the original: corners {left[-1] * 100:.0f} % of ours" + (": they shade themselves, nothing for the whole film" if not every else f": vignette {every:.2f} is missing everywhere"))
        else:
            every = min(total.values()) if len(total) == 2 else 0.0
            print("no filmed effects of the kit yet: what footage and pages share goes over the whole film; builders do not draw it again. Measure once more when they are filmed" if every else "too little to compare: nothing for the whole film")
        plain = flat([x for F in theirs.values() for x in F])
        if plain and plain > .985:
            if every or total.get("footage"):
                print(f"the channel's plain pages are as light in the corners as at the edges ({plain * 100:.0f} %): it has no vignette")
            every = 0.0
            if corner.get("footage", 1) > .85:                                 # what is left there is the light of the scenes, not a filter: the weakest vignette takes 11 %
                total["footage"] = 0.0
        L = {"vignette": round(every, 2)} if every else {}
        if total.get("footage"):                                               # the rest of it on plain footage: cos^4 of both together = the measured fall
            here, alone = fall([x for _, x in kinds["footage"]]) / np.array(PLAIN["footage"]), [math.cos(angle(every) * r) ** 4 if every else 1 for r in AT]
            v = strength(here / np.array(alone))
            if v:
                L["footage"] = {"vignette": round(v, 2)}
        foot = [f for f in dict.fromkeys(f for f, _ in kinds.get("footage", []))][:60]
        big = [x for F in ex.map(lambda f: _raw(f, "scale=1920:1080", 1920, 1080, "-fps_mode", "passthrough", "-frames:v", 1, first=("-skip_frame", "nokey")), foot) for x in F]
        got = [[w for w in (wider(x, c) for x in big) if w is not None] for c in (1, 2)]
        mid = [statistics.median(g) if len(g) >= 6 else 0 for g in got]
        same = [sum(1 for w in g if w > .7) / max(1, len(g)) for g in got]
        print(f"lens fringes, green and blue wider than red: {mid[0]:.1f} and {mid[1]:.1f} px ({len(got[1])} pictures, {same[1] * 100:.0f} % of them clearly)")
        if mid[1] > 1 and same[1] > .6:
            L["fringe"] = [[max(0, 2 * round(m / 2)), max(0, 2 * round(m * 9 / 32))] for m in mid]
        n0 = [x for x in ex.map(lambda f: noise(f, 1.5), foot[:36]) if x is not None]
        n1 = [x for x in ex.map(lambda p: noise(p[1], 1.0), pairs[:36]) if x is not None]
        theirs_n, ours_n = (statistics.median(x) if len(x) >= 5 else 0 for x in (n0, n1))
        k = math.sqrt(max(0, theirs_n ** 2 - ours_n ** 2)) / NOISE_STEP
        print(f"grain: {theirs_n:.2f} levels on the channel's footage, {ours_n:.2f} in our clips: strength {k:.1f}")
        if k >= 1:
            L["grain"] = min(8, round(k))
    order = {k: L[k] for k in (*NAMES, "footage") if L.get(k)}
    print("look: " + json.dumps(order))
    out = style / "look.json"
    if a.dry:
        return
    if out.exists() and json.loads(out.read_text(encoding="utf-8-sig")).get("png") and not a.force:
        raise SystemExit(f"{out} holds a look made by hand (a png): --force writes over it")
    out.write_text(json.dumps(order) + "\n", encoding="utf-8")
    print(f"-> {out}\n-> {sheet(style, Path(a.sheet) if a.sheet else style / 'look' / 'look_sheet.jpg', kinds, pairs, out)}: look at it: original | ours without | ours with. The corners must match; darker than the original = it comes twice")


def sheet(style, to, kinds, pairs, look):
    """rows of three: a picture of the channel, ours as it is, ours with the look. Footage: any plain clip of the kit's material; pages and dark scenes: the same effect"""
    import tempfile
    from PIL import Image, ImageDraw
    L, full, rows = read(look), json.loads(look.read_text(encoding="utf-8")), []
    v = (full.get("footage") or {}).get("vignette")
    plain = [f for d in ("pack/material", "pack/assets", "material") for f in sorted((style / d).rglob("*.mp4"))]
    pick, k = [], 0
    for f in plain:
        F = _raw(f, "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,scale=480:270", 480, 270, "-frames:v", 1, first=("-ss", .5))
        if len(F) and kind(F[0]) == "footage":
            pick.append(f)
        k += 1
        if len(pick) == 3 or k > 40:
            break
    foot = kinds.get("footage", [])
    rows += [("footage", foot[(n + 1) * len(foot) // (len(pick) + 1)][1], f, .5, v) for n, f in enumerate(pick)]
    seen = {}
    for f, o in pairs:
        F = _raw(f, "scale=480:270", 480, 270, "-frames:v", 1, first=("-ss", 2.5))
        if len(F) and seen.get(kind(F[0]), 0) < 3 and kind(F[0]) in ("page", "dark"):
            seen[kind(F[0])] = seen.get(kind(F[0]), 0) + 1
            rows.append((f"{f.stem} {kind(F[0])}", F[0], o, 1.5, None))
    S = Image.new("RGB", (3 * 480, max(1, len(rows)) * 270))
    g = ImageDraw.Draw(S)
    with tempfile.TemporaryDirectory() as t:
        for n, (name, theirs, src, at, foot_v) in enumerate(rows):
            big = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30"
            S.paste(Image.fromarray(theirs), (0, n * 270))
            cut = Path(t) / f"{n}.mp4"
            for col, extra in ((1, ""), (2, f",vignette=angle={angle(foot_v):.4f}:mode=forward:eval=init" if foot_v else "")):
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(at), "-i", str(src), "-an", "-vf", big + extra, "-frames:v", "3", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", str(cut)], stdin=subprocess.DEVNULL, creationflags=HIDE)
                if col == 2 and L:
                    lay(cut, [(Path(t) / f"{n}b.mp4", ["-c:v", "libx264", "-crf", "10"], False)], L, 1920, 1080, 30, 30, 3)
                    cut = Path(t) / f"{n}b.mp4"
                F = _raw(cut, "scale=480:270", 480, 270, "-frames:v", 1)
                if len(F):
                    S.paste(Image.fromarray(F[0]), (col * 480, n * 270))
            for col, x in enumerate((name + ", original", "ours without", "ours with")):
                g.rectangle((col * 480, n * 270, col * 480 + 8 + 6 * len(x), n * 270 + 14), fill="#000")
                g.text((col * 480 + 4, n * 270 + 2), x, fill="#ffe14a")
    to.parent.mkdir(parents=True, exist_ok=True)
    S.save(to, quality=88)
    return to


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    m = ap.add_subparsers(dest="cmd", required=True).add_parser("measure")
    m.add_argument("style")
    m.add_argument("--hd", help="folder with the channel's sharp clips (default: reap/hd beside STYLE)")
    m.add_argument("--sheet")
    m.add_argument("--dry", action="store_true", help="only print")
    m.add_argument("--force", action="store_true", help="write over a look.json that holds a png made by hand")
    measure(ap.parse_args())
