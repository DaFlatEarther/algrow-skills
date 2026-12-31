"""drawn_look.py - are the pictures of this channel MADE IN CODE, and with which technique? A measure from its first pictures. It proposes; the agent's eye and the user's word decide.

    python drawn.py measure FILE ...            about 24 pictures of each video -> the shares, and a sheet to look at
    python drawn.py measure --reap reap         the same on the small copies `channel start` brought (it does this by itself) -> reap/drawn.json, reap/drawn.jpg

What is counted, in % of the pictures:
    ink     dark thin strokes all over the picture, with calm lit areas on both sides of them, and several colours: a cartoon with outlines
    flat    calm coloured areas and hard edges without strokes: perhaps a cartoon without outlines, perhaps a title card or a logo. Look
    people  a light round shape closed in by one dark line: a drawn face, hand or coat
    edge    beside a dark line, a hard edge between two calm tones of one colour with no line on it: a shadow that was drawn or computed with one step

What it was tried on (24 pictures of each film). These are few channels, so it is a first guess, not a law:
    flat cartoons with outlines, 4 films         ink 66 to 92, everything else 8 to 25 (one film made with cel.py: 50)
    drawn people in 3D places, 8 films           people 46 to 83; flat cartoons 33 to 54, 3D with an ink line 8 to 41, footage 0 to 8
    3D with one hard shadow and ink, 8 films     edge 29 to 88; footage, pages and lit 3D 0 to 17
    cartoons without outlines, 2 films           flat 46 and 50, all others 41 at most
    3D with real light (blocks, toys, clay)      CANNOT be told from footage by any of these numbers: the sheet is there to be looked at"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

W, H, PICTURES = 640, 360, 24
INK, FLAT, PEOPLE, EDGE = 50, 40, 35, 25                    # from this share of the pictures on it is said
PLACES = 45                                                 # so many closed figures without ink all over: rather flat people in built places than round people with a line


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


def moved(a, dx, dy):
    return np.roll(a, (dy, dx), (0, 1))


def edge(im):
    """beside dark strokes: how long are the hard edges between two calm tones of one colour, without a line on them? In half circumferences of the picture"""
    s = cv2.medianBlur(cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA), 3)
    lab, g = cv2.cvtColor(s, cv2.COLOR_BGR2LAB).astype(np.float32), cv2.cvtColor(s, cv2.COLOR_BGR2GRAY)
    lab[..., 0] *= 100 / 255
    ink = ((cv2.morphologyEx(g, cv2.MORPH_CLOSE, disc(9)).astype(int) - g > 40) & (g < 85)).astype(np.uint8)
    n, lb, st, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    long = np.maximum(st[:, 2], st[:, 3]) >= 28
    long[0] = False
    ink = long[lb].astype(np.uint8)
    if ink.mean() <= .004:
        return 0.0
    L = lab[..., 0]
    m = cv2.blur(L, (5, 5))
    calm = (np.sqrt(np.maximum(cv2.blur(L * L, (5, 5)) - m * m, 0)) < 1) & (L > 12) & (cv2.dilate(ink, disc(5)) == 0)
    hit = np.zeros(L.shape, bool)
    for dx, dy in ((5, 0), (0, 5), (4, 4), (4, -4)):
        A, B = moved(lab, dx, dy), moved(lab, -dx, -dy)
        d, lo, hi = np.abs(A[..., 0] - B[..., 0]), np.minimum(A[..., 0], B[..., 0]), np.maximum(A[..., 0], B[..., 0])
        hit |= moved(calm, dx, dy) & moved(calm, -dx, -dy) & (d > 6) & (d < 30) & (np.hypot(A[..., 1] - B[..., 1], A[..., 2] - B[..., 2]) < 16) & (L > lo - 2.5) & (L < hi + 2.5)
    hit = cv2.morphologyEx((hit & (cv2.dilate(ink, disc(61)) > 0)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    st = cv2.connectedComponentsWithStats(hit, connectivity=8)[2][1:]
    z = np.maximum(st[:, 2], st[:, 3])
    return float(z[z >= 14].sum() / (W + H))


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


def proposal(m):
    """the shares -> (says, the technique to try first or "", sure?, why). Never sure of more than flat drawing"""
    ink, flat, people, edges = (m.get(k, 0) for k in ("ink", "flat", "people", "edge"))
    if ink >= INK:
        return "drawn", "toon", ink >= INK + 10, f"{ink} % of the pictures are ink lines on flat colour"
    if people >= PLACES:
        return "people", "toon3d", False, f"{people} % hold a figure closed in by a line, but the places round them are not ink on flat colour"
    if people >= PEOPLE or edges >= EDGE:
        return "people", "cel", False, f"{max(people, edges)} % hold a figure with a dark line, {edges} % a shadow with one hard edge, but the pictures are not flat"
    if ink + flat >= FLAT:
        return "perhaps", "toon", False, f"{ink + flat} % are flat coloured shapes without lines. It can also be title cards"
    return "", "", False, "no lines, no flat colour, no hard shadow"


def measure(files, sheet=None):
    """-> {videos: {file: {ink, flat, people, edge, pictures}}, the same as shares of all pictures in %, says, engine, sure, why}"""
    out, tiles, SHARES = {}, [], ("ink", "flat", "people", "edge")
    for f in map(Path, files):
        ks = []
        for t, im in pictures(f):
            k, c, e = kind(signs(im)), closed(im) > 0, edge(im) >= .03
            ks.append((t, im, dict(ink=k == "ink", flat=k == "flat", people=c, edge=e)))
        if ks:
            out[f.name] = {k: round(100 * sum(q[2][k] for q in ks) / len(ks)) for k in SHARES} | dict(pictures=len(ks))
        for t, im, q in ks[::2][:12] if sheet else []:
            k = next((k for k in ("ink", "people", "flat", "edge") if q[k]), "other")
            im = cv2.resize(im, (320, 180), interpolation=cv2.INTER_AREA)
            cv2.rectangle(im, (0, 0), (110, 18), (20, 20, 20), -1)
            cv2.putText(im, f"{int(t // 60)}:{t % 60:02.0f} {k}", (4, 13), cv2.FONT_HERSHEY_SIMPLEX, .42, {"ink": (90, 230, 90), "flat": (60, 200, 255), "people": (255, 190, 90), "edge": (200, 140, 255)}.get(k, (200, 200, 200)), 1, cv2.LINE_AA)
            tiles.append(im)
    if tiles:
        tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % 6)
        cv2.imwrite(str(sheet), np.vstack([np.hstack(tiles[i:i + 6]) for i in range(0, len(tiles), 6)]), [cv2.IMWRITE_JPEG_QUALITY, 86])
    n = sum(v["pictures"] for v in out.values()) or 1
    m = {k: round(sum(v[k] * v["pictures"] for v in out.values()) / n) for k in SHARES}
    says, engine, sure, why = proposal(m)
    return dict(videos=out, **m, says=says, engine=engine, sure=sure, why=why)


QUESTIONS = ("Look at three pictures of it: a face close up, a person who turns, a wide place. "
             "1. Everything flat, no light that falls: `toon`. 2. Flat people, but a place with depth, sun and soft shadows: `toon3d`. 3. Round people with a line and ONE hard edge of shadow: `cel`. "
             "4. No lines, soft shadows, light that bounces (blocks, toys, clay): `blox`. 5. Things cut open, no actors: `explainer`. 6. None of them, or a mix: references/code-made-channels.md, 4")


def words(m, sheet="the sheets"):
    """the lines for the agent; nothing at all for a channel without any sign"""
    if not m.get("says"):
        return ""
    says, engine, sure, why = proposal(m) if m.get("engine") is None else (m["says"], m["engine"], m["sure"], m["why"])
    says = m["says"]
    head = {"drawn": f"THIS CHANNEL LOOKS DRAWN: {m['ink']} % of its pictures are ink lines on flat colour.", "people": f"DRAWN FIGURES: {why}.",
            "perhaps": f"PERHAPS A CARTOON WITHOUT OUTLINES: {why}."}[says]
    return (f"{head} Look at {sheet}. " + (f"Technique to try first: `{engine}`. " if sure else f"Which technique the numbers do NOT say (NOT SURE; nearest `{engine}`, but painted rooms and soft edges look the same to them): your eye decides, now. " + QUESTIONS + ". Still unsure: show the user the three pictures and ask. ")
            + "When your eye agrees, write `- drawn: NN %` and `- engine: NAME` under Materials in DNA.md (`- 3d: NN %` still means drawn people in 3D places) and follow references/code-made-channels.md: "
              "the look is measured on this channel, there is no search for footage. Photos or footage with a line round a person = nothing changes. The user's word wins (`run.py mode`)")


def eye(sheet):
    """what is said when nothing was found: 3D with real light looks like footage to every number here"""
    return (f"Not drawn, as far as it can be measured (no lines, no flat colour). 3D figures with real light, clay or toys cannot be measured: look at {sheet}. Made by a program? Then "
            "`- drawn: NN %` and `- engine: blox` in DNA.md, references/code-made-channels.md. Footage and photos: nothing changes")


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
    return words(m, f"{reap.name}/drawn.jpg") or eye(f"{reap.name}/drawn.jpg")


if __name__ == "__main__":
    print(json.dumps(measure(sys.argv[1:]), indent=1))
