"""
sources.py - which ORIGINAL video a clip comes from (shared helper).

The builder's repeat rule ("a source video at most 3 times, >= 90 s apart; a source window once") and qa_gate's
source_repeat row count on this key, so it must survive renames, re-encodes (normalize_clips.py), reframed copies
(`_rf`), library parts (`<id>@2`) and timestamped links (`&t=59s`). Every path that writes candidates (source.py
library / cut / real / stock / pick) records it as "source_id"; the builder recomputes it when a clip lacks it.

    source_id(entry)   -> "yt:<11-char id>" for any YouTube link or id, host + path (+ the query minus time / share
                          parameters) for any other page, else "file:<stem>" with derived suffixes stripped
"""
import re
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

_YT_URL = re.compile(r"(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|embed/|live/|v/)|youtu\.be/)([A-Za-z0-9_-]{11})")
_YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_LIB_FILE = re.compile(r"^(?:lib|official|yt)_([A-Za-z0-9_-]{11})(?:-\d+)?(?:_\d+)?$")   # library_cut / real_assets names
_DERIVED = re.compile(r"(?:_rf|_norm|_conf|_cfr|_slow[\d.]*|_\d{2,3}fps)+$")
_DROP_Q = {"t", "s", "start", "time_continue", "feature", "si", "lc", "ab_channel", "list", "index", "pp", "utm_source",
           "utm_medium", "utm_campaign", "ref"}
GENERIC = {"youtube", "official_yt", "coverr", "mixkit", "commons", "openverse", "nasa", "archive", "loc", "nara",
           "x_media", "stock", "generic", "official", "real", "library", "free"}
_MEDIA_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".jpg", ".jpeg", ".png", ".webp", ".gif"}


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
