"""
sources.py - which ORIGINAL video a clip comes from (shared helper).

The builder's repeat rule ("a source video at most 3 times, >= 90 s apart; a source window once") and qa_gate's
source_repeat row count on this key, so it must survive renames, re-encodes (normalize_clips.py), reframed copies
(`_rf`), library parts (`<id>@2`) and timestamped links (`&t=59s`). Every path that writes candidates (source.py
library / cut / real / stock / pick) records it as "source_id"; the builder recomputes it when a clip lacks it.

    source_id(entry)   -> "yt:<11-char id>" for any YouTube link or id, host + path (+ the query minus time / share
                          parameters) for any other page, else "file:<stem>" with derived suffixes stripped
    uses(job)          -> every moving or still picture of a film: its scene, its original, the seconds inside it (ASSETS.md,
                          the `<file>.txt` note beside a cut clip: `source|in|dur|filter`)
    repeats(uses)      -> pairs of scenes that show the same picture, whatever the files are called
    generated(*words)  -> the mark of a generated clip or photo in its address, title or description, else ""
"""
import re
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit

_YT_URL = re.compile(r"(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|embed/|live/|v/)|youtu\.be/)([A-Za-z0-9_-]{11})")
_YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_LIB_FILE = re.compile(r"^(?:lib|official|yt)_([A-Za-z0-9_-]{11})(?:-\d+)?(?:_\d+)?$")   # library_cut / real_assets names
_DERIVED = re.compile(r"(?:_rf|_norm|_conf|_cfr|_slow[\d.]*|_\d{2,3}fps)+$")
_DROP_Q = {"t", "s", "start", "time_continue", "feature", "si", "lc", "ab_channel", "list", "index", "pp", "utm_source",
           "utm_medium", "utm_campaign", "ref"}
GENERIC = {"youtube", "official_yt", "coverr", "mixkit", "commons", "openverse", "nasa", "archive", "loc", "nara",
           "x_media", "stock", "generic", "official", "real", "library", "free"}
_MEDIA_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".jpg", ".jpeg", ".png", ".webp", ".gif"}

# generated pictures are never used. Coverr mixes them in: its page has a badge, the address of the file mostly `gen-3-alpha` or `user-ai-generation`. A fashion show or an airport is a "runway"
# too, Luma, Sora and Kling are names of people and places: those words count only beside a number, "ai", "labs" ... or after "made with"
GENERATED = re.compile(r"""(?ix) gen-?[2345]-(?:alpha|turbo|\d) | \bai-(?:generat|made|created|video-gen|image-gen) | user-ai- | generat(?:ed|ive)-(?:by-|with-|using-|via-)*(?:an-)?(?:ai\b|artificial)
    | generative-ai | artificial-intelligence-generated | made-with-ai\b | \bkuenstliche-intelligenz-generiert | synthid | \bpd-algorithm\b
    | runway-?ml | runway-(?:gen|aleph|ai)\b | midjourney | stable-?diffusion | \bsdxl\b | dall-?e-?[23]\b | \bdall-e\b | gpt-image | nano-?banana | seedance | seedream | hailuo | higgsfield | ideogram\b
    | openai-sora | text-to-(?:video|image) | dream-?machine-(?:ai|luma) | adobe-firefly | firefly-(?:ai|image|\d) | flux-?(?:1|2|dev|pro|schnell)\b | imagen-?[234]\b | grok-imagine | leonardo-?ai | minimax-(?:video|ai|\d)
    | \b(?:sora|kling|luma|veo|pika|hunyuan|wan)-?(?:ai|labs?|video|gen|turbo|dream|ray|\d(?:-\d)?)\b
    | \b(?:made|created|generated|rendered|produced|erstellt|cree)-(?:with|by|using|via|in|from|mit|avec)-(?:[a-z0-9]+-){0,2}(?:ai|sora|veo|kling|luma|pika|runway|grok|gemini|chatgpt|copilot|bing|firefly|imagen|flux|craiyon)\b""")
_BARE = re.compile(r"\b(?:runway|sora|kling|luma|veo|pika)\b")          # in the address of a file of a stock library that mixes them in


def generated(*words):
    """"" or the mark that says: generated"""
    for w in words:
        w = str(w or "")
        t = re.sub(r"[^a-z0-9]+", "-", unquote(re.sub("<[^>]+>", " ", w)).lower())
        m = GENERATED.search(t) or ("cdn.coverr.co" in w.lower() and _BARE.search(t))
        if m:
            return m[0]
    return ""


def from_value(v):
    """one link or id -> its key (None when it names no video)"""
    v = str(v or "").strip()
    if not v or v.lower() in GENERIC:
        return None
    m = _YT_URL.search(v)
    if m:
        return "yt:" + m.group(1)
    if v.startswith("yt:") or v.startswith("file:"):
        return v
    if re.match(r"^https?://", v, re.I):
        u = urlsplit(v)
        q = sorted((k, x) for k, x in parse_qsl(u.query) if k.lower() not in _DROP_Q)
        host = u.netloc.lower()
        host = host[4:] if host.startswith("www.") else host
        return host + u.path.rstrip("/") + (("?" + urlencode(q)) if q else "")
    if Path(v).suffix.lower() in _MEDIA_EXT or "/" in v or "\\" in v:
        return file_key(v)
    base = v.split("@")[0]                                   # a library part: <id>@2
    return "yt:" + base if _YT_ID.match(base) else base


def file_key(f):
    """a file with no link: library clip names carry the video id; otherwise the stem without derived suffixes"""
    stem = _DERIVED.sub("", Path(str(f)).stem)
    m = _LIB_FILE.match(stem)
    return "yt:" + m.group(1) if m else "file:" + stem


def source_id(c, file=None):
    """the original video of a candidate / selection entry (dict with any of source_id, source, page, library_video,
    url, file)"""
    own = str(file or c.get("file") or "")
    for k in ("source_id", "source", "page", "library_video", "url"):
        key = from_value(c.get(k)) if c.get(k) else None
        if key and not (k == "source" and key.startswith("file:") and Path(str(c[k])).name == Path(own).name):
            return key                                        # (a "source" that is just the clip itself says nothing)
    f = file or c.get("file") or c.get("source")
    return file_key(f) if f else None


def tag(cands):
    """add "source_id" to every candidate dict that lacks it (in place); returns the list"""
    for c in cands or []:
        if isinstance(c, dict) and not c.get("source_id"):
            k = source_id(c)
            if k:
                c["source_id"] = k
    return cands


# ------------------------------------------------------------------ no picture twice: the address and the second inside it
FAR = 30.0            # s between two moments of one video: far enough to be another picture
_ROW = re.compile(r"^\s*[-*]\s*([^:|]+):\s*([A-Za-z]+)\s*\|(.*)$")
_URL = re.compile(r"https?://[^\s|,;)]+")
_T = r"(?:\d+:)?\d+(?:\.\d+)?"
_RANGE = re.compile(rf"(?<![\w.$/:#-])({_T})\s*(s|sec)?\s*(?:to|-|\u2013|\.\.)\s*({_T})(?![\w:%/-]|\.\d)\s*(s\b|sec\b)?(?!\s*(?:million|billion|thousand|percent|years?|%|px|x\b))", re.I)
_POINT = re.compile(rf"\b(?:at|from)\s+({_T})\s*(?:s\b|sec\b)", re.I)
_VIA = re.compile(r"([\w.@-]+\.(?:mp4|mov|mkv|webm|m4v))(?:\s*\([^)]*?\bfrom\s+([\d.:]+)\s*s?\))?", re.I)
_MOVING = (".mp4", ".mov", ".mkv", ".webm", ".m4v")
_STILL = (".jpg", ".jpeg", ".png", ".webp", ".gif")


def _sec(v):
    a = str(v).split(":")
    return float(a[0]) if len(a) == 1 else float(a[0]) * 60 + float(a[1])


def _windows(text):
    """[(t0, t1)] written in a row: `45.2-49.9 s`, `45.2 to 49.9`, `4:44.6-4:50.7`, `at 79 s`"""
    out = []
    for a, u, b, v in _RANGE.findall(text):
        x, y = _sec(a), _sec(b)
        if y > x and y - x < 600 and (u or v or "." in a + b or ":" in a + b or (len(a) < 4 and len(b) < 4)):
            out.append((x, y))
    return out or [(_sec(a), None) for a in _POINT.findall(text)]


def uses(job, windows=None):
    """[{"id", "key", "t0", "t1", "via", "still"}] from the job's ASSETS.md, one per window. `via`: the seconds count inside that cut
    file, not inside the original. windows {scene id: [(file name, in, out)]}: what the booked film plays of each file."""
    job, out = Path(job), []
    try:
        rows = (job / "ASSETS.md").read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in rows:
        m = _ROW.match(line)
        if not m or m.group(2).lower() != "real":
            continue
        fields = [f.strip() for f in m.group(3).split("|")]
        u = next((_URL.search(f) for f in fields if _URL.search(f)), None)
        if not u:
            continue
        at = next(i for i, f in enumerate(fields) if _URL.search(f))
        url, files = u.group(0), " ".join(fields[:at])
        key, tail = from_value(url), " | ".join([_URL.sub(" ", fields[at])] + fields[at + 1:])
        path = urlsplit(url).path.lower()
        still = path.endswith(_STILL)                          # a picture file or a file page; an article is a page, not a picture
        moving = key.startswith("yt:") or path.endswith(_MOVING) or any(x in files.lower() for x in _MOVING)
        if not (still or moving):
            continue
        wins, via, off = [], None, 0.0
        if not still:
            v = _VIA.search(tail)
            head = tail[:v.start()] if v else tail
            wins = _windows(head if _windows(head) else tail)
            if v and not _windows(head):
                via, off = v.group(1).lower(), _sec(v.group(2)) if v.group(2) else 0.0
                wins = _windows(tail[v.end():])
                if v.group(2):
                    via = None
            if not wins:                                       # the note beside the cut clip
                for f in re.findall(r"[^\s,]+\.(?:mp4|mov|mkv|webm|m4v)", files, re.I):
                    for n in sorted((job / f).parent.glob(Path(f).stem + ".txt")) if (job / f).parent.is_dir() else []:
                        q = n.read_text(encoding="utf-8", errors="replace").strip().split("|")
                        try:
                            wins.append((float(q[1]), float(q[1]) + float(q[2])))
                            via = Path(q[0]).name.lower()
                        except (IndexError, ValueError):
                            pass
        for sid in re.split(r"[\s,+/]+", m.group(1).strip()):
            mine = wins
            if not wins and not still:                         # one long file, played from two places
                mine = [(a, b) for f, a, b in (windows or {}).get(sid, []) if a > .05]
            for t0, t1 in mine or [(None, None)]:
                e = dict(id=sid, key=key, t0=None if t0 is None else t0 + off, t1=None if t0 is None else (t1 if t1 is not None else t0) + off,
                         via=via, still=still)
                if e not in out:
                    out.append(e)
    return out


def repeats(rows, far=FAR):
    """[(kind, a, b, gap)]: "same" = the same picture (the windows meet, or one still in two scenes), "near" = the same video, moments
    less than `far` s apart, "unknown" = (ids, key): the rows do not say which seconds. One entry per pair of scenes, the worst."""
    by, best, dark = {}, {}, {}
    for r in rows:
        by.setdefault(r["key"], []).append(r)
    for key, L in by.items():
        for i, a in enumerate(L):
            for b in L[i + 1:]:
                if a["id"] == b["id"]:
                    continue
                if a["still"] or b["still"]:
                    kind, gap = "same", 0.0
                elif a["t0"] is None or b["t0"] is None or a["via"] != b["via"]:
                    dark.setdefault(key, {}).update({a["id"]: 1, b["id"]: 1})
                    continue
                else:
                    gap = max(0.0, max(a["t0"], b["t0"]) - min(a["t1"], b["t1"]))
                    if gap >= far:
                        continue
                    kind = "same" if gap <= 0.5 else "near"
                k = tuple(sorted((a["id"], b["id"])))
                if k not in best or (kind, gap) > (best[k][0], -best[k][3]) and kind == "same":
                    best[k] = (kind, a, b, gap)
    out = sorted(best.values(), key=lambda q: (q[0] != "same", q[3]))
    return out + [("unknown", list(ids), key, None) for key, ids in dark.items() if len(ids) > 1]
