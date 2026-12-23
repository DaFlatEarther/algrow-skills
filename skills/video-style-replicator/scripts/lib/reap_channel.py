#!/usr/bin/env python3
"""A channel link -> the measured editing style of that channel, ready to be written down as code.

    python analyze.py channel all   "https://www.youtube.com/@channel" --out work/<slug>/reap [--n 6] [--seed VIDEO_URL] [--kind long|short]
    python analyze.py channel pick  URL --out DIR [--n 6] [--seed VIDEO_URL] [--kind long|short]   # which videos to study
    python analyze.py channel plan  --out DIR                                  # footage, MB, YouTube requests, minutes (no call)
    python analyze.py channel fetch --out DIR [--audio] [--no-subs]            # download only the windows to study
    python analyze.py channel words --out DIR                                  # whisper on the windows' audio -> subs/, words/
    python analyze.py channel local FILE [FILE ...] --out DIR [--whole]        # the same windows from video files on disk
    python analyze.py channel analyze --out DIR                                # analyze.py on every window (-> merged.json)
    python analyze.py channel devices --out DIR                                # lib/style_devices.py: shot kinds, OCR text, looks
    python analyze.py channel style --out DIR                                  # lib/channel_style.py: style/CHANNEL_STYLE.md
    python analyze.py channel sweep --out DIR [--sweep-n 10] [--top 3] [--cover 1] [--height 360] [--plan-only]   # whole videos, low res
    python analyze.py channel sweep --out DIR FILE [FILE ...]                  # the same from files on disk (nothing copied)
    python analyze.py channel inventory --out DIR                              # lib/inventory.py: every moment, grouped -> LABELS.md
    python analyze.py channel full --out DIR [VIDEO_ID ...]                    # the sweep's videos whole, at 1080p -> full/
    python analyze.py channel clip --out DIR VIDEO_ID@MM:SS [...] [--dur 8]    # 720p+ clips, each from 1 s before its moment (or ID@MM:SS-MM:SS)

A style is what REPEATS across a channel's videos, so the skill studies several videos, not one:
  pick     lists the channel's uploads (one flat request, no page per video) and keeps the N that did best for their age:
           views / median views of the 10 videos uploaded around them (a channel grows, so a global median would favour
           recent uploads). Skipped: the newest 2 videos (views still coming in), lives, premieres, trailers, teasers,
           announcements, compilations / marathons (by title, or longer than 3x the channel's median and 90 min), and
           videos under 3 min (long) or over 3 min (short). Two parts of one series (or a re-upload) count once: only the
           best part is kept ("World War 1 / 2", "F-35 / F-22" are different videos). A pick must reach half its local
           median (x0.5): past the channel's real outliers the list is NOT padded with its flops; pick says "only K".
           The next 6 best go to a bench: a pick that cannot be fetched (members-only, private, removed, age-restricted)
           is replaced from it, never retried. --seed puts one video first whatever its score (the video the user sent).
           --kind short studies the channel's Shorts (each taken whole, up to 3 min).
  plan     what fetch will cost before it runs: footage seconds, MB, YouTube requests and minutes.
  fetch    downloads only windows of each video (DASH byte ranges of <= 8 MB, no cookies, video only). The more videos,
           the less of each (about 19 min of footage in all): up to 5 videos 3 windows of ~75 s (the opening, 40-50 %,
           85-95 %); 6-7 videos 3 smaller windows; from 8 videos 2 windows (opening + middle) and the top 3 picks keep a
           ~25 s ending (88-95 %) so outros and end cards are still seen; never under 2 x 30 s a video. Also saves the
           video's subtitles (subs/<id>.json) and its page facts (meta/<id>.json: title, length, date, chapters, uploader).
           --audio adds the window's sound (the m4a stream, same byte-range method) for analyze.py sound; on a video with
           dubs the ORIGINAL audio track is taken. Subtitles and the title come in the video's ORIGINAL language (YouTube
           translates both for a viewer in another country). --no-subs skips YouTube's subtitles; then, or when the
           subtitle endpoint refuses (429), faster-whisper writes the words from the windows' own audio (needs --audio).
           A subtitle 429 rests the subtitles only (an hour, remembered): the windows keep downloading.
  words    whisper on the windows' audio for every video without subs/<id>.json (also after a fetch without --audio
           was redone with it, or for `local` files).
  local    the same windows cut from files on disk (no download): a reference the user sent, or full downloads.
           --whole keeps each file whole (short references).
  analyze  runs analyze.py on every window: cuts, shot lengths, moves, transitions, look, keyframes, contact sheets.
  devices  lib/style_devices.py: shot kinds with SigLIP, graphic looks, OCR text on footage, colours (REPORT.md).
  style    lib/channel_style.py: cuts vs pop-ins ("something new every X s"), documentary device labels, text that appears,
           overlays and the channel bug, device classes (style / label only / occasional / one-off / base layer),
           palette, grade, structure -> style/CHANNEL_STYLE.md + dev_<k>.jpg + palette.png + look.jpg + sheets/.

  sweep    the EXHAUSTIVE pass: the 3 most watched videos + the picks + the bench, up to --sweep-n (10), each WHOLE (or
           --cover of it, spread from start to end; 40 min a video at most) at low resolution (360p H.264, ~0.05 MB/s)
           with its sound and subtitles. ~7 API requests a video + 8 MB byte ranges; the first bot check / 429 stops it.
           Checks the free disk first (--min-free-gb). -> sweep/<id>_<k>.mp4, sweep.json (videos, minutes, requests).
  inventory  lib/inventory.py on the sweep: every shot AND every event inside shots (transitions, pop-ins, ticking
           regions = counters / typing / graphs drawing, screen-wide effects = RGB split / scanlines / noise / flashes,
           scrolls, camera moves, sound hits), grouped by look. Nothing is dropped for being rare: frequency is an
           attribute. -> inventory/inventory.json, INDEX_*.jpg, groups/G*.jpg, categories/*.jpg, LABELS.md, CATEGORIES.md.
  clip     720p+ clips of moments of the sweep (the inventory shows VIDEO_ID@MM:SS on every tile), for font and texture
           work on a device the hi-res windows did not catch. Give all moments in ONE call: they download side by side.
           Cut from full/<id>.mp4 when that is there, without a download.
           ID@4:12 starts 1 s before 4:12 and lasts --dur; ID@4:12-4:20 is exactly those seconds. hd/clips.json says
           which seconds each file holds. Three failures in a row stop the call.

Output folder: picks.json, windows/<id>_<k>.mp4, windows.json, subs/, meta/, analysis/, devices/, style/, sweep/, inventory/, hd/.
Then read style/CHANNEL_STYLE.md and REPORT.md, view every montage and sheet, zoom on each device (analyze.py seq /
zoom), write style/BREAKDOWN.md by eye, and build the HyperFrames style pack (steps/1-pack.md, references/channel-reap.md).

YouTube: about 1200 requests in 27 min from one home IP passed once, and the IP was flagged about an hour later. A
6-video reap is ~60-120 requests. Run ONE reap at a time; after a bot check, wait about an hour (source.py yt remembers it).
These windows are analysis copies: never put them in an output video, never publish them.
"""
import argparse
import json
import math
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

SKIP = re.compile(r"(?i)\b(live|livestream|live stream|stream|trailer|teaser|coming soon|announcement|channel update|q ?& ?a|"
                  r"premiere|shorts? compilation|podcast|full episode|members only)\b|#shorts\b")
COMPIL = re.compile(r"(?i)\b(compilation|marathon|binge|full series|all episodes|all parts|supercut|best of|mega ?(episode|video))\b"
                    r"|\b\d+\+? ?(hours?|hrs?) (of|long|compilation|marathon|to fall asleep|for sleep)\b|[(\[]\s*\d+\+? ?(hours?|hrs?)\s*[)\]]")
TUTORIAL = re.compile(r"(?i)\b(guide|tutorial|course|masterclass|lesson|walkthrough|how i (made|edit|animate))\b")
PART = (r"\b(?:part|pt|episode|ep|chapter|vol|volume|season|book)\s*\.?\s*(?:\d+|[ivx]{1,4}|one|two|three|four|five|six)\b"
        r"|\(\s*\d+\s*/\s*\d+\s*\)|\[\s*\d+\s*/\s*\d+\s*\]|#\s*\d+\b")
STOPW = set("the a an of and or in on at to for with is are was were my your his her their this that it its from by as vs how why what when "
            "who will be been has have had not no do does did into over under than then so very most more just about".split())
SERIESW = set("part pt episode ep chapter vol volume season book finale conclusion continued sequel full complete documentary "
              "remastered remaster reupload re upload hd 4k new updated extended cut version edition one two three four five six".split())
DEAD = re.compile(r"(?i)members[- ]only|join this channel|private video|video is private|video unavailable|no longer available|"
                  r"has been removed|been terminated|confirm your age|age[- ]restricted|inappropriate for some users|"
                  r"live event will begin|premieres in")
X_FLOOR = 0.5
BUDGET_S = 1125          # s of footage in all from 5 videos on
PER_VIDEO_MAX, PER_VIDEO_MIN = 225, 60
END_TOP, END_CAP = 3, 25
MB_PER_S = 0.15          # 720-1080p H.264 video only


def _out(a):
    p = Path(a.out)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _vid(url):
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/)([A-Za-z0-9_-]{11})", url or "")
    return m.group(1) if m else None


def _j(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default


# ---------------------------------------------------------------- series
def _toks(t):
    return [w for w in re.findall(r"[a-z0-9]+", (t or "").lower()) if w not in STOPW]


def _part_toks(t):
    return {w for m in re.finditer(PART, t) for w in re.findall(r"[a-z0-9]+", m.group(0))}


def same_series(a, b):
    """two parts of one series, or a re-upload. Titles from one template ("The History of WW1 / of Vietnam") are
    different videos: only differing words that are part / version words, or numbers INSIDE a part marker, count."""
    ta, tb = (a or "").lower(), (b or "").lower()
    A, B = set(_toks(ta)), set(_toks(tb))
    if not A or not B:
        return False
    diff = A ^ B
    num = lambda w: w.isdigit() or bool(re.fullmatch(r"[ivx]{1,4}", w))
    if not diff:
        return True
    if all(num(w) or w in SERIESW for w in diff):
        nums = {w for w in diff if num(w)}
        if not nums or nums <= (_part_toks(ta) | _part_toks(tb)):
            return True
    pa, pb = re.search(PART, ta), re.search(PART, tb)
    if pa and pb:
        subj = lambda t: set(_toks(re.sub(PART, " ", t))) - SERIESW
        sa, sb = subj(ta), subj(tb)
        if {w for w in sa if num(w)} != {w for w in sb if num(w)}:
            return False
        ha, hb = set(_toks(ta[:pa.start()])) - SERIESW, set(_toks(tb[:pb.start()])) - SERIESW
        if ha and ha == hb:
            return True
        ca, cb = {w for w in sa if not num(w)}, {w for w in sb if not num(w)}
        if ca and cb and len(ca & cb) / min(len(ca), len(cb)) >= 0.6:
            return True
    return False


# ---------------------------------------------------------------- pick
def list_channel(url, limit=120, kind="long"):
    import yt_fast
    base = re.sub(r"/(videos|shorts|streams|featured|playlists)/?$", "", url.rstrip("/"))
    lane = yt_fast.Lane(None)
    with yt_fast._ydl(lane, extract_flat=True, playlistend=limit) as y:    # paces and counts each request yt-dlp sends
        info = y.extract_info(base + ("/shorts" if kind == "short" else "/videos"), download=False)
    out = []
    for i, e in enumerate((info or {}).get("entries") or []):
        out.append({"pos": i, "id": e.get("id"), "title": e.get("title") or "", "duration": e.get("duration") or 0,
                    "views": e.get("view_count") or 0, "live": e.get("live_status")})
    return (info or {}).get("channel") or (info or {}).get("uploader") or "", out


def skip_reason(v, kind, med_dur):
    t = v["title"]
    if v["live"] in ("is_live", "is_upcoming", "was_live", "post_live"):
        return "live / premiere"
    if not v["views"]:
        return "no views yet"
    if kind == "long" and v["duration"] and v["duration"] < 180:
        return "under 3 min"
    if kind == "short" and v["duration"] and v["duration"] > 180:
        return "not a short"
    if SKIP.search(t):
        return "trailer / live / announcement"
    if COMPIL.search(t) or (kind == "long" and v["duration"] and med_dur and v["duration"] > max(3 * med_dur, 5400)):
        return "compilation / marathon"
    return None


def pick(a):
    out = _out(a)
    name, vids = list_channel(a.url, a.limit, a.kind)
    if not vids:
        sys.exit("no videos found on that channel (check the link, or try --kind short)")
    durs = [v["duration"] for v in vids if v["duration"]]
    med_dur = statistics.median(durs) if durs else None
    skipped, ok = [], []
    for v in vids:
        why = None if v["id"] else "no id"
        why = why or skip_reason(v, a.kind, med_dur)
        if why:
            skipped.append({"id": v["id"], "title": v["title"], "reason": why})
        else:
            ok.append(v)
    for v in ok:
        near = [w["views"] for w in ok if w is not v and abs(w["pos"] - v["pos"]) <= 5] or [v["views"]]
        v["outlier"] = round(v["views"] / max(1, statistics.median(near)), 2)
    pool = sorted([v for v in ok if v["pos"] >= 2] or ok, key=lambda v: -v["outlier"])
    seed = _vid(a.seed) if a.seed else None
    chosen, low, bench = [], [], []
    if seed:
        s = next((v for v in vids if v["id"] == seed), None) or {"id": seed, "title": "(the video the user sent)", "duration": 0, "views": 0}
        chosen.append(dict(s, seed=True, why="the video the user sent"))
    small = len(ok) <= a.n     # the whole channel fits in the request: study every video (new ones and series parts too)
    for v in (sorted(ok, key=lambda v: -v["outlier"]) if small else pool):
        if any(c["id"] == v["id"] for c in chosen):
            continue
        if small:
            if len(chosen) < a.n:
                chosen.append(dict(v, why=f"x{v['outlier']} its local median; the channel has only {len(ok)} eligible videos: all kept"))
            continue
        if v["outlier"] < X_FLOOR:
            low.append(v)
            continue
        twin = next((c for c in chosen + bench if same_series(c.get("title"), v["title"])), None)
        if twin:
            skipped.append({"id": v["id"], "title": v["title"], "reason": f"same series as \"{twin['title'][:50]}\""})
            continue
        if len(chosen) < a.n:
            chosen.append(dict(v, why=f"x{v['outlier']} its local median"))
        elif len(bench) < 6:
            bench.append(v)
    fewer = None
    if len(chosen) < a.n:
        fewer = (f"only {len(chosen)} video(s) beat half their local median (x{X_FLOOR}); studying those, not padding with flops"
                 + (f" (the next ones: {', '.join('x' + str(v['outlier']) for v in low[:4])})" if low else ""))
    warn = [f"{v['id']} \"{v['title'][:60]}\" looks like a software tutorial, not an edited video: ask for a channel of finished videos"
            for v in chosen if (v.get("duration") or 0) > 3600 and TUTORIAL.search(v.get("title") or "")]
    by_views = [{k: v.get(k) for k in ("id", "title", "duration", "views", "outlier", "pos")}
                for v in sorted(ok, key=lambda v: -(v["views"] or 0))[:15]]       # for the sweep: the most watched videos too
    res = {"channel": name, "url": a.url, "kind": a.kind, "listed": len(vids), "eligible": len(ok), "n": a.n, "picked": chosen,
           "bench": bench, "by_views": by_views, "skipped": skipped[:30], "fewer": fewer, "warnings": warn,
           "dead": (_j(out / "picks.json") or {}).get("dead", {})}
    (out / "picks.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{name}: {len(vids)} {'Shorts' if a.kind == 'short' else 'videos'} listed, {len(ok)} eligible, picked {len(chosen)}")
    for v in chosen:
        print(f"  {v['id']}  x{v.get('outlier', '-'):<5} {v.get('views', 0):>10,} views  {(v.get('duration') or 0) // 60:>3} min  {v['title'][:70]}")
    if fewer:
        print("  NOTE:", fewer)
    for w in warn:
        print("  WARNING:", w)
    sk = {}
    for s in skipped:
        k = re.sub(r" as \".*", "", s["reason"])
        sk[k] = sk.get(k, 0) + 1
    if sk:
        print("  skipped: " + ", ".join(f"{k} x{v}" for k, v in sorted(sk.items(), key=lambda kv: -kv[1])))
    plan(a)


# ---------------------------------------------------------------- windows
def sampling(n):
    """what to fetch of EACH video when n videos share the budget"""
    n = max(1, n)
    per = min(PER_VIDEO_MAX, max(PER_VIDEO_MIN, BUDGET_S / n))
    k = 3 if per >= 150 else 2
    w = int(round(per / k))
    return {"k": k, "w": w, "top": 0 if k == 3 else min(END_TOP, n), "per_video": k * w}


def windows_for(dur, n, rank=1, kind="long"):
    """[(start, length)] of the windows to study in a video of dur seconds (rank = its place in the picks, 1 = best)"""
    if kind == "short" or (dur and dur <= 180):
        return [(0.0, float(dur or 180))]
    sp = sampling(n)
    w = sp["w"]
    if not dur:
        return [(0.0, float(w))]
    if sp["k"] == 3:
        plan_ = [(0.0, w), (0.45 * dur - w / 2, w), (0.90 * dur - w / 2, w)]
    else:
        plan_ = [(0.0, w), (0.50 * dur - w / 2, w)]
        if rank <= sp["top"]:
            plan_.append((0.915 * dur - END_CAP / 2, END_CAP))
    out = []
    for s, l in plan_:
        s = max(0.0, min(s, dur - l - 1))
        if l >= 15 and (not out or s >= out[-1][0] + out[-1][1]):
            out.append((round(s, 1), round(l, 1)))
    return out


def plan(a):
    out = _out(a)
    p = _j(out / "picks.json")
    if not p:
        sys.exit("no picks.json: run pick first")
    picks = p["picked"]
    secs = sum(l for r, v in enumerate(picks, 1) for _, l in windows_for(v.get("duration") or 600, len(picks), r, p.get("kind", "long")))
    mb = secs * MB_PER_S
    reqs = len(picks) * 5 + math.ceil(mb / 8) + 1          # lookup (page + player) + original title + subtitles + stream index, 8 MB ranges, the listing
    mins = len(picks) * 0.4 + secs * 0.02 + secs * 0.35 / 60 * 2
    print(f"[plan] {len(picks)} videos x {sampling(len(picks))['k']} windows: ~{secs / 60:.0f} min of footage, ~{mb:.0f} MB, "
          f"~{reqs} YouTube requests, ~{mins:.0f} min to fetch + analyse (stay under ~600 requests an hour per connection)")


def orig_lang(info):
    """the video's ORIGINAL spoken language. YouTube serves translated titles, dubbed audio tracks and translated automatic
    captions to a client in another country, so info["language"] alone is not enough: the original audio track
    (yt-dlp: language_preference 10 / "original" in its note) wins, then the automatic captions marked "-orig", then
    info["language"]. None when nothing says it."""
    for f in info.get("formats") or []:
        if f.get("vcodec") in (None, "none") and f.get("language") and \
                ((f.get("language_preference") or 0) >= 10 or "original" in (f.get("format_note") or "").lower()):
            return f["language"].split("-")[0]
    orig = [k[:-5] for k in (info.get("automatic_captions") or {}) if k.endswith("-orig")]
    if orig:
        return orig[0].split("-")[0]
    return (info.get("language") or "").split("-")[0] or None


def subtitles(info, lane, dest):
    """the spoken words with times, in the video's ORIGINAL language (own subtitles, else YouTube's automatic ones):
    [[start, end, text]]. One request. A translated track is never taken for an original one (a French channel watched
    from another country would otherwise give English machine translations)."""
    import requests
    import yt_fast
    lang = orig_lang(info)
    subs, auto = info.get("subtitles") or {}, info.get("automatic_captions") or {}
    tracks = None
    if lang:
        order = ((subs, [lang] + sorted(k for k in subs if k.split("-")[0] == lang and k != lang)), (auto, [lang + "-orig", lang]))
    else:                              # unknown: only tracks that say they are the original, or the only manual track
        order = ((auto, sorted(k for k in auto if k.endswith("-orig"))), (subs, list(subs) if len(subs) == 1 else []))
    for pool, keys in order:
        for k in keys:
            if pool.get(k):
                tracks = pool[k]
                break
        if tracks:
            break
    url = next((t["url"] for t in tracks or [] if t.get("ext") == "json3"), None)
    if not url:
        return False
    lane.spend(1)
    r = requests.get(url, proxies=lane.requests_proxies(), timeout=20)
    if r.status_code in (403, 429):
        raise yt_fast.Blocked(f"HTTP {r.status_code} on the subtitles")
    r.raise_for_status()
    out = []
    for ev in r.json().get("events") or []:
        txt = " ".join("".join(sg.get("utf8", "") for sg in ev.get("segs") or []).split())
        if txt:
            t0 = ev.get("tStartMs", 0) / 1000
            out.append([round(t0, 2), round(t0 + ev.get("dDurationMs", 0) / 1000, 2), txt])
    Path(dest).write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return True


def original_title(vid, lane, lang, title):
    """the title as the channel wrote it: YouTube translates titles for the client's country, and a mangled page decode
    leaves U+FFFD marks. oEmbed (one small request) with the original language answers in UTF-8."""
    import requests
    if title and "\ufffd" not in title and not lang:
        return title
    try:
        lane.spend(1)
        r = requests.get("https://www.youtube.com/oembed", params={"url": f"https://www.youtube.com/watch?v={vid}", "format": "json"},
                         headers={"Accept-Language": f"{lang};q=1.0" if lang else "en"}, proxies=lane.requests_proxies(), timeout=15)
        if r.ok:
            t_ = json.loads(r.content.decode("utf-8")).get("title")
            if t_ and "\ufffd" not in t_:
                return t_
    except Exception:
        pass
    return title


SUBS_REST_S = 3600


def subs_resting():
    """a 429 on the subtitle endpoint rests the SUBTITLES only (remembered across runs), never the video byte ranges"""
    import yt_fast
    return (yt_fast._state().get("_subtitles") or {}).get("rest_until", 0) > time.time()


def subs_rest(why):
    import yt_fast
    with yt_fast._SLOCK:
        st = yt_fast._state()
        st.setdefault("_subtitles", {})["rest_until"] = time.time() + SUBS_REST_S
        yt_fast._save(st)
    print(f"  subtitles: {why[:60]} - subtitles rest {SUBS_REST_S // 60} min, the windows keep downloading (whisper fills the words)")


def whisper_subs(out, vid, lang=None, model="small"):
    """the spoken words of a video's windows from their own audio (faster-whisper), when YouTube's subtitles were skipped
    (--no-subs) or refused: subs/<id>.json ([[start, end, text]] in the VIDEO's time, as the subtitles) + words/<window>.json
    ({"words": [{word, start, end}]} in the window's time). Needs the windows' audio (fetch --audio or local files)."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("  faster-whisper not installed: no words (pip install faster-whisper)")
        return False
    ws = [w for w in (_j(out / "windows.json") or []) if w["id"] == vid]
    if not ws:
        return False
    m = WhisperModel(model, device="auto", compute_type="default")
    cpu = [None]

    def transcribe(f):
        try:
            if cpu[0] is None:
                s_, i_ = m.transcribe(f, language=lang or None, word_timestamps=True, vad_filter=True)
                return list(s_), i_
        except RuntimeError as e:          # CUDA listed but its libraries missing (cublas64_12.dll ...): run on the CPU
            print(f"  whisper on the GPU failed ({str(e)[:60]}): CPU instead")
            cpu[0] = WhisperModel(model, device="cpu", compute_type="int8")
        s_, i_ = cpu[0].transcribe(f, language=lang or None, word_timestamps=True, vad_filter=True)
        return list(s_), i_
    lines = []
    (out / "words").mkdir(exist_ok=True)
    for w in sorted(ws, key=lambda w: w["start"]):
        f = out / "windows" / w["file"]
        pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(f)],
                            capture_output=True, text=True)
        if not pr.stdout.strip():
            print(f"  {w['file']}: no audio in the window (fetch with --audio): no words")
            continue
        segs, info = transcribe(str(f))
        words = []
        for s in segs:
            lines.append([round(w["start"] + s.start, 2), round(w["start"] + s.end, 2), s.text.strip()])
            words += [{"word": x.word.strip(), "start": round(x.start, 2), "end": round(x.end, 2)} for x in (s.words or [])]
        (out / "words" / f"{Path(w['file']).stem}.json").write_text(json.dumps({"language": info.language, "words": words}, ensure_ascii=False),
                                                                     encoding="utf-8")
        print(f"  {w['file']}: {len(words)} words ({info.language}, whisper)")
    if lines:
        (out / "subs" / f"{vid}.json").write_text(json.dumps(lines, ensure_ascii=False), encoding="utf-8")
    return bool(lines)


def save_meta(info, dest):
    """the page facts the lookup already holds (no extra request): chapters, date, uploader (for the 'no channel name' check)"""
    keep = {k: info.get(k) for k in ("id", "title", "duration", "upload_date", "uploader", "uploader_id", "channel", "channel_id",
                                     "view_count", "language", "width", "height", "fps")}
    keep["chapters"] = [{"start_time": c.get("start_time"), "title": c.get("title")} for c in info.get("chapters") or []]
    Path(dest).write_text(json.dumps(keep, indent=1, ensure_ascii=False), encoding="utf-8")


def remux(src, dest):
    """a window keeps the whole video's duration in its header: a stream copy writes the real one (analyze.py reads it)"""
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src), "-c", "copy", "-movflags", "+faststart", str(dest)],
                       capture_output=True, text=True)
    if p.returncode == 0 and Path(dest).exists():
        Path(src).unlink(missing_ok=True)
    else:
        Path(src).replace(dest)


def add_audio(info, lane, start, dur, video):
    """the m4a audio of the same window (byte ranges of the DASH audio stream: an index request + about one range),
    muxed into the window so sound_map.py can read the sound design. Returns True when it worked."""
    import yt_fast
    fm = [f for f in info.get("formats") or [] if f.get("ext") == "m4a" and f.get("vcodec") in (None, "none")
          and f.get("protocol") in ("https", "http") and f.get("url")]
    if not fm:
        return False
    # the ORIGINAL audio track: a video with dubs lists one m4a per language; yt-dlp marks the original
    # (language_preference 10 / "original" in its note). Then the 128 kb/s one (format 140), else the last listed.
    orig = [f for f in fm if (f.get("language_preference") or 0) >= 10 or "original" in (f.get("format_note") or "").lower()]
    pool_ = orig or fm
    af = next((f for f in pool_ if str(f.get("format_id", "")).split("-")[0] == "140"), pool_[-1])
    af = dict(af, http_headers=af.get("http_headers") or info.get("http_headers"))
    idx = yt_fast._index(af, lane)
    if not idx:
        return False
    init, segs = idx
    sel = [s for s in segs if s[1] > start and s[0] < start + dur]
    if not sel:
        return False
    tmp = Path(video).with_suffix(".audio.m4a")
    tmp.write_bytes(init + yt_fast._get(af, lane, sel[0][2], sel[-1][3]))
    mux = Path(video).with_suffix(".mux.mp4")
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(video), "-ss", f"{max(0.0, start - sel[0][0]):.3f}", "-t", f"{dur:.3f}",
                        "-i", str(tmp), "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-shortest", "-movflags", "+faststart", str(mux)],
                       capture_output=True, text=True)
    tmp.unlink(missing_ok=True)
    if p.returncode or not mux.exists():
        mux.unlink(missing_ok=True)
        return False
    mux.replace(video)
    return True


def fetch(a):
    import yt_fast
    out = _out(a)
    pj = _j(out / "picks.json")
    if not pj:
        sys.exit("no picks.json: run pick first")
    picks, bench, kind = pj["picked"], list(pj.get("bench") or []), pj.get("kind", "long")
    dead = pj.setdefault("dead", {})
    wdir = out / "windows"
    for d in ("windows", "subs", "meta"):
        (out / d).mkdir(exist_ok=True)
    pool = yt_fast.LanePool(yt_fast.load_lanes(a.proxies), per_lane=1)
    log, need_words = [], []
    i = 0
    while i < len(picks):
        v, rank = picks[i], i + 1
        lane = pool.take()
        if lane is None:
            print("YouTube refused every connection: wait about an hour (finished windows are kept), or add proxies (BROLL_PROXIES)")
            break
        try:
            info = yt_fast.lookup(v["id"], lane, full=True)   # chapters, audio tracks, original-language captions
            dur = v.get("duration") or info.get("duration") or 0
            v["duration"] = dur
            lang = orig_lang(info)
            info = dict(info, language=lang or info.get("language"))
            otitle = original_title(v["id"], lane, lang, info.get("title"))
            if otitle and otitle != info.get("title"):
                info["title_served"], info["title"] = info.get("title"), otitle
            if otitle and otitle != v.get("title"):
                v["title_listed"], v["title"] = v.get("title"), otitle
            save_meta(info, out / "meta" / f"{v['id']}.json")
            if not (out / "subs" / f"{v['id']}.json").exists():
                if a.no_subs or subs_resting():
                    need_words.append((v["id"], lang))
                else:
                    try:
                        if not subtitles(info, lane, out / "subs" / f"{v['id']}.json"):
                            need_words.append((v["id"], lang))
                    except yt_fast.Blocked as e:   # the subtitle endpoint has its own limit: rest ONLY the subtitles
                        if "hourly budget" in str(e):
                            raise
                        subs_rest(str(e))
                        need_words.append((v["id"], lang))
                    except Exception as e:
                        print(f"  {v['id']}: no subtitles ({str(e)[:60]})")
                        need_words.append((v["id"], lang))
            for k, (s, l) in enumerate(windows_for(dur, len(picks), rank, kind)):
                dest = wdir / f"{v['id']}_{k}.mp4"
                if dest.exists() and dest.stat().st_size > 10000:
                    continue
                t0 = time.time()
                raw = dest.with_suffix(".part.mp4")
                got = yt_fast.window(info, lane, s, l, raw)
                remux(raw, dest)
                if a.audio and not add_audio(info, lane, got, l, dest):
                    print(f"  {dest.name}: no audio stream found (video only)")
                log.append({"id": v["id"], "k": k, "start": round(got, 2), "len": l, "file": dest.name, "height": info.get("height")})
                print(f"  {dest.name}: {got:7.1f}s +{l:.0f}s  ({time.time() - t0:.1f} s)")
        except yt_fast.Blocked as e:
            lane.rest(str(e))
            pool.give(lane)
            print(f"  blocked ({str(e)[:80]}): stopping; run fetch again in about an hour")
            break
        except Exception as e:
            msg = str(e)
            if DEAD.search(msg) and not v.get("seed"):
                dead[v["id"]] = {"why": DEAD.search(msg).group(0), "title": v.get("title"), "at": time.time()}
                nxt = next((b for b in bench if b["id"] not in dead), None)
                if nxt:
                    bench.remove(nxt)
                    picks[i] = dict(nxt, why=f"replaces {v['id']} ({dead[v['id']]['why']})")
                    print(f"  {v['id']}: {dead[v['id']]['why']} -> replaced by {nxt['id']} \"{nxt['title'][:50]}\"")
                    pool.give(lane)
                    continue
            print(f"  {v['id']}: skipped ({msg[:100]})")
        pool.give(lane)
        i += 1
    pj.update(picked=picks, bench=bench, dead=dead)
    (out / "picks.json").write_text(json.dumps(pj, indent=1, ensure_ascii=False), encoding="utf-8")
    write_windows(out, log)
    if need_words:
        if a.audio and not a.no_whisper:
            print(f"words from the windows' own audio (whisper) for {len(need_words)} video(s) without subtitles")
            for vid, lang in need_words:
                whisper_subs(out, vid, lang)
        else:
            print(f"{len(need_words)} video(s) without subtitles: fetch with --audio (whisper reads the windows), or run "
                  f"`reap_channel.py words --out {out}` later")


# ---------------------------------------------------------------- sweep: whole videos at low resolution (the inventory)
SWEEP_N, SWEEP_TOP, SWEEP_H = 10, 3, 360
SWEEP_MAX_MIN = 40               # minutes studied per video at most (a 3-hour video is spread over 40 min)
SWEEP_MIN_FREE_GB = 1.5          # the sweep never fills the disk past this


def sweep_videos(out, pj, n, top, url=None):
    """the videos the sweep studies: the `top` most watched, then the picks (best for their age), then the bench, then the
    next most watched, up to n; two parts of one series count once (the more watched / better one stays)"""
    by_views = pj.get("by_views")
    if by_views is None and (url or pj.get("url")):
        _, vids = list_channel(url or pj["url"], 120, pj.get("kind", "long"))
        durs = [v["duration"] for v in vids if v["duration"]]
        med = statistics.median(durs) if durs else None
        by_views = sorted([v for v in vids if v["id"] and not skip_reason(v, pj.get("kind", "long"), med)], key=lambda v: -v["views"])
    by_views = by_views or []
    dead = set(pj.get("dead") or {})
    chosen = []

    def add(v, why):
        if len(chosen) >= n or not v.get("id") or v["id"] in dead or any(c["id"] == v["id"] for c in chosen):
            return
        if any(same_series(c.get("title"), v.get("title")) for c in chosen):
            return
        chosen.append(dict({k: v.get(k) for k in ("id", "title", "duration", "views", "outlier")}, why=why))
    for v in by_views[:top]:
        add(v, f"top {top} most watched")
    for v in pj.get("picked") or []:
        add(v, "pick (best for its age)")
    for v in pj.get("bench") or []:
        add(v, "bench (next best for its age)")
    for v in by_views[top:]:
        add(v, "most watched")
    return chosen


def sweep_spans(dur, cover, max_min=SWEEP_MAX_MIN):
    """[(start, length)] spread over the whole video: cover 1 = the whole video (up to max_min minutes); below 1, k spans
    of equal length spread evenly from the first to the last second (a video is never studied in one place only)"""
    dur = float(dur or 0)
    if dur <= 0:
        return [(0.0, 600.0)]
    want = min(dur * min(1.0, cover), max_min * 60.0)
    if want >= dur - 1:
        return [(0.0, dur)]
    k = max(4, math.ceil(want / 150.0))
    l = want / k
    step = (dur - l) / (k - 1)
    return [(round(i * step, 1), round(l, 1)) for i in range(k)]


def _low_video(info, height):
    """the H.264 video-only DASH stream closest to `height` (never above 480p): small, decodes fast, enough to SEE every
    device; fonts and fine detail are read later on 720p+ clips (`channel clip`)"""
    fm = [f for f in info.get("formats") or [] if f.get("ext") == "mp4" and str(f.get("vcodec") or "").startswith("avc1")
          and f.get("acodec") in (None, "none") and f.get("protocol") in ("https", "http") and f.get("url") and f.get("height")]
    fm = [f for f in fm if 140 <= f["height"] <= 480] or fm
    if not fm:
        return None
    f = min(fm, key=lambda f: (abs(f["height"] - height), -(f.get("fps") or 0)))
    return dict(f, id=info.get("id"), http_headers=f.get("http_headers") or info.get("http_headers"))


def _est_mb(fmt, secs):
    tbr = fmt.get("tbr") or (8 * fmt["filesize"] / 1000 / max(1, fmt.get("_dur") or 1) if fmt.get("filesize") else 400)
    return (tbr * 1000 / 8) * secs / 1e6


def _free_gb(path):
    import shutil
    return shutil.disk_usage(str(path)).free / 1e9


def sweep(a):
    """whole videos (or `cover` of each, spread from start to end) at low resolution, + their sound: what the inventory
    looks at. Every request goes through yt_fast's pacer and budget; the first bot check / 429 stops the sweep."""
    import yt_fast
    out = _out(a)
    sdir = out / "sweep"
    for d in ("sweep", "subs", "meta"):
        (out / d).mkdir(exist_ok=True)
    old = _j(out / "sweep.json") or {}
    if a.files:                                          # files on disk: nothing to download, the sweep points at them
        vids = []
        for f in map(Path, a.files):
            if not f.exists():
                sys.exit(f"no such file: {f}")
            dur, _ = _probe(f)
            vid = re.sub(r"[^A-Za-z0-9_-]+", "_", f.stem)[:40]
            vids.append({"id": vid, "title": f.stem, "duration": round(dur, 1), "why": "file on disk",
                         "spans": [{"file": str(f.resolve()), "start": 0.0, "len": round(dur, 1)}], "height": None})
        res = {"source": "local", "videos": vids, "requests": {}, "stopped": None,
               "studied_min": round(sum(v["duration"] for v in vids) / 60, 1)}
        (out / "sweep.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"sweep: {len(vids)} file(s), {res['studied_min']} min -> {out / 'sweep.json'}")
        return
    pj = _j(out / "picks.json")
    if not pj:
        sys.exit("no picks.json: run `analyze.py channel pick URL --out DIR` first (the sweep adds the most watched videos to its picks)")
    chosen = sweep_videos(out, pj, a.sweep_n, a.top)
    plan_secs = sum(sum(l for _, l in sweep_spans(v.get("duration") or 900, a.cover)) for v in chosen)
    mb = plan_secs * (0.06 if a.height <= 360 else 0.11) + plan_secs * 0.016 * (0 if a.no_audio else 1)
    print(f"[sweep plan] {len(chosen)} videos, ~{plan_secs / 60:.0f} min at ~{a.height}p, ~{mb:.0f} MB, "
          f"~{len(chosen) * 7 + int(mb / 8) + 2 * len(chosen)} YouTube requests (API ~{len(chosen) * 7}); "
          f"disk free {_free_gb(out):.1f} GB")
    for v in chosen:
        print(f"  {v['id']}  {(v.get('views') or 0):>11,} views  {(v.get('duration') or 0) / 60:5.1f} min  {v['why']:<26} {(v.get('title') or '')[:60]}")
    if a.plan_only:
        return
    if _free_gb(out) - mb / 1000 < a.min_free_gb:
        sys.exit(f"not enough disk: ~{mb / 1000:.1f} GB needed and {a.min_free_gb} GB must stay free ({_free_gb(out):.1f} GB free). "
                 f"Lower --cover / --sweep-n, or free space.")
    t_start = time.time()
    pool = yt_fast.LanePool(yt_fast.load_lanes(a.proxies), per_lane=1)
    done = {v["id"]: v for v in old.get("videos") or []}
    stopped = None
    for v in chosen:
        have = done.get(v["id"])
        if have and all(Path(s["file"]).exists() for s in have.get("spans") or []) and have.get("spans"):
            continue
        if _free_gb(out) < a.min_free_gb:
            stopped = f"disk: under {a.min_free_gb} GB free"
            break
        lane = pool.take()
        if lane is None:
            stopped = "YouTube refused every connection (resting after a bot check): run the sweep again in about an hour"
            break
        try:
            info = yt_fast.lookup(v["id"], lane, full=True)
            dur = float(v.get("duration") or info.get("duration") or 0)
            save_meta(info, out / "meta" / f"{v['id']}.json")
            fmt = _low_video(info, a.height)
            if not fmt:
                print(f"  {v['id']}: no H.264 video-only stream: skipped")
                pool.give(lane)
                continue
            if not a.no_subs and not (out / "subs" / f"{v['id']}.json").exists() and not subs_resting():
                try:
                    subtitles(info, lane, out / "subs" / f"{v['id']}.json")
                except yt_fast.Blocked as e:
                    if "hourly budget" in str(e):
                        raise
                    subs_rest(str(e))
                except Exception as e:
                    print(f"  {v['id']}: no subtitles ({str(e)[:60]})")
            spans = []
            for k, (s, l) in enumerate(sweep_spans(dur, a.cover)):
                dest = sdir / f"{v['id']}_{k}.mp4"
                if not (dest.exists() and dest.stat().st_size > 10000):
                    t0 = time.time()
                    raw = dest.with_suffix(".part.mp4")
                    got = yt_fast.window(fmt, lane, s, l, raw)
                    remux(raw, dest)
                    if not a.no_audio and not add_audio(info, lane, got, l, dest):
                        print(f"  {dest.name}: no audio stream found (video only)")
                    s = got
                    print(f"  {dest.name}: {s:7.1f}s +{l:.0f}s  {dest.stat().st_size / 1e6:.1f} MB  ({time.time() - t0:.1f} s)")
                spans.append({"file": str(dest), "start": round(s, 2), "len": round(l, 1)})
            done[v["id"]] = dict(v, duration=dur, spans=spans, height=fmt.get("height"), fps=fmt.get("fps"))
        except yt_fast.Blocked as e:
            lane.rest(str(e))
            stopped = f"YouTube: {str(e)[:120]} - stopped at the first sign; run the sweep again in about an hour (finished videos are kept)"
            pool.give(lane)
            break
        except Exception as e:
            print(f"  {v['id']}: skipped ({str(e)[:100]})")
        pool.give(lane)
    vids = [done[v["id"]] for v in chosen if v["id"] in done] + [w for k, w in done.items() if k not in {c["id"] for c in chosen}]
    used = {ln: c for ln, c in yt_fast.log_summary(since=time.time() - t_start + 5).items()}
    prev = old.get("requests") or {}
    reqs = {ln: {k: c.get(k, 0) + (prev.get(ln) or {}).get(k, 0) for k in set(c) | set(prev.get(ln) or {})} for ln, c in used.items()}
    res = {"source": "youtube", "channel": pj.get("channel"), "eligible": pj.get("eligible"), "height": a.height, "cover": a.cover,
           "videos": vids, "requests": reqs or prev, "stopped": stopped,
           "studied_min": round(sum(s["len"] for v in vids for s in v.get("spans") or []) / 60, 1),
           "total_min": round(sum(v.get("duration") or 0 for v in vids) / 60, 1)}
    (out / "sweep.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"sweep: {len(vids)} videos, {res['studied_min']} of {res['total_min']} min studied; requests this run: "
          + (", ".join(f"{ln} {sum(c.values())} ({', '.join(f'{k} {n}' for k, n in sorted(c.items()))})" for ln, c in used.items()) or "none"))
    if stopped:
        print(f"STOPPED: {stopped}")


CLIP_LEAD = 1.0          # a clip starts this long before the moment asked for: the picture before the effect is in it


def clip_spec(spec, dur):
    """'ID@4:12' -> (ID, start, end): from 1 s before the moment, DUR long. 'ID@4:12-4:20' -> exactly those seconds"""
    m = re.fullmatch(r"([A-Za-z0-9_-]{11})[@ ](\d+(?::\d+)*(?:\.\d+)?)(?:-(\d+(?::\d+)*(?:\.\d+)?))?", spec.strip())
    if not m:
        sys.exit(f"{spec}: give VIDEO_ID@MM:SS or VIDEO_ID@MM:SS-MM:SS (or seconds), e.g. abcdefghijk@4:12")
    t = _tsec(m.group(2))
    if not m.group(3):
        start = max(0.0, t - CLIP_LEAD)
        return m.group(1), start, start + dur
    if _tsec(m.group(3)) <= t:
        sys.exit(f"{spec}: the end is not after the start")
    return m.group(1), t, _tsec(m.group(3))


def clip(a):
    """short 720-1080p clips of moments of any video of the channel (inventory items seen at low resolution): for fonts,
    texture and fine edges. hd/<id>_<start>-<end>.mp4 (seconds of the video), video only; hd/clips.json says exactly
    which second of the video each file starts at. Several at once when the connection allows it (yt_fast.AT_ONCE)."""
    import yt_fast
    out = _out(a)
    hd = out / "hd"
    hd.mkdir(exist_ok=True)
    index = _j(hd / "clips.json", {})
    todo = []
    for vid, start, end in dict.fromkeys(clip_spec(s, a.dur) for s in a.files):
        dest = hd / f"{vid}_{start:g}-{end:g}.mp4"
        if dest.exists() and dest.name in index:
            print(f"  {dest} (already there)")
        else:
            todo.append((vid, start, end, dest))
    local = [job for job in todo if (out / "full" / f"{job[0]}.mp4").exists()]
    for vid, start, end, dest in local:                  # the whole video is here: cut to the frame, at once
        whole = out / "full" / f"{vid}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{start:.3f}", "-i", str(whole), "-t", f"{end - start:.3f}", "-an",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", str(dest)], check=True)
        index[dest.name] = {"video": vid, "from": round(start, 3), "to": round(start + _probe(dest)[0], 3), "height": _height(whole)}
        print(f"  {dest}: seconds {start:.1f} to {index[dest.name]['to']:.1f}, cut from {whole}", flush=True)
    if local:
        (hd / "clips.json").write_text(json.dumps(index, indent=1), encoding="utf-8")

    def one(lane, vid, start, end, dest):
        info = dict(yt_fast.lookup(vid, lane))
        raw = dest.with_suffix(".part.mp4")
        got = yt_fast.window(info, lane, start, end - start, raw)
        remux(raw, dest)
        return {"video": vid, "from": round(got, 3), "to": round(got + _probe(dest)[0], 3), "height": info.get("height")}

    def done(job, got):
        index[job[3].name] = got
        (hd / "clips.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
        return f"{job[3]}: seconds {got['from']:.1f} to {got['to']:.1f} of the video ({got['height']}p)"
    _side_by_side(a, [job for job in todo if job not in local], one, done, lambda job: f"{job[0]}@{job[1]:g}")


def _height(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    return int(r.stdout.strip().split(",")[0] or 0) or None


def full(a):
    """the videos the sweep studies, whole and sharp (1080p): full/<id>.mp4. Fonts, textures and fine edges are read off
    these, and `clip` cuts from them, so nothing is fetched moment by moment. Start it right after `pick`, in the
    background. 1 to 3 GB: `run.py clean` deletes them when the pack is saved."""
    import yt_fast
    out = _out(a)
    fdir = out / "full"
    fdir.mkdir(exist_ok=True)
    if a.files:
        videos = [{"id": f.strip()} for f in a.files]
    else:
        pj = _j(out / "picks.json")
        if not pj:
            sys.exit("no picks.json: run `analyze.py channel pick URL --out DIR` first, or give VIDEO_IDs")
        videos = sweep_videos(out, pj, a.sweep_n, a.top)
    for part in fdir.glob("*.part.mp4"):
        part.unlink()
    todo = [(v["id"], fdir / f"{v['id']}.mp4") for v in videos if not (fdir / f"{v['id']}.mp4").exists()]
    if _free_gb(out) < a.min_free_gb + 0.3 * len(todo):
        sys.exit(f"not enough disk for {len(todo)} whole videos: {_free_gb(out):.1f} GB free")

    def one(lane, vid, dest):
        info = dict(yt_fast.lookup(vid, lane))
        raw = dest.with_suffix(".part.mp4")
        yt_fast.window(info, lane, 0.0, float(info.get("duration") or 0) or 36000.0, raw)
        remux(raw, dest)
        return dest.stat().st_size

    _side_by_side(a, todo, one, lambda job, size: f"{job[1]}: {size / 1e6:.0f} MB", lambda job: job[0])
    print(f"full: {len(list(fdir.glob('*.mp4')))} whole videos in {fdir}")


def _side_by_side(a, todo, one, done, name):
    """one(lane, *job) for every job, as many at once as the connection allows (yt_fast.AT_ONCE); done(job, result) says what
    came. Three failures in a row stop the rest: the reason is shared then. Exits when any failed; finished files stay"""
    import threading
    from concurrent.futures import ThreadPoolExecutor, as_completed
    import yt_fast
    if not todo:
        return
    at_once = min(getattr(yt_fast, "AT_ONCE", 1), len(todo))
    pool = yt_fast.LanePool(yt_fast.load_lanes(a.proxies), per_lane=at_once)
    stop, failed, in_a_row, t0 = threading.Event(), [], 0, time.time()

    def work(job):
        if stop.is_set():
            return None
        lane = pool.take()
        if lane is None:
            raise yt_fast.Blocked("YouTube is resting on every connection: try again in about an hour")
        try:
            return one(lane, *job)
        except yt_fast.Blocked as e:
            lane.rest(str(e))
            raise
        finally:
            pool.give(lane)

    with ThreadPoolExecutor(at_once) as ex:
        jobs = {ex.submit(work, job): job for job in todo}
        for n, f in enumerate(as_completed(jobs), 1):
            job = jobs[f]
            try:
                got = f.result()
                if got is not None:
                    in_a_row = 0
                    print(f"  [{n}/{len(todo)}, {time.time() - t0:.0f} s] {done(job, got)}", flush=True)
            except yt_fast.Blocked as e:
                stop.set()
                failed.append(f"{name(job)}: {str(e)[:160]}")
            except Exception as e:  # noqa: BLE001  one that fails does not cost the others
                failed.append(f"{name(job)}: {str(e)[:160]}")
                print(f"  [{n}/{len(todo)}] FAILED {failed[-1]}", flush=True)
                in_a_row += 1
                if in_a_row >= 3:
                    stop.set()
    if failed:
        sys.exit(f"{len(failed)} download(s) failed" + (", stopped there (finished ones are kept)" if stop.is_set() else "") + ":\n  " + "\n  ".join(failed))


def _tsec(s):
    """'4:12' / '1:02:03' / '252.5' -> seconds"""
    v = 0.0
    for p in str(s).split(":"):
        v = v * 60 + float(p)
    return v


def inventory(a):
    import inventory as inv
    inv.run(_out(a), every=a.inv_fps, force=a.force)


def write_windows(out, log):
    old = {}
    if (out / "windows.json").exists():
        old = {(w["id"], w["k"]): w for w in json.loads((out / "windows.json").read_text(encoding="utf-8"))}
    old.update({(w["id"], w["k"]): w for w in log})
    (out / "windows.json").write_text(json.dumps(list(old.values()), indent=1), encoding="utf-8")
    print(f"{len(old)} windows in {out / 'windows'}")


# ---------------------------------------------------------------- local files
def _probe(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:format_tags", "-of", "json", str(f)],
                       capture_output=True, text=True)
    j = json.loads(r.stdout or "{}").get("format", {})
    return float(j.get("duration") or 0), {k.lower(): v for k, v in (j.get("tags") or {}).items()}


def local(a):
    """windows from video files on disk: same plan as fetch, re-encoded to 720p (exact start times)"""
    out = _out(a)
    for d in ("windows", "meta"):
        (out / d).mkdir(exist_ok=True)
    files = [Path(f) for f in a.files]
    picks, log = [], []
    for rank, f in enumerate(files, 1):
        if not f.exists():
            sys.exit(f"no such file: {f}")
        vid = re.sub(r"[^A-Za-z0-9_-]+", "_", f.stem)[:40]
        dur, tags = _probe(f)
        side = _j(f.with_suffix(".info.json")) or _j(Path(str(f) + ".info.json")) or {}
        meta = {"id": vid, "title": side.get("title") or f.stem, "duration": dur, "source": "local",
                "uploader": side.get("uploader") or tags.get("artist") or tags.get("uploader") or tags.get("album_artist"),
                "channel": side.get("channel"),
                "chapters": [{"start_time": c.get("start_time"), "title": c.get("title")} for c in side.get("chapters") or []]}
        (out / "meta" / f"{vid}.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
        picks.append({"id": vid, "title": meta["title"], "duration": dur, "views": side.get("view_count") or 0, "source": str(f)})
        wins = [(0.0, dur)] if a.whole else windows_for(dur, len(files), rank)
        for k, (s, l) in enumerate(wins):
            dest = out / "windows" / f"{vid}_{k}.mp4"
            if not dest.exists():
                p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{s:.2f}", "-t", f"{l:.2f}", "-i", str(f), "-vf", "scale=-2:'min(720,ih)'",
                                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                                    "-movflags", "+faststart", str(dest)], capture_output=True, text=True)
                if p.returncode:
                    print(f"  {dest.name}: failed ({p.stderr[-120:]})")
                    continue
            log.append({"id": vid, "k": k, "start": round(s, 2), "len": round(l, 1), "file": dest.name, "height": 720})
            print(f"  {dest.name}: {s:7.1f}s +{l:.0f}s")
    pj = _j(out / "picks.json") or {"channel": "", "url": "", "kind": "long"}
    have = {p["id"] for p in pj.get("picked") or []}
    pj["picked"] = (pj.get("picked") or []) + [p for p in picks if p["id"] not in have]
    (out / "picks.json").write_text(json.dumps(pj, indent=1, ensure_ascii=False), encoding="utf-8")
    write_windows(out, log)


# ---------------------------------------------------------------- analyze / devices / style
def analyze(a):
    out = _out(a)
    ws = json.loads((out / "windows.json").read_text(encoding="utf-8"))
    for w in ws:
        d = out / "analysis" / Path(w["file"]).stem
        if (d / "analysis.json").exists():
            continue
        print(f"analyze {w['file']}")
        p = subprocess.run([sys.executable, str(HERE.parent / "analyze.py"), str(out / "windows" / w["file"]), "--out", str(d)],
                           capture_output=True, text=True)
        if p.returncode:
            print("  failed:", p.stderr[-300:])
    files = sorted(str(p) for p in (out / "analysis").glob("*/analysis.json"))
    if files:
        subprocess.run([sys.executable, str(HERE / "merge_analyses.py"), *files, "--out", str(out / "merged.json")],
                       capture_output=True, text=True)


def words(a):
    """subs/<id>.json + words/<window>.json from the windows' own audio, for every video that has no subtitles yet"""
    out = _out(a)
    (out / "subs").mkdir(exist_ok=True)
    for vid in dict.fromkeys(w["id"] for w in _j(out / "windows.json") or []):
        if (out / "subs" / f"{vid}.json").exists() and not a.force_words:
            continue
        whisper_subs(out, vid, (_j(out / "meta" / f"{vid}.json") or {}).get("language"), a.whisper_model)


def devices(a):
    import style_devices
    style_devices.run(_out(a))


def style(a):
    import channel_style
    channel_style.run(_out(a), a.every)


def main():
    # a video ID can start with a dash (-AbCdEfGhIj): with a space before it argparse does not take it for an option
    sys.argv[1:] = [f" {x}" if re.match(r"-[A-Za-z0-9_-]{10}@\d|-[A-Za-z0-9_][A-Za-z0-9_-]{9}$", x) else x for x in sys.argv[1:]]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["all", "pick", "plan", "fetch", "local", "analyze", "devices", "style", "words",
                                     "sweep", "inventory", "clip", "full"])
    ap.add_argument("url", nargs="?", help="the channel link (pick / all)")
    ap.add_argument("files", nargs="*", help="video files (local)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=6, help="videos to study (3-10; 6 is a good default)")
    ap.add_argument("--kind", choices=["long", "short"], default="long")
    ap.add_argument("--seed", help="a video of the channel to always include (the one the user pointed at)")
    ap.add_argument("--limit", type=int, default=120, help="latest videos listed")
    ap.add_argument("--proxies", help="file with one proxy per line (optional)")
    ap.add_argument("--whole", action="store_true", help="local: keep each file whole")
    ap.add_argument("--audio", action="store_true", help="fetch: add the window's audio too (for sound_map.py; ~2 more requests a window)")
    ap.add_argument("--every", type=float, default=1.5, help="style: seconds between sampled frames")
    ap.add_argument("--skip-analyze", action="store_true", help="all: skip analyze.py + style_devices (channel_style only)")
    ap.add_argument("--no-subs", action="store_true", help="fetch: skip YouTube's subtitles (whisper reads the windows' audio instead; needs --audio)")
    ap.add_argument("--no-whisper", action="store_true", help="fetch: no whisper fallback when subtitles are missing")
    ap.add_argument("--force-words", action="store_true", help="words: transcribe again even where subs/<id>.json exists")
    ap.add_argument("--whisper-model", default="small", help="words: faster-whisper model (default small)")
    ap.add_argument("--sweep-n", type=int, default=SWEEP_N, help=f"sweep: videos to study whole (default {SWEEP_N})")
    ap.add_argument("--top", type=int, default=SWEEP_TOP, help=f"sweep: most watched videos always included (default {SWEEP_TOP})")
    ap.add_argument("--height", type=int, default=SWEEP_H, help=f"sweep: video height (default {SWEEP_H}p; 480 at most)")
    ap.add_argument("--cover", type=float, default=1.0, help="sweep: share of each video studied, spread start to end (default 1 = whole)")
    ap.add_argument("--no-audio", action="store_true", help="sweep: no sound (the inventory then has no sound groups)")
    ap.add_argument("--plan-only", action="store_true", help="sweep: print the plan (videos, minutes, MB, requests) and stop")
    ap.add_argument("--min-free-gb", type=float, default=SWEEP_MIN_FREE_GB, help="sweep: disk space that must stay free")
    ap.add_argument("--dur", type=float, default=8.0, help="clip: length in seconds, from 1 s before the moment (default 8)")
    ap.add_argument("--inv-fps", type=float, default=10.0, help="inventory: frames a second read (default 10)")
    ap.add_argument("--force", action="store_true", help="inventory: measure every video again (labels are kept)")
    a = ap.parse_intermixed_args()         # the files may come after the options, on every Python
    if a.step in ("local", "sweep", "clip", "full"):
        a.files = ([a.url] if a.url else []) + a.files
        if not a.files and a.step not in ("sweep", "full"):
            sys.exit("give the video files" if a.step == "local" else "give VIDEO_ID@MM:SS")
    sys.stdout.reconfigure(encoding="utf-8")
    import priority                       # heavy work: keep the computer usable (children follow the level)
    priority.apply()                      # the shared level: below normal, efficiency-mode throttling off
    try:                                  # and 4 cores at most
        import os
        import psutil
        pr = psutil.Process()
        if hasattr(pr, "cpu_affinity"):
            pr.cpu_affinity(list(range(min(4, os.cpu_count() or 1))))
    except Exception:
        pass
    if a.step in ("all", "pick"):
        if not a.url:
            sys.exit("give the channel link")
        pick(a)
    if a.step == "plan":
        plan(a)
    if a.step in ("all", "fetch"):
        fetch(a)
    if a.step == "local":
        local(a)
    if a.step == "analyze" or (a.step == "all" and not a.skip_analyze):
        analyze(a)
    if a.step == "devices" or (a.step == "all" and not a.skip_analyze):
        devices(a)
    if a.step == "words":
        words(a)
    if a.step in ("all", "style"):
        style(a)
    if a.step == "sweep":
        sweep(a)
    if a.step == "clip":
        clip(a)
    if a.step == "full":
        full(a)
    if a.step == "inventory":
        inventory(a)


if __name__ == "__main__":
    main()
