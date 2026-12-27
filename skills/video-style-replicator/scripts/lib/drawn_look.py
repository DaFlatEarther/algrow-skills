"""drawn_look.py - is this channel DRAWN? A measure from its first pictures; the agent's eye checks it and the user's word wins.

    python drawn.py measure FILE ...            about 24 pictures of each video -> share of drawn pictures, and a sheet to look at
    python drawn.py measure --reap reap         the same on the small copies `channel start` brought (it does this by itself) -> reap/drawn.json, reap/drawn.jpg

Four kinds of picture are told apart:
    ink     dark thin strokes all over the picture, with calm lit areas on both sides of them, and several colours: a cartoon with outlines
    flat    calm coloured areas and hard edges without strokes: perhaps a cartoon without outlines, perhaps a title card or a logo. Look
    people  none of the two, but a light round shape closed in by one dark line: a drawn face, hand or coat in a place that is shaded, so perhaps drawn people in 3D sets
    other   footage, photos, pages of text, 3D
Tried on 13 films: two cartoons with outlines had 79 and 92 % ink, the eleven others 0 to 12 %. Two cartoons without outlines had 46 and 50 % flat, all others 12 at most.
The closed shapes, on 28 other films: drawn people in 3D sets 46 to 75 % of the pictures (six videos of one channel), three flat cartoons 33 to 38, nineteen films of footage, pages and 3D 0 to 8.
A 3D cartoon without lines is `other`: it has shading and soft edges. What it is, the eye says."""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

W, H, PICTURES = 640, 360, 24
INK, FLAT, PEOPLE = 50, 40, 35                              # from this share of the pictures on it is said


def disc(n):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))


def signs(im):
    """one picture -> what tells ink on flat colour from everything else"""
    im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA)
    s = cv2.medianBlur(im, 3)
    g, k = s.max(2), np.ones((3, 3), np.uint8)
    step = (cv2.dilate(s, k).astype(int) - cv2.erode(s, k)).max(2)                      # how much the picture changes at each point
    ink = ((cv2.morphologyEx(g, cv2.MORPH_CLOSE, disc(9)).astype(int) - g > 45) & (g < 95)).astype(np.uint8)       # dark and thin
    ring = (cv2.dilate(ink, disc(15)) > 0) & ~(cv2.dilate(ink, disc(7)) > 0)            # 4 to 7 points beside a stroke
    many = ring.sum() > 200
    hsv = cv2.cvtColor(s, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(s, cv2.COLOR_BGR2LAB).astype(int)
    c = np.bincount(((lab[..., 0] // 24) * 1024 + (lab[..., 1] // 16) * 32 + lab[..., 2] // 16).ravel()) / g.size
    return dict(ink=float(ink.mean()), reach=float((cv2.resize(ink.astype(np.float32), (8, 5), interpolation=cv2.INTER_AREA) > .008).mean()),
                calm=float(((step <= 14) & (g > 70))[ring].mean()) if many else 0.0, colour=float((hsv[..., 1][ring] > 45).mean()) if many else 0.0,
                soft=float(((step > 10) & (step < 45)).mean()), hard=float((step >= 45).sum() / max(1, (step > 10).sum())), colours=int((c > .01).sum()))


def closed(im):
    """how many light, round shapes with a dark line all round them? A window, a card or a letter is straight or thin and does not count"""
    s = cv2.medianBlur(cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA), 3)
    g, k, n = cv2.cvtColor(s, cv2.COLOR_BGR2GRAY), np.ones((3, 3), np.uint8), 0
    step = (cv2.dilate(s, k).astype(int) - cv2.erode(s, k)).max(2)
    ink = ((cv2.morphologyEx(g, cv2.MORPH_CLOSE, disc(13)).astype(int) - g > 45) & (g < 75)).astype(np.uint8)
    calm = cv2.morphologyEx(((step <= 16) & (g > 60) & (ink == 0)).astype(np.uint8), cv2.MORPH_OPEN, k)
    near, (many, lab, st, _) = cv2.dilate(ink, disc(11)), cv2.connectedComponentsWithStats(calm, connectivity=4)
    for i in range(1, many):
        x, y, w, h, a = st[i]
        if not .003 * W * H <= a <= .45 * W * H:
            continue
        m = cv2.copyMakeBorder((lab[y:y + h, x:x + w] == i).astype(np.uint8), 6, 6, 6, 6, cv2.BORDER_CONSTANT)
        c = max(cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
        hull = cv2.convexHull(c)
        A, P, (bw, bh) = cv2.contourArea(hull), cv2.arcLength(hull, True), cv2.minAreaRect(hull)[1]
        if cv2.contourArea(c) < .65 * A or 12.57 * A < .6 * P * P or A > .92 * bw * bh:      # ragged, thin, or a rectangle
            continue
        q = c[:, 0] + (x - 6, y - 6)
        q = q[(q[:, 0] > 4) & (q[:, 0] < W - 5) & (q[:, 1] > 4) & (q[:, 1] < H - 5)]          # what the frame cuts off has no line there
        n += len(q) >= .45 * len(c) and near[q[:, 1], q[:, 0]].mean() >= .7
    return n


def kind(s):
    if s["ink"] >= .022 and s["reach"] >= .4 and s["calm"] >= .36 and s["hard"] >= .36 and s["colours"] >= 9:
        return "ink"
    if s["calm"] >= .42 and s["soft"] < .2 and s["colour"] >= .55 and s["colours"] >= 11 and s["hard"] >= .28 and s["reach"] >= .05:
        return "flat"
    return "other"


def seconds(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
    try:
        return float(r)
    except ValueError:
        return 0.0


def pictures(f, n=PICTURES):
    """[(second, picture)] spread over the film, the first and last 2 % left out"""
    d = seconds(f)

    def one(t):
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-ss", f"{t:.2f}", "-i", str(f), "-an", "-frames:v", "1", "-vf", f"scale={W}:{H}:flags=area", "-f", "rawvideo",
                            "-pix_fmt", "bgr24", "-"], capture_output=True, stdin=subprocess.DEVNULL).stdout
        return (t, np.frombuffer(r, np.uint8).reshape(H, W, 3)) if len(r) == W * H * 3 else None
    with ThreadPoolExecutor(3) as ex:
        return [x for x in ex.map(one, [d * (.02 + .96 * (k + .5) / n) for k in range(n)]) if x] if d else []


def measure(files, sheet=None):
    """-> {videos: {file: {ink, flat, people, pictures}}, ink, flat, people (shares of all pictures, %; people counts every picture with a closed shape), says}"""
    out, tiles = {}, []
    for f in map(Path, files):
        ks = [(t, im, kind(signs(im)), closed(im)) for t, im in pictures(f)]
        if ks:
            out[f.name] = {k: round(100 * sum(q[2] == k for q in ks) / len(ks)) for k in ("ink", "flat")} | dict(people=round(100 * sum(q[3] > 0 for q in ks) / len(ks)), pictures=len(ks))
        for t, im, k in [(q[0], q[1], "people" if q[2] == "other" and q[3] else q[2]) for q in ks[::2][:12]] if sheet else []:
            im = cv2.resize(im, (320, 180), interpolation=cv2.INTER_AREA)
            cv2.rectangle(im, (0, 0), (110, 18), (20, 20, 20), -1)
            cv2.putText(im, f"{int(t // 60)}:{t % 60:02.0f} {k}", (4, 13), cv2.FONT_HERSHEY_SIMPLEX, .42, {"ink": (90, 230, 90), "flat": (60, 200, 255), "people": (255, 190, 90)}.get(k, (200, 200, 200)), 1, cv2.LINE_AA)
            tiles.append(im)
    if tiles:
        tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % 6)
        cv2.imwrite(str(sheet), np.vstack([np.hstack(tiles[i:i + 6]) for i in range(0, len(tiles), 6)]), [cv2.IMWRITE_JPEG_QUALITY, 86])
    n = sum(v["pictures"] for v in out.values()) or 1
    ink, flat, people = (round(sum(v[k] * v["pictures"] for v in out.values()) / n) for k in ("ink", "flat", "people"))
    return dict(videos=out, ink=ink, flat=flat, people=people, says="drawn" if ink >= INK else "people" if people >= PEOPLE else "perhaps" if ink + flat >= FLAT else "")


def words(m, sheet="the sheets"):
    """the line for the agent; nothing at all for a channel of footage"""
    if m.get("says") == "drawn":
        return (f"THIS CHANNEL LOOKS DRAWN: {m['ink']} % of its pictures are ink lines on flat colour. Look at {sheet}. When your eye agrees, write `- drawn: NN %` under Materials in DNA.md and follow "
                "references/drawn-animation.md: a drawn kit and drawn films, no search for footage. The user's word wins (`run.py mode`)")
    if m.get("says") == "people":
        return (f"DRAWN FIGURES: {m['people']} % of the pictures hold a drawn figure closed in by a line, but the rest of the picture is not ink on flat colour. Look at {sheet}, above all at the places. Built in 3D (sun, shadows, "
                "a floor in perspective) = `- drawn: NN %` and `- 3d: NN %` under Materials in DNA.md; drawn flat like the people = `- drawn: NN %` alone. Both follow references/drawn-animation.md: no search for "
                "footage. Photos or footage with a drawn line round a person = nothing changes. The user's word wins (`run.py mode`)")
    if m.get("says") == "perhaps":
        return (f"PERHAPS A CARTOON WITHOUT OUTLINES: {m['ink'] + m['flat']} % of the pictures are flat coloured shapes. It can also be title cards. Look at {sheet}: people and places drawn = "
                "references/drawn-animation.md; else nothing changes")
    return ""


def of_reap(reap):
    """the small copies of a reap folder, once -> reap/drawn.json, reap/drawn.jpg; the line to say"""
    import first_look
    reap = Path(reap)
    js = json.loads((reap / "start.json").read_text(encoding="utf-8")) if (reap / "start.json").exists() else {}
    files = [f for v in js.get("videos") or [] for f in [next((p for p, *_ in first_look.spans(reap, v["id"], False) or first_look.spans(reap, v["id"])), None)] if f][:4]
    if not files:
        files = sorted((reap / "full").glob("*.mp4"))[:4] or sorted((reap / "sweep").glob("*.mp4"))[:4]
    if not files:
        return ""
    m = measure(files, reap / "drawn.jpg")
    (reap / "drawn.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    if not m["says"]:
        (reap / "drawn.jpg").unlink(missing_ok=True)
    return words(m, f"{reap.name}/drawn.jpg")


if __name__ == "__main__":
    print(json.dumps(measure(sys.argv[1:]), indent=1))
