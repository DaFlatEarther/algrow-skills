"""The exact moment of a video that shows a line: helper of `source.py clips` (shot_clips.py). Same method as the skill script-to-broll.

  1. search      the line's own queries (one request each, cached 14 days)
  2. choose      real footage before story films; a first video for every line, then a second; one lookup each
  3. look        the video's storyboard (YouTube's own small frames, one every 1 to 10 s over the whole video) is compared
                 with what the line must show, and its captions with what is said at that moment
  4. fetch       only those seconds, at up to 1080p, then the best clean take inside them, frame by frame
A file that is on the disk already (from a downloader, the library, the user) is looked at the same way, without step 1 to 3.
The storyboard and the captions find a moment; they prove nothing. The review sheet, with real frames, decides.
"""
import io
import json
import os
import re
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import subject_check
import takes
import yt_fast

STOP = set("the a an of in on at to for and or with from by is was were are be his her their its it this that as into over first new one two".split())
TALK = ["a person talking to the camera", "a presenter or youtuber speaking in front of a backdrop", "two people sitting in an interview"]
CARD = ["a title card with big text", "a presentation slide with text", "a plain logo on a flat background"]
DRAWN = CARD + ["an infographic with numbers", "a caption written over a photo", "a cartoon illustration", "a 3D render", "a chart", "a newspaper page", "a collage of old photos on a dark background"]
SHOT = ["a frame of real video footage", "a home video", "a news camera shot", "a street", "people in a room", "a building", "hands holding an object", "a person talking to the camera"]
SZ = 224
JOBS = max(1, int(os.environ.get("BROLL_JOBS") or 2))                 # ffmpeg runs side by side, 2 threads each: the computer stays usable
FRAMES = max(12, int(os.environ.get("BROLL_FRAMES") or 32))             # frames looked at to know a whole video; the passages chosen are then looked at every 2 s


def toks(s):
    return [t for t in re.findall(r"[a-z0-9][a-z0-9\-']*", str(s).lower()) if t not in STOP and len(t) > 1]


def share(needles, hay):
    """how much of a phrase is in a text (whole words, plurals forgiven)"""
    n = toks(needles)
    h = {x.rstrip("s") for x in toks(hay)}
    return sum(1 for x in n if x.rstrip("s") in h) / len(n) if n else 0.0


# ---------------------------------------------------------------- pictures -> vectors
_EL, _TX = threading.Lock(), {}


def seeing():
    """is the picture model there (torch + transformers, optional)? Without it the words spoken and the titles choose the moments, spread over
    the video, and the sheet decides"""
    if "seeing" not in _TX:
        _TX["seeing"] = subject_check._load() is not None
        if not _TX["seeing"]:
            print("  no torch + transformers: the pictures are not compared with the lines, look at the sheets with more care", flush=True)
    return _TX["seeing"]


def looker():
    """the picture half of the model, on an NVIDIA card or an Apple chip when there is one (BROLL_DEVICE=cpu keeps it off) -> (model, device)"""
    import torch
    m, g = subject_check._load(), subject_check._M
    if m is not None and "look" not in g:
        want = os.environ.get("BROLL_DEVICE") or ("cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu")
        g["look"] = (m, "cpu")
        if want != "cpu":
            try:
                import copy
                c = copy.deepcopy(m)
                c.text_model = None
                g["look"] = (c.to(want), want)
            except (RuntimeError, AssertionError) as e:              # no memory left on the card
                print(f"  pictures are read on the processor ({str(e)[:80]})", flush=True)
    return g.get("look") or (None, "cpu")


def embed(fr):
    """(n, 224, 224, 3) uint8 -> normalised SigLIP vectors; a frame like the one before reuses its vector"""
    n = len(fr)
    if not n or not seeing():
        return np.zeros((n, 768), np.float32)
    import torch
    m, dev = looker()
    if torch.get_num_threads() > 4:                                 # 10 threads took twice the CPU of 4 for the same time
        torch.set_num_threads(4)
    small = fr[:, ::8, ::8].astype(np.int16)
    src, last = np.arange(n), 0
    for i in range(1, n):
        if np.abs(small[i] - small[last]).mean() < 3:
            src[i] = last
        else:
            last = i
    todo, e = np.unique(src), np.zeros((n, 768), np.float32)
    with _EL, torch.no_grad():
        for k in range(0, len(todo), 32):
            ix = todo[k:k + 32]
            x = torch.from_numpy(fr[ix].copy()).to(dev).permute(0, 3, 1, 2).float().div_(127.5).sub_(1.0)
            o = m.get_image_features(pixel_values=x)
            o = o.pooler_output if hasattr(o, "pooler_output") else o
            e[ix] = torch.nn.functional.normalize(o, dim=-1).float().cpu().numpy()
    return e[src]



def text_vec(t):
    if not seeing():
        return np.zeros(768, np.float32)
    import torch
    if t not in _TX:
        m = subject_check._load()
        with _EL, torch.no_grad():
            q = subject_check._M["p"](text=[t], padding="max_length", truncation=True, return_tensors="pt")
            o = m.get_text_features(**q)
            o = o.pooler_output if hasattr(o, "pooler_output") else o
            _TX[t] = torch.nn.functional.normalize(o, dim=-1).numpy()[0]
    return _TX[t]


def sims(e, text):
    return e @ text_vec(text if text.lower().startswith("a ") else f"a photo of {text}")


def decode(f, fps, t0=0.0, dur=None, rough=False):
    """rough: skips the frames no other frame needs: twice as fast, a time can be 0.1 s off (to look a video over, not to cut it)"""
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", *(["-skip_frame", "noref"] if rough else []), "-ss", f"{t0:.3f}", *(["-t", f"{dur:.3f}"] if dur else []), "-i", str(f), "-an", "-vf",
                        f"fps={fps},scale={SZ}:{SZ}:flags=bicubic,format=rgb24", "-f", "rawvideo", "-"], capture_output=True)
    a = np.frombuffer(p.stdout, np.uint8)
    n = a.size // (SZ * SZ * 3)
    return a[:n * SZ * SZ * 3].reshape(n, SZ, SZ, 3)


# ---------------------------------------------------------------- YouTube, spread over the connections that work
class Net:
    """The connections (home, or the user's own proxies). A refusal is an answer, not an obstacle: the refused connection
    rests, the same request is never sent again through another one, and after STOP refusals YouTube is left alone for
    this run and the user is told."""
    STOP, REST = 3, 180

    def __init__(self, workers=4):
        self.lanes = [ln for ln in yt_fast.load_lanes() if ln.ok()]
        good = self.record()
        if len(self.lanes) > 1:                                    # those that already answered first; never a lottery
            self.lanes.sort(key=lambda ln: -good.get(ln.name, 0))
            known = [ln for ln in self.lanes if good.get(ln.name)]
            self.lanes = known or self.lanes[:workers]
        self.n, self.refused = min(workers, len(self.lanes)), 0
        self.pool = yt_fast.LanePool(self.lanes, per_lane=1)
        self.dead, self.why = not self.lanes, "" if self.lanes else "every connection is resting after a refusal"
        n = self.lately()
        if n >= self.STOP:                                          # holds from one run to the next: a new run is not a new chance
            self.dead, self.why = True, f"YouTube refused {n} connections in the last {self.REST} min: left alone until that has passed"

    @classmethod
    def lately(cls):
        """connections refused in the last REST minutes, whatever run it was"""
        got = set()
        try:
            for x in yt_fast.LOG.read_text(encoding="utf-8").splitlines()[-20000:]:
                r = json.loads(x)
                if r.get("kind") == "block" and r.get("t", 0) > time.time() - cls.REST * 60:
                    got.add(r.get("lane"))
        except (OSError, ValueError):
            pass
        return len(got)

    @staticmethod
    def record(days=7):
        """video lookups each connection had answered lately (the request log)"""
        n = {}
        try:
            for x in yt_fast.LOG.read_text(encoding="utf-8").splitlines()[-40000:]:
                r = json.loads(x)
                if r.get("t", 0) < time.time() - days * 86400:
                    continue
                if "player" in str(r.get("kind")) and r.get("status") == 200:
                    n[r.get("lane")] = n.get(r.get("lane"), 0) + 1
                elif r.get("kind") == "block":
                    n[r.get("lane")] = -10 ** 6
        except (OSError, ValueError):
            pass
        return {k: v for k, v in n.items() if v > 1}

    def run(self, fn):
        """fn(lane) on a free connection -> (answer, lane)"""
        err = "no connection"
        for _ in range(3):                                          # only for a connection that is down, never after a refusal
            ln = None if self.dead else self.pool.take(timeout=240)
            if ln is None:
                self.dead = True
                raise RuntimeError(self.why or "no free connection")
            keep = True
            try:
                return fn(ln), ln
            except yt_fast.Blocked as e:
                keep = False
                self.refuse(ln, e)
                raise RuntimeError("refused by YouTube") from None
            except yt_fast.StreamRefused:
                raise
            except OSError as e:                                    # requests' errors are OSErrors
                keep, err = len(self.lanes) == 1, type(e).__name__
            finally:
                if keep:
                    self.pool.give(ln)
        raise RuntimeError(err)

    def refuse(self, ln, e):
        ln.rest(str(e))
        budget = "budget" in str(e)
        self.refused += not budget
        if self.refused >= self.STOP or not any(x.ok() for x in self.lanes):
            self.dead = True
            self.why = (f"YouTube refused {self.refused} connection(s): stopped for this run. Tell the user; the choices are to wait an hour or more, "
                        "to give the files, or to go on with photos, pages and archives") if not budget else "the hourly budget of requests is used up: go on later"


def banned(channel, exclude):
    """is it one of the channels the user left out? "@TonyParkerVideo" and "Tony Parker Video" are the same one"""
    c = re.sub(r"\W+", "", str(channel or "").lower())
    return any(x in c for x in (re.sub(r"\W+", "", str(x).lower()) for x in exclude) if x)


def hits_ok(h, need, exclude):
    t = h.get("title") or ""
    return not (h.get("shorts") or h.get("live") or not 12 <= (h.get("duration") or 0) <= 9000 or banned(h.get("channel"), exclude) or
                re.search(r"(?i)\b(reaction|reacts?|gameplay|karaoke|lyrics?|asmr|ai[- ]generated|roblox|minecraft)\b", t))


TOLD = re.compile(r"""(?ix)\b(rise\ (and|&|of)\b|(down)?fall\ of|collapse\ of|death\ of|(full|entire|whole|real|true|insane|untold|brief|short)\ (story|history)|story\ (of|behind)|history\ of|untold|truth\ about
 |explained|case\ (file|study)|what\ (really\ )?(happened|killed)|killed\ (it|them|by)|said\ no|laughed\ at|turned\ down|lost\ everything|here's\ (why|how)|almost\ beat|could\ have\ (bought|owned|been)|\?\ why\ |then\ (it|they|its|his|her|the|buried)\b
 |now\ (it|there|their)\b|in\ \d+\ minutes|(how|why)\ (did\ )?(a\ |an\ |the\ )?[\w'\u2019&.,-]+(\ [\w'\u2019&.,-]+){0,3}\ (became|went|lost|killed|destroyed|fail(ed)?|died|collapsed|fell|vanished|invented|brought|beat|fooled|kept)|made\ (its|their|his|her|\$?\d|millions|billions)
 |animat\w+|3d|cgi|flight\ sim|msfs|simulat\w+|reconstruct\w+)\b""")
SOLD = re.compile(r"(?i)periscope ?film|kinolibrary|huntley ?film|film ?gate|critical ?past|footage ?farm|buyout ?footage")      # film sellers: a time code and a logo on every frame


OLD = ["a frame of an old black and white newsreel", "a frame of a faded colour film from the 1950s", "a frame of old archive footage", "a frame of a 1970s television film"]
NEW = ["a frame of a modern high definition video", "a frame of a modern drone video", "a frame of a smartphone video from the 2020s", "a frame of a recent YouTube video"]
YEAR = re.compile(r"\b(1[5-9]\d\d|20[0-3]\d)(?:'?(s))?\b")
TENS = {"twenties": 1920, "thirties": 1930, "forties": 1940, "fifties": 1950, "sixties": 1960, "seventies": 1970, "eighties": 1980, "nineties": 1990}


def years(text):
    """[(first, last)] for every year or decade a text names"""
    out = [(int(y), int(y) + (9 if s and int(y) % 10 == 0 else 0)) for y, s in YEAR.findall(str(text))]
    return out + [(y, y + 9) for w, y in TENS.items() if re.search(rf"(?i)\bthe {w}\b", str(text))]


def era_of(need, line):
    """(first year, last year) the picture belongs to: "when" of the need, else what "show" names, else the line; None when it is about today, or names no year"""
    for t in (need.get("when"), need.get("show"), line.get("text")):
        if t and re.search(r"(?i)\b(today|now|nowadays|still)\b", str(t)):
            return None
        y = years(t or "")
        if y:
            return min(a for a, _ in y), max(b for _, b in y)
    return None


def off_era(era, title, date=None, e=None):
    """"" or why the footage is from another time than its line: a year in its title or its catalogue more than 10 years away, or modern pictures for an old line
    (looked at on 85 videos: every real one above .034 was filmed after 1990, the 1969 one at .027 was the highest of the old ones)"""
    if not era:
        return ""
    y = years(title) or years(str(date or "")[:4])
    if y:
        gap, a, b = min((max(era[0] - b, a - era[1], 0), a, b) for a, b in y)
        return f"another era: {a}{'s' if b > a else ''}, the line is {era[0]}{'s' if era[1] > era[0] else ''}" if gap > 10 else ""
    if era[1] < 1985 and e is not None and len(e) and float(np.mean(modern(e))) > .035:
        return f"another era? modern pictures, the line is {era[0]}{'s' if era[1] > era[0] else ''}"
    return ""


def modern(e):
    return np.max([sims(e, x) for x in NEW], 0) - np.max([sims(e, x) for x in OLD], 0)


def shot_in(v):
    """the year a catalogue gives. The date of a YouTube video is the day it was put online: it says nothing"""
    return v.meta.get("date") if re.search(r"archive\.org|nasa\.gov", str(v.meta.get("page"))) else None


def story(h, q=""):
    """by its title: somebody who tells the story, over slides, titles and other people's pictures. The line needs the thing itself, filmed"""
    return bool(TOLD.search(str(h.get("title"))) and not TOLD.search(q))


def rank(h, pos, q, need):
    """what the search answer already says about a video, for one line"""
    t = f"{h.get('title')} {h.get('channel')}"
    s = 1.2 * share(q, t) + 1.4 * max([share(m, t) for m in need.get("must") or []] or [0]) + 0.8 / (1 + pos)
    ch = (h.get("channel") or "").lower()
    s += 1.0 * any(c.lower() in ch for c in need.get("channels") or [])
    s += 0.05 * min(6, len(str(h.get("views") or 0)))
    d = h.get("duration") or 0
    s -= 1.5 * story(h, q) + .7 * bool(SOLD.search(t)) + 1.0 * bool(off_era(need.get("era"), h.get("title")))
    return s - (.5 if d > 3600 else 0) - (.3 if re.search(r"(?i)\b(podcast|ep\.? ?\d+)\b", t) else 0)


def search(job, needs, net, exclude=()):
    qs = {}
    for lid, n in needs.items():
        for q in n.get("yt") or []:
            qs.setdefault(" ".join(q.split()), []).append(lid)
    out, bad = {}, []

    def one(q):
        try:
            return q, net.run(lambda ln: yt_fast.search_raw(q, ln, cc=False))[0]
        except RuntimeError as e:
            bad.append(f"{q}: {e}")
            return q, []
    with ThreadPoolExecutor(max(1, net.n)) as ex:
        got = dict(ex.map(one, qs))
    for q, lids in qs.items():
        for lid in lids:
            for pos, h in enumerate([h for h in got[q] if hits_ok(h, needs[lid], exclude)][:12]):
                s = rank(h, pos, q, needs[lid])
                cur = out.setdefault(lid, {}).get(h["id"])
                if not cur or s > cur[0]:
                    out[lid][h["id"]] = (s, h)
    print(f"  youtube: {len(qs)} searches" + (f", {len(bad)} failed ({bad[0]})" if bad else ""), flush=True)
    return out


NEAR, FEW = .65, 3               # of the best score a line has: good enough to be its first video; and the lines one video can be the first of


def firsts(lines, have):
    """{line: how many good videos of its own it has}. One film about the whole subject is near the best for every line, and gives them all
    the same slides: it only counts for the FEW lines it suits best, and for a line that found nothing else"""
    got, top, full = {}, {lid: max(c.values(), default=0) for lid, c in lines.items()}, {lid: set() for lid in lines}
    for v in have:
        ok = [lid for lid, c in lines.items() if c.get(v, 0) >= max(.35, NEAR * top[lid])]
        for lid in sorted(ok, key=lambda k: -lines[k][v] / top[k])[FEW:]:
            full[lid].add(v)
    for lid, c in lines.items():
        own = {v: s for v, s in c.items() if v not in full[lid]}
        near = max(.35, NEAR * max(own.values(), default=0))
        got[lid] = sum(1 for v in have if own.get(v, 0) >= near) or int(max(own.values(), default=0) < .35 and bool(full[lid]))
    return got


def choose(found, cap, have=(), got=None):
    """Every line gets its first video, one close to the best found for it, before any line gets a second; then each wants 3. A video that is
    right for several lines goes first. have: never picked again. got: the good ones a line has already (default: those of have)"""
    lines = {lid: {v: s for v, (s, _) in c.items()} for lid, c in found.items()}
    got, picked = dict(got) if got is not None else firsts(lines, have), []
    W = [1.0, .5, .25]
    pool = sorted({v for c in lines.values() for v in c} - set(have))
    while pool and len(picked) < cap:
        top = {lid: max([c[v] for v in pool if v in c] or [0]) for lid, c in lines.items()}
        good = lambda lid, v: lines[lid].get(v, 0) >= max(.35, NEAR * top[lid])                                # noqa: E731
        gain = {v: sorted(((c[v] / top[lid] + .01 * c[v], lid) for lid, c in lines.items() if not got[lid] and good(lid, v)), reverse=True)[:FEW] for v in pool}
        mine = {v: [lid for _, lid in g] for v, g in gain.items()}
        gain = {v: sum(g for g, _ in x) for v, x in gain.items()}
        first = max(gain.values()) > 0
        if not first:
            gain = {v: sum(W[got[lid]] * c[v] for lid, c in lines.items() if v in c and 0 < got[lid] < 3) for v in pool}
        v = max(gain, key=gain.get)
        if not first and gain[v] < .35:
            break
        picked.append(v)
        pool.remove(v)
        for lid in mine[v] if first else [lid for lid, c in lines.items() if v in c and got[lid]]:
            got[lid] += 1
    return picked


def board(info, d, most=2 * FRAMES):
    """the storyboard as (times, 224 px frames)"""
    from PIL import Image
    sb = [f for f in info.get("formats") or [] if str(f.get("format_id") or "").startswith("sb") and f.get("fragments") and f.get("fps")]
    if not sb:
        return np.zeros(0), np.zeros((0, SZ, SZ, 3), np.uint8)
    f = max(sb, key=lambda f: f.get("width") or 0)
    R, C, W, H, fps = int(f["rows"]), int(f["columns"]), int(f["width"]), int(f["height"]), float(f["fps"])
    n = max(1, int(round((info.get("duration") or 0) * fps)))
    step = max(1, int(np.ceil(n / most)))

    def sheet(k):
        import requests
        for _ in range(2):
            try:
                r = requests.get(f["fragments"][k]["url"], timeout=20)
                if r.ok:
                    return Image.open(io.BytesIO(r.content)).convert("RGB")
            except (OSError, ValueError):
                time.sleep(1)
        return None
    with ThreadPoolExecutor(4) as ex:
        S = list(ex.map(sheet, range(len(f["fragments"]))))
    T, F = [], []
    for i in range(0, n, step):
        im = S[i // (R * C)] if i // (R * C) < len(S) else None
        x, y = (i % (R * C)) % C * W, (i % (R * C)) // C * H
        if im is None or x + W > im.width or y + H > im.height:
            continue
        T.append((i + .5) / fps)
        F.append(np.asarray(im.crop((x, y, x + W, y + H)).resize((SZ, SZ))))
    return np.array(T), np.stack(F) if F else np.zeros((0, SZ, SZ, 3), np.uint8)


def captions(info, lane, langs=("en",)):
    """[(start, text)] from the video's own captions; one request"""
    tr = {**(info.get("automatic_captions") or {}), **(info.get("subtitles") or {})}
    src = info.get("language")
    key = next((k for l in langs for k in (l, f"{l}-orig", f"{l}-US", f"{l}-GB") if k in tr), None) or (src if src in tr else None)
    fm = next((f for f in tr.get(key) or [] if f.get("ext") == "json3"), None)
    if not fm:
        return []
    r = lane.request("GET", fm["url"], "api", log_kind="captions")
    if not r.ok:
        return []
    try:
        ev = r.json().get("events") or []
    except ValueError:
        return []
    return [(e.get("tStartMs", 0) / 1000, "".join(s.get("utf8", "") for s in e.get("segs") or []).strip()) for e in ev
            if any((s.get("utf8") or "").strip() for s in e.get("segs") or [])]


class Video:
    """one source: its frames as vectors over the whole length, what is said when, and where its file comes from"""

    def __init__(self, key, meta, t, e, cap=(), file=None, info=None, lane=None):
        self.key, self.meta, self.t, self.e, self.cap, self.file, self.info, self.lane = key, meta, t, e, list(cap), file, info, lane
        self.url = self.words = self._tale = None
        self.dur = float(meta.get("duration") or (t[-1] if len(t) else 0))
        self.gap = float(np.median(np.diff(t))) if len(t) > 2 else 2.0

    @property
    def tale(self):
        """somebody telling the story: its title says so, or half of its frames are slides, titles, drawings. (90 videos looked at: 14 of the 15 that
        told a story had .47 or more of them, the filmed ones .43 or less; a short advert can have more)"""
        if self._tale is None:
            own = str(self.meta.get("licence")) == "yours"
            self._tale = not own and (story(self.meta) or len(self.t) >= 30 and
                                      float((np.max([sims(self.e, x) for x in DRAWN], 0) > np.max([sims(self.e, x) for x in SHOT], 0)).mean()) >= .45)
        return self._tale

    def titled(self, need):
        """the names that prove the line which its title, channel or description carries: true of the whole video"""
        about = " ".join(str(self.meta.get(k) or "") for k in ("title", "channel", "description"))
        return [m for m in need.get("must") or [] if share(m, about) > .99]

    def said(self, need):
        """0..1 per frame: the line's words spoken within a few seconds of it. A name the title carries tells no moment from another"""
        terms = [x for x in (need.get("say") or []) + [m for m in need.get("must") or [] if m not in self.titled(need)] if toks(x)]
        if not self.cap or not terms:
            return np.zeros(len(self.t))
        if self.words is None:                                       # split once, not again for every line
            cs, w = np.array([c[0] for c in self.cap]), [{x.rstrip("s") for x in toks(c[1])} for c in self.cap]
            self.words = [set().union(*(w[k] for k in np.nonzero((cs > t - 9) & (cs < t + 6))[0])) for t in self.t]
        terms = [[y.rstrip("s") for y in toks(x)] for x in terms]
        out = np.zeros(len(self.t))
        for i, w in enumerate(self.words):
            if w:
                s = sorted((sum(y in w for y in x) / len(x) for x in terms), reverse=True)
                out[i] = min(1.0, (s[0] ** 2 + .5 * (s[1] ** 2 if len(s) > 1 else 0)))
        return out


def study(job, found, vids, net):
    """lookup + storyboard + captions of each chosen video (cached in find/yt); vectors made while others download"""
    d = Path(job) / "find" / "yt"
    d.mkdir(parents=True, exist_ok=True)
    meta = {v: h for c in found.values() for v, (_, h) in c.items()}
    out, fails = {}, []

    def one(v):
        try:
            info, lane = net.run(lambda ln: yt_fast.lookup(v, ln))
        except Exception as e:                                       # noqa: BLE001 (one video less, never a stopped run)
            fails.append((v, str(e)[:90]))
            return None
        cf, nf = d / f"{v}.captions.json", d / f"{v}.npz"
        if cf.exists():
            cap = json.loads(cf.read_text(encoding="utf-8"))
        else:
            try:
                cap = captions(info, lane)
            except yt_fast.Blocked as e:
                net.refuse(lane, e)
                cap = []
            except Exception:                                        # noqa: BLE001 (captions are a help, not a need)
                cap = []
            cf.write_text(json.dumps(cap, ensure_ascii=False), encoding="utf-8")
        old = read_npz(nf)
        if old:
            t, e = old
        else:
            t, fr = board(info, d)
            e = embed(fr)
            keep_npz(nf, t, e)
        m = {**{k: meta[v].get(k) for k in ("title", "channel", "views", "published")}, "duration": info.get("duration") or meta[v].get("duration"),
             "id": v, "page": f"https://www.youtube.com/watch?v={v}", "licence": info.get("license") or "standard YouTube licence",
             "date": info.get("upload_date"), "height": info.get("height")}
        return Video(v, m, t, e, cap, info=info, lane=lane)
    with ThreadPoolExecutor(max(1, net.n)) as ex:
        for r in ex.map(one, vids):
            if r is not None:
                out[r.key] = r
    if fails:
        print(f"  {len(fails)} videos could not be read: " + "; ".join(f"{v} {w}" for v, w in fails[:4]), flush=True)
    return out


def keep_npz(f, t, e):
    """written beside, then moved: a run cut in the middle never leaves half a file"""
    tmp = Path(f).with_suffix(f".{os.getpid()}.tmp.npz")
    np.savez(tmp, t=t, e=e)
    os.replace(tmp, f)


def read_npz(f):
    try:
        z = np.load(f)
        return z["t"], z["e"]
    except (OSError, EOFError, ValueError, KeyError):                # missing or damaged: made again
        return None


def key_of(f):
    f = Path(f)                                                      # "mixkit_1" of one shot is not that of another: the folder tells them apart
    return "own_" + re.sub(r"\W+", "_", f.stem if GIVEN.search(f.stem) else f"{f.parent.name}_{f.stem}")[:60]


def read_file(job, f):
    """(times, vectors) of a frame every 2 s of a file, or of FRAMES frames of a long one; kept in find/own"""
    nf = Path(job) / "find" / "own" / f"{key_of(f)}.npz"
    with _READING.setdefault(nf, threading.Lock()):                  # it may be under way already, as the file came in
        old = read_npz(nf) if nf.exists() and nf.stat().st_mtime > Path(f).stat().st_mtime else None
        if old:
            return old
        step = max(2.0, round(takes.cw.duration(f) / FRAMES, 1))
        fr = decode(f, 1 / step, rough=True)
        if not len(fr):
            return None
        e = embed(fr)
        nf.parent.mkdir(parents=True, exist_ok=True)
        t = np.arange(len(e)) * step + step / 2
        keep_npz(nf, t, e)
        return t, e


_READING = {}
GIVEN = re.compile(r"(?:\b([A-Za-z]+\d+[a-z]?)__)?([A-Za-z0-9_-]{11})__(\d+(?:\.\d+)?)$")


def own_files(folder, job, given=False, exclude=(), only=None):
    """footage already on the disk, read the same way (a frame every 2 s). Files fetched by another downloader are named
    <line>__<YouTube id>__<start second>.mp4, so the credits still say where they come from. sources.json can add, per file,
    the lines it was fetched for with their search score ("lines": {"L001": 2.3}) and what is said when ("captions": [[s, text]]).
    only: the names of the files to read"""
    out, src = {}, {}
    if (Path(folder) / "sources.json").exists():                     # {"file name": {"title", "channel", "page", "licence"}}
        src = json.loads((Path(folder) / "sources.json").read_text(encoding="utf-8"))
    fs = sorted(p for p in Path(folder).rglob("*") if p.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm", ".m4v") and (only is None or p.name in only))
    off = [f for f in fs if exclude and banned((src.get(f.name) or {}).get("channel"), exclude)]
    if off:
        print(f"  {len(off)} files in {Path(folder).name}/ left out, their channel is in exclude_channels", flush=True)
        fs = [f for f in fs if f not in off]
    with ThreadPoolExecutor(JOBS) as ex:                             # two or three videos are read while the model looks at another
        got = dict(zip(fs, ex.map(lambda f: read_file(job, f), fs)))
    for f in fs:
        key = key_of(f)
        if not got[f]:
            print(f"  not readable: {f.name}", flush=True)
            continue
        t, e = got[f]
        meta = {"title": f.stem, "duration": len(e) * (float(t[1] - t[0]) if len(t) > 1 else 2.0), "page": str(f), "licence": "yours", "id": key}
        g = GIVEN.search(f.stem)
        if g:
            meta.update(page=f"https://www.youtube.com/watch?v={g[2]}", licence="standard YouTube licence: your decision", base=float(g[3]), line=g[1])
        elif given:
            meta["licence"] = "source not recorded: check before publishing"
        meta.update(src.get(f.name) or {})
        out[key] = Video(key, meta, t, e, meta.pop("captions", None) or (), file=f)
    return out


def moments(needs, lines, found, videos, n=5, avoid=()):
    """per line, the best moments over every studied video: what the frame shows + what is said + whose search found it.
    First one place for each video fetched for this very line: real footage is often silent, and a narrator who tells the same story says
    all the right words over his slides. Such a video gets one place at the most, if one is left."""
    vs = [v for v in videos.values() if len(v.t)]
    pool = {}
    if not vs:
        return {}
    E = np.concatenate([v.e for v in vs])
    talk = np.max([sims(E, x) for x in TALK], 0)
    card = np.max([sims(E, x) for x in CARD], 0)
    fresh = np.clip(modern(E) / .04, 0, 1)
    at = np.cumsum([0] + [len(v.t) for v in vs])
    for lid, need in needs.items():
        if not (need.get("yt") or need.get("own") or need.get("archive")):
            continue
        s = sims(E, need["show"])
        z = (s - s.mean()) / (s.std() + 1e-6)
        z = z - (0 if need.get("people_ok") else 1.6) * np.clip((talk - s) / .02, 0, 1) - 1.6 * np.clip((card - s) / .02, 0, 1)
        era = need.get("era")
        dur = lines[lid]["end"] - lines[lid]["start"]
        cand, serve, ours = [], set(), {}
        for k, v in enumerate(vs):
            asked = (v.meta.get("lines") or {}).get(lid)              # the score of the search that brought this file for this line
            if asked is None and v.file is None:
                asked = (found.get(lid) or {}).get(v.key, (None,))[0]
            mine = asked is not None or v.file is not None
            sd, name = v.said(need), len(v.titled(need)) / max(1, len(need.get("must") or []))
            if not mine and not (sd.max(initial=0) > .55 or name > 0 or need.get("generic")):
                continue                                  # a frame that only looks alike, in a video about something else
            if asked is not None and not v.tale:
                ours[v.key] = asked
            words = np.maximum(2.0 * sd, 1.2 * name) * (.25 if v.tale else 1)      # nothing said, or no captions, but its title names the thing: it competes on its look
            zz = z[at[k]:at[k + 1]] + words + (.8 * min(2, (1 if v.meta.get("licence") == "yours" else .5) if asked is None else asked) if mine else 0) - 1.0 * v.tale
            if not seeing():
                zz = zz + .1 * np.random.default_rng(k).random(len(zz))
            if era:                                                   # the right thing at the right time
                far = off_era(era, v.meta.get("title"), shot_in(v))
                zz = zz - 1.5 * bool(far) - (1.2 * fresh[at[k]:at[k + 1]] if era[1] < 1985 and not far and not years(v.meta.get("title")) else 0)
            other = asked is None and v.meta.get("licence") != "yours" and v.meta.get("line") != lid      # found for another shot: its words alone are not enough
            part = v.meta.get("base", 0) > 0                          # a passage cut out of a long video: no intro, no end card
            lo, hi = (3, v.dur - 3) if part or v.dur < (90 if v.file is None else 60) else (6, v.dur - 12)
            if v.file is not None and v.dur < 20:                    # a stock clip, already cut: all of it can be used
                lo, hi = 0, v.dur + dur
            sure = v.file is None or v.meta.get("line") == lid or asked is not None or name > 0 or sd.max(initial=0) > .55
            if v.meta.get("line") == lid:                            # fetched for this very line
                zz = zz + 1.5
                ours[v.key] = 9
            for i in np.argsort(-zz)[:14]:
                if (other or not sure) and z[at[k] + i] < (1.2 if name > 0 or not other else 2.0):                   # a file nobody asked for has to look right
                    continue
                if lo <= v.t[i] <= hi - dur:
                    serve.add(v.key)
                    cand.append((float(zz[i]), v.key, float(v.t[i]), float(s[at[k] + i]), float(sd[i])))
        cand.sort(reverse=True)
        pool[lid] = cand, serve, ours

    def best(lid, wide=()):
        (cand, serve, ours), keep = pool[lid], []

        def add(cs, most):
            for c in cs:
                if len(keep) >= n:
                    break
                if sum(1 for x in keep if x[1] == c[1]) >= most(c) or any(x[1] == c[1] and abs(x[2] - c[2]) < 12 for x in keep) or \
                        any(a[0] == c[1] and abs(a[1] - c[2]) < 6 for a in avoid):
                    continue
                keep.append(c)
        for key in sorted(ours, key=lambda k: -ours[k])[:n - 1]:
            add([c for c in cand if c[1] == key], lambda c: 1)
        add([c for c in cand if not videos[c[1]].tale],
            lambda c: 1 if c[1] in wide and len(serve) > 2 else 3 if len(serve) < 3 and videos[c[1]].file is not None and videos[c[1]].dur > 180 else 2)
        add([c for c in cand if videos[c[1]].tale][:1], lambda c: 1)
        return sorted(keep, reverse=True)
    first = {lid: best(lid) for lid in pool}
    on = [v for keep in first.values() for v in {c[1] for c in keep}]
    wide = {v for v in set(on) if on.count(v) > max(6, .4 * len(pool))}          # one video that tells the whole story: a single place per line, not two
    return {lid: best(lid, wide) for lid in pool} if wide else first


class Roll:
    """one file on the disk. Its cuts are found once and its frames looked at once; every line then chooses in that"""

    def __init__(self, f, vid):
        self.f, self.want, self.bad, self.ends = f, [], [], []
        own = vid.file is not None and len(vid.t)
        self.t, self.e = (np.asarray(vid.t, float) - .04, vid.e) if own else (np.zeros(0), np.zeros((0, 768), np.float32))

    def regions(self):
        out = []
        for a, b in sorted((float(int(a)), float(int(b) + 1)) for a, b in self.want):
            if out and a <= out[-1][1] + 4:
                out[-1][1] = max(b, out[-1][1])
            else:
                out.append([a, b])
        return out

    def end(self, a, b):
        """where the passage [a, b] really ends"""
        return next((min(b, y) for x, y in self.ends if x <= a < y), a)

    def near(self, a, b):
        return np.nonzero((self.t >= a) & (self.t <= b))[0]


STEP = 2.0                                                          # s between the frames looked at, as in own_files


def scan_rolls(rolls):
    """cuts, dissolves and black frames of every wanted region, one decode each. A little more on each side: a dissolve is only seen
    whole, and one that starts in the last frames of a take is still a dissolve"""
    todo = [(r, max(0.0, a - 1), b + 1.5) for r in rolls for a, b in r.regions()]

    def one(x):
        r, a, b = x
        return r, a, takes.bad_and_end(r.f, a, b - a)
    with ThreadPoolExecutor(JOBS) as ex:
        for r, a, (bad, end) in ex.map(one, sorted(todo, key=lambda x: x[1] - x[2])):
            r.bad = sorted({*r.bad, *bad})
            if end:
                r.ends.append((a, end))
    return len(todo)


def look_rolls(plan):
    """vectors of the frames that can be in a take. A stretch between two cuts too short for the line is never looked at, and
    neither is a moment already looked at (the user's own files have a vector every 2 s)"""
    fits = {}
    for p in plan:
        fits.setdefault(p["roll"], set()).update(p["fits"])
    fr, at = [], []
    for r, fs in fits.items():
        for a, b in r.regions():
            t = a + .5 + STEP * np.arange(int((b - a) / STEP) + 1) + STEP / 2 - .04
            ok = np.array([any(x <= u <= y for x, y in fs) and not np.any(np.abs(r.t - u) < .6 * STEP) for u in t])
            if ok.any():
                n0, n1 = np.nonzero(ok)[0][[0, -1]]
                g = decode(r.f, 1 / STEP, a + .5 + STEP * n0, STEP * (n1 - n0 + 1))
                for i, f in enumerate(g[:n1 - n0 + 1]):
                    if ok[n0 + i]:
                        fr.append(f)
                        at.append((r, float(t[n0 + i])))
    if fr:
        e = embed(np.stack(fr))
        for r in fits:
            ix = [i for i, x in enumerate(at) if x[0] is r]
            t, v = np.concatenate([r.t, [at[i][1] for i in ix]]), np.concatenate([r.e, e[ix]])
            o = np.argsort(t)
            r.t, r.e = t[o], v[o]
    return len(fr)


def fetch(job, lines, needs, moms, videos, net):
    """download only the chosen seconds, then the best clean take inside them -> candidates per line"""
    d = Path(job) / "find" / "clips"
    raw = Path(job) / "find" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    spans = {}
    for lid, cs in moms.items():
        need = lines[lid]["end"] - lines[lid]["start"] + .5
        for sc, v, t, s, sd in cs:
            pad = max(3.0, min(12.0, videos[v].gap * 1.2))
            spans.setdefault(v, []).append([max(0.0, t - need / 2 - pad), min(videos[v].dur, t + need / 2 + pad + 1)])
    jobs = []
    for v, ss in spans.items():
        ss.sort()
        mg = [ss[0][:]]
        for a, b in ss[1:]:
            if a <= mg[-1][1] + 4 and b - mg[-1][0] < 75:
                mg[-1][1] = max(b, mg[-1][1])
            else:
                mg.append([a, b])
        jobs += [(v, a, b) for a, b in mg]
    files, mb, t0, bad = {}, [0.0], time.time(), []

    def get(j):
        v, a, b = j
        vid = videos[v]
        if vid.file is not None:
            return j, (Path(vid.file), 0.0)
        nm = f"{re.sub(r'[^A-Za-z0-9_-]+', '_', v)[:60]}_{int(a)}_{int(b)}"
        f, side = raw / f"{nm}.mp4", raw / f"{nm}.json"
        if f.exists() and side.exists():
            return j, (f, json.loads(side.read_text())["offset"])
        if vid.url:                                                  # archive.org: these seconds only, exact start
            why = None
            try:                                                     # a slow or broken film loses its own passage, never the others
                if getattr(vid, "cut", None):
                    why = "no copy could be read" if vid.cut(a, b, f) is False else None
                else:
                    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{a:.2f}", "-i", vid.url, "-t", f"{b - a:.2f}", "-an", "-c:v", "libx264", "-preset", "ultrafast",
                                    "-crf", "14", "-pix_fmt", "yuv420p", "-threads", "2", str(f)], capture_output=True, timeout=180)
            except (subprocess.TimeoutExpired, RuntimeError, OSError) as e:
                why = "too slow" if isinstance(e, subprocess.TimeoutExpired) else re.sub(r"//[^@/ ]*@", "//", str(e))[:90] or type(e).__name__
            if not why and f.exists() and f.stat().st_size > 20000:  # after an error, what is on the disk is half a passage
                side.write_text(json.dumps({"offset": a, "video": v}))
                mb[0] += f.stat().st_size / 1e6
                return j, (f, a)
            bad.append(f"{v}: {why or 'not readable'}")
            return j, None
        err = "?"
        for k in range(2):                                          # a 403 is usually an expired address: one fresh lookup
            if net is None or net.dead:
                err = net.why if net else "no connection"
                break
            try:
                if k:
                    vid.info = yt_fast.lookup(v, vid.lane, fresh=True)
                off = yt_fast.window(vid.info, vid.lane, a, b - a, f)
                side.write_text(json.dumps({"offset": off, "video": v}))
                mb[0] += f.stat().st_size / 1e6
                return j, (f, off)
            except yt_fast.Blocked as e:
                net.refuse(vid.lane, e)
                err = "refused by YouTube"
                break
            except Exception as e:                                   # noqa: BLE001
                err = re.sub(r"//[^@/ ]*@", "//", str(e))[:90]
        bad.append(f"{v}: {err}")
        return j, None
    with ThreadPoolExecutor(max(4, min(8, (net.n if net else 0) + 3))) as ex:
        for j, r in ex.map(get, jobs):
            files[j] = r
    print(f"  {len(jobs)} passages, {mb[0]:.0f} MB in {time.time() - t0:.0f} s" + (f"; {len(bad)} failed ({bad[0]})" if bad else ""), flush=True)

    rolls, plan, lost = {}, [], 0
    for lid, cs in moms.items():
        for sc, v, t, s, sd in cs:
            vid = videos[v]
            j = next((j for j in jobs if j[0] == v and j[1] <= t <= j[2] and files.get(j)), None)
            if not j:
                lost += 1
                continue
            src, off = files[j]
            want = lines[lid]["end"] - lines[lid]["start"] + .5
            a = max(0.0, t - off - want / 2 - vid.gap - 2) if vid.file is None else max(0.0, t - want - 1 - vid.gap)
            b = a + (2 * (want / 2 + vid.gap + 3) if vid.file is None else 2 * want + 2 + 2 * vid.gap)
            r = rolls.setdefault(str(src), Roll(src, vid))
            r.want.append((a, b))
            plan.append({"lid": lid, "v": v, "t": t, "sc": sc, "sd": sd, "off": off, "roll": r, "a": a, "b": b, "want": want})
    t1 = time.time()
    n1 = scan_rolls(rolls.values())
    t2 = time.time()
    for p in plan:
        r, p["fits"], p["ways"] = p["roll"], [], []
        end = r.end(p["a"], p["b"])
        for w in (p["want"], max(2.0, (p["want"] - .5) * .72)):       # a shorter clean take beats a longer dirty one
            w = min(w, end - p["a"] - .2)
            if w >= 1.5:
                fit = takes.stretches(r.bad, p["a"], end, w)
                p["ways"].append((w, fit))
                p["fits"] += fit
    n2 = look_rolls(plan)
    t3 = time.time()

    def choose_take(p, busy):
        """the clean start whose frames show the line best -> (match, start, length, its frames, shorter than asked?) or None.
        A take of full length goes first, unless the shorter one shows the line clearly better"""
        r, out = p["roll"], None
        for n, (w, fit) in enumerate(p["ways"]):
            best = None
            for x, y in fit:
                k = r.near(x, y)
                if not len(k):
                    continue
                val = sims(r.e[k], needs[p["lid"]]["show"])
                for st in [x + i / 3 for i in range(int((y - w - x) * 3 + 1e-6) + 1)]:
                    if any(b is r and st < q and st + w > p0 for b, p0, q in busy):
                        continue
                    m = float(np.interp(np.arange(st + 1 / 6, st + w, 1 / 3), r.t[k], val).mean())
                    if best is None or m > best[0]:
                        inside = r.near(st, st + w)
                        best = (m, st, w, inside if len(inside) else k[[int(np.argmin(np.abs(r.t[k] - st - w / 2)))]], n > 0)
            if best and (out is None or best[0] > out[0] + .03):
                out = best
        return out
    picks = {}
    for i, p in enumerate(plan):
        busy = [(plan[q]["roll"], g[1], g[1] + g[2]) for q, g in picks.items() if g and plan[q]["lid"] == p["lid"]]
        picks[i] = choose_take(p, busy)

    def take(i):
        p, got = plan[i], picks[i]
        if not got:
            return None
        _, st, w, ix, short = got
        lid, v, off, src = p["lid"], p["v"], p["off"], p["roll"].f
        vid, need, e = videos[v], needs[lid], p["roll"].e[ix]
        dest = d / lid / f"{re.sub(r'[^A-Za-z0-9_-]+', '_', v)[:50]}_{int((st + off) * 10)}.mp4"
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{st:.3f}", "-i", str(src), "-t", f"{w:.3f}", "-an", "-c:v", "libx264",
                            "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", "-threads", "2", str(dest)], capture_output=True)
        ck = takes.check(dest)                                  # the written file, never the source alone
        flags = [f for f in ck.get("flags", []) if not (f == "bw" or f == "static")] + [f for f in ck.get("soft", []) if f in ("bars", "maybe_caption", "maybe_watermark")]
        if (sz := ck.get("size")) and sz[1] > sz[0]:
            flags.append("upright")
        look = float(sims(e, need["show"]).mean())
        if np.max([sims(e, x) for x in TALK], 0).mean() - look > .012:                 # (a frame every 2 s: .015 at 3 frames a second)
            flags.append("talking")
        if short:
            flags.append(f"only {w:.1f} s")
        if vid.tale:
            flags.append("another channel's story")
        far = off_era(needs[lid].get("era"), vid.meta.get("title"), shot_in(vid), e)
        if far:
            flags.append(far)
        said = [c[1] for c in vid.cap if st + off - 4 < c[0] < st + off + w + 1]
        return {"line": lid, "kind": "video", "file": str(dest.relative_to(Path(job))).replace("\\", "/"), "from": round(st + off, 2), "len": round(w, 2),
                "at": round(st + off + float(vid.meta.get("base") or 0), 2), "raw": str(src), "raw_at": round(st, 3),
                "source": vid.key, "title": vid.meta.get("title"), "author": vid.meta.get("channel"), "date": vid.meta.get("date"),
                "page": vid.meta["page"] + (f"&t={int(st + off + vid.meta.get('base', 0))}s" if "youtube" in vid.meta["page"] else ""), "licence": vid.meta.get("licence"),
                "size": ck.get("size"), "score": round(p["sc"], 2), "look": round(look, 3), "said": round(p["sd"], 2),
                "heard": " ".join(said)[:140], "flags": flags}
    out, dropped = {}, lost
    with ThreadPoolExecutor(JOBS) as ex:
        for r in ex.map(take, range(len(plan))):
            if r:
                out.setdefault(r["line"], []).append(r)
            else:
                dropped += 1
    print(f"  {n1} passages scanned {t2 - t1:.0f} s, {n2} frames compared {t3 - t2:.0f} s, takes cut and checked {time.time() - t3:.0f} s", flush=True)
    print(f"  {sum(map(len, out.values()))} clean takes for {len(out)} lines, {dropped} moments had none ({time.time() - t0:.0f} s)", flush=True)
    return out

