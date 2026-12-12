"""Library-first sourcing (pass 2): a few searches by TOPIC, rank the answers on what the search already returns
(title, channel, duration, views, badges + a SigLIP score of the search thumbnails), look each chosen video up ONCE and
download it whole (or one long part) at 1080p in large byte ranges. Every shot is then cut locally from this library
(library_cut.py) - no YouTube request per shot.

usage: python library.py build/library_topics.json --out library [--dry-run]
topics file: {"topics": [{"id": "trailers", "q": "Minecraft Earth trailer", "cc": false, "official": true,
  "channels": ["Minecraft"], "pick": ["<video id>"], "tags": ["mce"], "subject": "what the thumbnail should show",
  "n": 2, "span": 600}, {"id": "s_servers", "q": "data center server room 4k footage", "tags": ["stock"],
  "subject": "rows of servers", "n": 1}, {"id": "have", "tags": ["mce"], "official": true,
  "have": {"<id>": "<path relative to --out>"}}],
  "exclude_channels": ["<the cloned channel's name>"]}   (stock videos: first 240 s, official: 600 s, unless "span")
Requests are logged by yt_fast (BROLL_YT_LOG); thumbnails (i.ytimg.com, not the YouTube API) are logged here as "thumb".
"""
import argparse, io, json, re, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fastscan  # noqa: E402  (puts the scripts folder on the path)
import yt_fast  # noqa: E402
import requests  # noqa: E402

yt_fast.CHUNK = 48 << 20            # large byte ranges: one media request per 48 MB instead of per 8 MB


def budgeted(fn, *args, **kw):
    """run one YouTube step; when the hourly budget is used up, wait until it frees (never raise the budget).
    A real block (bot check) is raised to the caller."""
    while True:
        try:
            return fn(*args, **kw)
        except yt_fast.Blocked as e:
            m = re.search(r"budget.*free again in (\d+) min", str(e))
            if not m:
                raise
            w = int(m.group(1)) * 60
            print(f"  budget: waiting {w // 60} min ({time.strftime('%H:%M')})", flush=True)
            time.sleep(w)


def thumb_scores(hits, text, lane):
    """SigLIP: does the search thumbnail show the topic? (one small image request each, to the image CDN)"""
    from PIL import Image
    ims, keep = [], []
    for h in hits:
        u = h.get("thumbnail")
        if not u:
            continue
        try:
            r = requests.get(u.split("?")[0], timeout=15)
            yt_fast._log(lane, "thumb", r.status_code)
            ims.append(Image.open(io.BytesIO(r.content)).convert("RGB"))
            keep.append(h)
        except Exception:
            continue
    if not ims:
        return {}
    pr = fastscan.subject_check.score_images(ims, [f"a photo of {text}", "a thumbnail with big text and a face"])
    return {h["id"]: (float(pr[i, 0]), float(pr[i, 1])) for i, h in enumerate(keep)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("topics")
    ap.add_argument("--out", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    T = json.loads(Path(a.topics).read_text(encoding="utf-8"))
    excluded = [str(c).lower().lstrip("@") for c in T.get("exclude_channels", []) if c]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    lib_path = out / "library.json"
    lib = json.loads(lib_path.read_text(encoding="utf-8")) if lib_path.exists() else {}
    lane = yt_fast.load_lanes()[0]
    chosen = []
    for tp in T["topics"]:
        if tp.get("have"):                                  # already on disk from pass 1: no request
            for vid, f in tp["have"].items():
                lib.setdefault(vid, {"file": f, "topic": tp["id"], "tags": tp["tags"], "title": tp.get("title", {}).get(vid, ""),
                                     "channel": tp.get("channel", ""), "official": tp.get("official", False),
                                     "page": tp.get("pages", {}).get(vid) or f"https://www.youtube.com/watch?v={vid}"})
            continue
        if sum(1 for v in lib.values() if v.get("topic") == tp["id"]) >= tp.get("n", 1):
            continue                                          # this topic is already in the library (a rerun)
        try:
            raw = budgeted(yt_fast.search_raw, tp["q"], lane, cc=tp.get("cc", True))     # one request, cached 14 days
            hits = [dict(h, good=len(yt_fast.GOOD.findall(h.get("title") or "")) + (1 if "4K" in (h.get("badges") or []) else 0))
                    for h in raw if not h.get("shorts") and not h.get("live")
                    and tp.get("min_dur", 20) <= (h.get("duration") or 0) <= tp.get("max_dur", 3600)
                    and not yt_fast.BAD.search(h.get("title") or "")]
            if tp.get("pick"):
                hits = [h for h in raw if h["id"] in tp["pick"]]
        except yt_fast.Blocked as e:
            print("BLOCKED on search:", e)
            if not re.search(r"budget", str(e)):
                lane.rest(str(e))
            break
        if tp.get("channels") and not tp.get("pick"):
            allow = [c.lower() for c in tp["channels"]]
            hits = [h for h in hits if (h.get("channel") or "").lower() in allow]
        hits = [h for h in hits if h["id"] not in lib
                and not any(x in (h.get("channel") or "").lower() for x in excluded)]   # never the cloned channel
        ts = thumb_scores(hits[:8], tp["subject"], lane) if hits else {}
        def rank(h):
            sub, face = ts.get(h["id"], (0.0, 0.0))
            d = h.get("duration") or 0
            s = 3 * sub - 1.5 * face + 0.4 * h.get("good", 0) + 0.15 * min(6, len(str(h.get("views") or 0)) - 3)
            if not tp.get("official"):
                s += 0.5 if 120 <= d <= 1500 else -0.5
            return s
        hits.sort(key=lambda h: -rank(h))
        for h in hits[: tp.get("n", 1)]:
            chosen.append((tp, h))
            print(f"{tp['id']}: {h['title'][:70]} | {h.get('channel')} | {h.get('duration')} s | thumb {ts.get(h['id'], (0, 0))[0]:.3f}")
    if a.dry_run:
        return
    for tp, h in chosen:
        vid = h["id"]
        dest = out / f"{vid}.mp4"
        try:
            info = budgeted(yt_fast.lookup, vid, lane)                            # the one lookup (2 API requests)
            dur = info.get("duration") or h.get("duration") or 600
            span = tp.get("span", 600 if tp.get("official") else 240)   # stock: 4 min of a long video is plenty
            st = 0.0 if dur <= span + 30 else min(30.0, dur * 0.05)
            if not dest.exists():
                budgeted(yt_fast.window, info, lane, st, min(dur, span), dest)
            lib[vid] = {"file": dest.name, "topic": tp["id"], "tags": tp["tags"], "title": h["title"], "channel": h.get("channel"),
                        "channel_id": h.get("channel_id"), "duration": dur, "offset": st, "official": tp.get("official", False),
                        "cc": tp.get("cc", True), "page": f"https://www.youtube.com/watch?v={vid}",
                        "width": info.get("width"), "height": info.get("height"), "views": h.get("views")}
            print(f"  got {vid} {info.get('width')}x{info.get('height')} {min(dur, span):.0f} s")
        except yt_fast.Blocked as e:
            print("BLOCKED:", e)
            if not re.search(r"budget", str(e)):
                lane.rest(str(e))                               # bot check: this connection rests, no workaround
            break
        except Exception as e:
            print(f"  {vid} failed: {str(e)[:120]}")
        lib_path.write_text(json.dumps(lib, indent=1, ensure_ascii=False), encoding="utf-8")
    lib_path.write_text(json.dumps(lib, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"library: {len(lib)} videos -> {lib_path}")


if __name__ == "__main__":
    main()
