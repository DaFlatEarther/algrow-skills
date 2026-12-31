"""flash_pictures.py - a picture that is gone before anybody has seen it (rule R38), also when it lies INSIDE a scene, where the plan sees nothing

Used by motion_check.py on every filmed file (its row `flash-picture`), by the finish rules before the render (lib/finish_rules.py, from the pages) and by fingerprint.py.

    a new picture   the whole frame is another one from one frame to the next (shot_changes.py: a cut, or a cut through a flash), anywhere; and whatever changes the picture where a
                    scene begins (a push, a whip, a dissolve). Inside a scene a zoom, a push, a dissolve, a flash of light, a punch-in, something that pops in or a number that
                    counts is the same picture
    how long        0.8 s for any picture, or the 5th percentile of the channel's own pictures when that is shorter (`short_picture_s` of fingerprint.json);
                    with something to read 1.5 s, or the channel's own time for such pictures (real_pictures.least), up to a tenth less passes
    on purpose      "montage": true or "designed": "why, in three words" in the meta of the scene"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ANY, READ, NEAR, FLOOR = .8, 1.5, .35, .25      # s a picture stands; with words; how near to a scene's start a move belongs to it; no channel makes a picture shorter than this a rule
PART, EDGE = 60, 1.0                            # s of film a helper looks at, and what it sees of its neighbours


def changes(film, first=0.0, dur=None, spans=None, fps=30, jobs=0):
    """[{"t" (film second), "kind", "span"}] of every change of the whole picture, at the full frame rate. first: the film second at which the file starts; spans: only these [(from, to)]"""
    import priority
    dur = dur or float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(film)], capture_output=True, text=True).stdout)
    todo = []
    for a, b in spans or [(first, first + dur)]:
        a, b = max(0.0, a - first), min(dur, b - first)
        n = max(1, round((b - a) / PART))
        todo += [(a + (b - a) * k / n, a + (b - a) * (k + 1) / n) for k in range(n) if b > a]

    def part(q):
        a, b = max(0.0, q[0] - EDGE), min(dur, q[1] + EDGE)
        a = round(a * fps) / fps
        r = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(film), f"{a:.5f}", f"{b:.5f}", str(fps)], capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
        if r.returncode:
            raise RuntimeError(r.stderr[-300:])
        return [dict(c, t=round(c["t"] + a + first, 3)) for c in json.loads(r.stdout) if q[0] <= c["t"] + a < q[1] or b >= dur and c["t"] + a >= q[1]]
    with ThreadPoolExecutor(min(len(todo) or 1, jobs or max(2, min(4, priority.jobs())))) as ex:
        return sorted((c for L in ex.map(part, todo) for c in L), key=lambda c: c["t"])


def hard(c):
    return c["kind"] == "flash_cut" or c["kind"] in ("cut", "whip_cut") and c["span"][1] - c["span"][0] < 2 or c["kind"] == "cut" and bool(c.get("through"))      # a cut between two pictures that creep reads as a whip: it is one frame long all the same


def pictures(changed, shots, first, last):
    """[(from, to)] of the pictures between `first` and `last`: every hard change, and the change where a scene begins. A scene has one way in: a soft change just after it is the quick
    start of its clip (a hand that throws, a camera that swings), no second picture"""
    at, begun = [first], set()
    for c in changed:
        if c["kind"] == "reframe" or c["t"] - at[-1] <= .04:
            continue
        near = next((s["id"] for s in shots if abs(c["t"] - s["start"]) <= NEAR), None)
        if hard(c) or near is not None and near not in begun:
            at.append(c["t"])
            begun.add(near)
    return list(zip(at, at[1:] + [last]))


def own_time(fingerprint):
    """seconds under which the channel itself has 5 % of its pictures, at most ANY"""
    try:
        d = json.loads(Path(fingerprint).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return ANY
    L = sorted(v["short_picture_s"] for v in d.get("videos") or [] if v.get("short_picture_s")) or (d.get("range") or {}).get("short_picture_s")
    return min(ANY, max(FLOOR, float(L[len(L) // 2]))) if L else ANY


def free(meta):
    return bool(meta.get("montage")) or len(str(meta.get("designed") or "").split()) >= 3


def words_of(s, a, b):
    """what there is to read in the picture from a to b. A text whose end nobody wrote belongs to the picture it comes with"""
    for t in s.get("texts") or []:
        x, y = t["start"], t.get("end")
        if x < b - .15 and (x >= a - .05 or y is not None and y < s["end"] - .05 and y > a + .3) and str(t.get("text") or "").strip():
            return str(t["text"]).strip()
    return ""


def judge(changed, shots, first, last, least=ANY):
    """shots: [{"id", "start", "end", "free", "read" (s for a picture with words), "texts": [{"text", "start", "end"}]}] in film seconds -> [(second, scene, what is wrong)]"""
    bad, P = [], pictures(changed, shots, first, last)
    for k, (a, b) in enumerate(P):
        s = next((s for s in shots if s["start"] <= (a + b) / 2 < s["end"]), None)
        if s is None or s.get("free") or k == 0 and first > .05 or k == len(P) - 1:      # the first picture of a piece of film began before it
            continue
        text = words_of(s, a, b)
        need = max(least, s.get("read") or READ) if text else least
        if b - a >= (max(least, .9 * need) if text else least) - .02:
            continue
        inside = a > s["start"] + .1 or b < s["end"] - .1
        do = f"drop one of the pictures of {s['id']}, or hold this one {need - (b - a):.1f} s longer" if inside else f"hold it {need - (b - a):.1f} s longer (begin on the words before), or join it with the scene beside it"
        bad.append((round(a, 2), s["id"], f"a whole picture stands {b - a:.2f} s" + (f" and has something to read ('{text[:30]}')" if text else "") + f", {need:.1f} s is the least: {do}"))
    return bad


def for_film(project, recs, kept=None):
    """(shots for judge(), least seconds of any picture) from the scenes of a project and the kit of its film. recs: the shot records; kept: {id: events of its page}"""
    import film_rate
    import origin_check
    import real_pictures
    import shotbook
    pack = origin_check.find_pack(Path(project).resolve().parent)
    st, dev, dna = pack.parent if pack else None, {}, ""
    if st and (st / "style.json").exists():
        dev = {d["id"]: d for d in json.loads((st / "style.json").read_text(encoding="utf-8")).get("devices") or []}
    if st and (st / "DNA.md").exists():
        dna = (st / "DNA.md").read_text(encoding="utf-8", errors="replace")
    out, rate = [], film_rate.of(project)
    for r in recs:
        m, a, b = r.get("meta") or {}, r["start_f"] / rate, r["end_f"] / rate
        texts = [t for t in shotbook.film_texts(m.get("texts"), a, b)[0] if t.get("start") is not None]
        if not texts:
            texts = [dict(text=e["text"], start=a + e["on"], end=a + e["off"] if e.get("off") is not None else None) for e in (kept or {}).get(r["id"]) or [] if e.get("kind") == "text" and len(str(e.get("text") or "")) > 1]
        need = real_pictures.least(dict(reference_device=r.get("reference_device"), text=True), dev, dna)
        out.append(dict(id=r["id"], start=a, end=b, free=free(m) or free(r), read=need, texts=texts))
    return out, own_time(st / "fingerprint.json") if st else ANY


def from_page(r, g, least, fps=30):
    """before the render, from the measured page of one scene (finish_rules): which picture lies over (nearly) the whole frame, and how long -> [(second of the scene, seconds)]"""
    m, d, L = r.get("meta") or {}, (r["end_f"] - r["start_f"]) / fps, []
    if free(m) or free(r):
        return []
    said = [t for t, now in g.get("states") or [] if now]
    for p in g.get("tops") or []:
        key = "" if p["key"].startswith(("card:", "data:")) or p["key"] == "canvas" else p["key"]
        if L and L[-1][0] == key:
            L[-1][2], L[-1][3] = p["t1"], max(L[-1][3], p["n"])
        else:
            L.append([key, p["t0"], p["t1"], p["n"], bool(L and L[-1][5]), False])
        L[-1][5] = bool(p.get("stays"))            # still to be seen when the next one takes over: the camera moved off it, neither of the two was cut
    for k in range(len(L) - 2, 0, -1):             # one sample of another layer between two of the same: a dissolve passing its middle, no picture (a real one of two frames is seen on the film)
        if L[k][2] - L[k][1] < .1 and L[k - 1][0] == L[k + 1][0]:
            L[k - 1][2], L[k - 1][3] = L[k + 1][2], max(L[k - 1][3], L[k + 1][3])
            del L[k:k + 2]
    full = [q for q in L if q[0] and q[3] >= 8 and (q[0] != "bg" or any(q[1] - .05 <= t < q[2] for t in said))]      # an empty ground is no picture; one with words on it is
    why = {str(x.get("part") or x.get("src")) for x in m.get("layers") or [] if len(str(x.get("designed") or "").split()) >= 3}
    given = lambda q: (m.get("_starts") is not None and q[1] < .05 and q[2] <= m["_starts"] + .1) or (m.get("_ends") is not None and q[1] >= m["_ends"] - .1) or any(w in q[0] for w in why)      # the scene before under a handover
    full = [q for q in full if not given(q)]
    if len({q[0] for q in full}) < 2:
        return []
    return [(q[1], q[2] - q[1]) for q in full if not q[4] and not q[5] and q[2] - q[1] < least - .06 and sum(x[0] == q[0] for x in full) == 1 and d > .1]


if __name__ == "__main__":                      # a helper of changes(): FILM FROM TO FPS -> its changes as JSON
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import priority
    import shot_changes
    priority.apply()
    got = shot_changes.detect(sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]))
    print(json.dumps([dict(t=c["t"], kind=c["kind"], span=c["span"], through=(c.get("info") or {}).get("through") if c["kind"] == "cut" else None) for c in got["changes"] if c["change"]]))
