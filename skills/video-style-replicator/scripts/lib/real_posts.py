#!/usr/bin/env python3
"""
Real public posts and comments about the subject, as styled cards in the channel's look. No login, no cookies.

    python source.py posts PLAN.json --out BROLL_DIR [--style card_style.json] [--only s06] [--no-yt]

For each shot with a "posts" block:
    "posts": {"x": true, "youtube_comments": true, "date": "2019-05-17", "n": 3,
              "handles": ["minecraftearth"], "video": "https://www.youtube.com/watch?v=...",
              "fallback": "a short line for a clearly generic card when nothing real is found"}

Sources (all public, no account):
  x                 posts of the subject's official X accounts (Wikidata P2002, or "handles"): their URLs come from the
                    Wayback Machine's index, the post itself (text, date, likes, media) from X's public embed endpoint.
                    The date window is the line's date (or "date"); the most liked posts in it come first.
  youtube_comments  top comments under the official video ("video", or the first official clip source.py real found
                    for the shot / topic), read with yt-dlp (a few requests, no cookies). YouTube shows only a
                    relative date ("5 years ago"): the card shows that text, never an invented exact date.
  Not reachable without an account (checked 2026-12): Reddit search and JSON (HTTP 403), Bluesky search (403),
  Instagram, TikTok and Facebook. Their posts are not used; when a line needs them, say so.

Every card keeps the real text (only trimmed with "..." when too long, never reworded), the real handle and the real
date or relative date, and the source URL goes to the manifest and CREDITS.md. Avatars: the real picture for official
accounts; private people get a neutral letter avatar (their photo is not needed to quote them). When nothing real is
found, a card marked "generic" is made from "fallback" with no name, no handle and no date: it is never attributed to
a real person, and the manifest says it is illustrative.

Writes BROLL_DIR/<shot>/posts.json and BROLL_DIR/<shot>/card_<n>.png (2x, transparent background), and adds the
cards to manifest.json as kind "post" (tier official for the subject's own accounts, real for other people).

card_style.json (all optional; match the reference's comment / post cards):
  {"bg": "#FFFFFF", "fg": "#141414", "muted": "#6B6B6B", "accent": "#97322C", "radius": 18, "width": 860,
   "font": "path/Regular.ttf", "font_bold": "path/Bold.ttf", "shadow": true, "torn": false, "scale": 2}
"""
import argparse
import hashlib
import io
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real_assets as ra  # noqa: E402
import yt_fast  # noqa: E402

FONTS = ["DejaVuSans{b}.ttf", "Arial{B}.ttf", "arial{bd}.ttf", "segoeui{b}.ttf", "LiberationSans-{R}.ttf",
         "Helvetica.ttc", "Inter-{R}.ttf", "Roboto-{R}.ttf"]
FONT_DIRS = ["C:/Windows/Fonts", "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/truetype/liberation",
             "/usr/share/fonts", "/Library/Fonts", "/System/Library/Fonts", str(Path.home() / ".fonts")]
BAD_WORDS = re.compile(r"(?i)\b(fuck\w*|shit\w*|bitch\w*|cunt|nigg\w*|fag\w*|retard\w*|porn\w*|sex\w*)\b")


def find_font(bold=False, path=None):
    """a TrueType font: the style's, else a common system sans"""
    from PIL import ImageFont
    if path and Path(path).exists():
        return path
    for d in FONT_DIRS:
        for pat in FONTS:
            name = pat.format(b="-Bold" if bold else "", B=" Bold" if bold else "", bd="bd" if bold else "",
                              R="Bold" if bold else "Regular")
            for f in [Path(d) / name] + (list(Path(d).rglob(name)) if Path(d).exists() and d.startswith("/usr") else []):
                if Path(f).exists():
                    try:
                        ImageFont.truetype(str(f), 20)
                        return str(f)
                    except OSError:
                        continue
    return None


def font(size, bold=False, style=None):
    from PIL import ImageFont
    p = find_font(bold, (style or {}).get("font_bold" if bold else "font"))
    return ImageFont.truetype(p, size) if p else ImageFont.load_default(size)


def short_num(n):
    if n is None:
        return ""
    return f"{n / 1e6:.1f}M" if n >= 1e6 else (f"{n / 1e3:.1f}K" if n >= 1e3 else str(n))


# ---------------------------------------------------------------- sources
def youtube_comments(vid, n=12, lane_pool=None):
    """top comments of a public video (yt-dlp, no cookies): [{handle, text, likes, when, timestamp}]"""
    import yt_dlp
    ln = lane_pool.take(timeout=5) if lane_pool else None
    if lane_pool and ln is None:
        return []
    try:
        if ln:
            ln.spend(4)                                    # the page + a few comment pages
        opts = {"quiet": True, "no_warnings": True, "skip_download": True, "getcomments": True,
                "extractor_args": {"youtube": {"max_comments": [str(max(40, n * 4)), "all", "0", "0"],
                                               "comment_sort": ["top"]}}}
        if ln and ln.proxy:
            opts["proxy"] = ln.proxy
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)
    except Exception as e:
        if yt_fast._blocked_text(e) and ln:
            ln.rest(str(e))
        print(f"  comments {vid}: {str(e)[:100]}")
        return []
    finally:
        if lane_pool and ln:
            lane_pool.give(ln)
    out = []
    for c in info.get("comments") or []:
        t = (c.get("text") or "").strip()
        if c.get("parent") not in (None, "root") or not (12 <= len(t) <= 170) or "\n" in t.strip():
            continue
        if re.search(r"https?://|www\.|@\w|#\w", t) or BAD_WORDS.search(t) or c.get("author_is_uploader"):
            continue
        out.append({"platform": "youtube", "handle": (c.get("author") or "").lstrip("@"), "name": None,
                    "text": t, "likes": c.get("like_count"), "when": c.get("_time_text"),
                    "timestamp": c.get("timestamp"), "url": f"https://www.youtube.com/watch?v={vid}&lc={c.get('id')}",
                    "video": f"https://www.youtube.com/watch?v={vid}", "video_title": info.get("title"),
                    "official": False})
    out.sort(key=lambda c: -(c.get("likes") or 0))
    return out[:n]


def official_video_for(manifest, sid):
    """the official YouTube video real_assets.py used for this shot, else for any shot of the plan"""
    order = [manifest.get(sid, {})] + [v for k, v in manifest.items() if k != sid and isinstance(v, dict)]
    for v in order:
        for c in v.get("candidates", []):
            if c.get("provider") == "official_yt":
                m = re.search(r"v=([\w-]{11})", c.get("page") or "")
                if m:
                    return m.group(1)
    return None


# ---------------------------------------------------------------- cards
def _rounded(size, r, fill):
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], r, fill=fill)
    return im


def _wrap(draw, text, f, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    return lines + ([cur] if cur else [])


def _avatar(post, size, style, cache):
    """the real avatar of an official account, else a neutral letter circle"""
    from PIL import Image, ImageDraw
    im = None
    if post.get("official") and post.get("avatar"):
        u = re.sub(r"_normal(\.\w+)$", r"_400x400\1", post["avatar"])
        f = cache / f"avatar_{hashlib.md5(u.encode()).hexdigest()[:8]}.img"
        if f.exists() or ra.download(u, f) is True:
            try:
                im = Image.open(f).convert("RGB").resize((size, size))
            except Exception:
                im = None
    if im is None:
        im = Image.new("RGB", (size, size), (200, 200, 200))
        d = ImageDraw.Draw(im)
        letter = (post.get("handle") or post.get("name") or "?").lstrip("@")[:1].upper() or "?"
        seed = int(hashlib.md5(letter.encode()).hexdigest()[:6], 16)
        d.rectangle([0, 0, size, size], fill=(90 + seed % 120, 90 + (seed >> 8) % 120, 90 + (seed >> 16) % 120))
        f = font(int(size * 0.5), True, style)
        d.text((size / 2, size / 2), letter, font=f, fill=(255, 255, 255), anchor="mm")
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    return out


def hexrgb(h, a=255):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3]")


def card_text(t):
    """the post's words as drawn on the card: emoji are left out (card fonts have no emoji glyphs and would draw empty
    boxes); the words themselves are never changed. posts.json keeps the full original text."""
    t = EMOJI.sub(" ", t)
    return re.sub(r"[ \t]+", " ", re.sub(r" *\n *", "\n", t)).strip()


def render_card(post, style, cache):
    """one card as an RGBA image (style.scale x the layout size)"""
    from PIL import Image, ImageDraw, ImageFilter
    st = {"bg": "#FFFFFF", "fg": "#141414", "muted": "#6B6B6B", "accent": "#97322C", "radius": 18, "width": 860,
          "shadow": True, "torn": False, "scale": 2, **(style or {})}
    k = st["scale"]
    W, pad, av = int(st["width"] * k), int(28 * k), int(64 * k)
    fb, fr, fs = font(int(30 * k), True, st), font(int(30 * k), False, st), font(int(24 * k), False, st)
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    text = card_text(post["text"])
    text = text if len(text) <= 220 else text[:217].rsplit(" ", 1)[0] + "..."
    lines = _wrap(probe, text, fr, W - 3 * pad - av)
    lh = int(40 * k)
    H = pad * 2 + int(40 * k) + len(lines) * lh + int(48 * k)
    card = Image.new("RGBA", (W + 2 * pad, H + 2 * pad), (0, 0, 0, 0))
    if st["shadow"]:                                     # blurred on a canvas with room for the blur (no cut edges)
        sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
        sh.alpha_composite(_rounded((W, H), int(st["radius"] * k), (0, 0, 0, 80)), (pad, pad + int(6 * k)))
        card.alpha_composite(sh.filter(ImageFilter.GaussianBlur(int(10 * k))))
    body = _rounded((W, H), int(st["radius"] * k), hexrgb(st["bg"]))
    if st["torn"]:                                       # a ragged bottom edge like a torn paper strip
        import random
        rnd = random.Random(post.get("text"))
        d = ImageDraw.Draw(body)
        x, pts = 0, []
        while x <= W:
            pts.append((x, H - int(rnd.uniform(2, 14) * k)))
            x += int(rnd.uniform(10, 26) * k)
        d.polygon(pts + [(W, H), (0, H)], fill=(0, 0, 0, 0))
    card.alpha_composite(body, (pad, pad))
    d = ImageDraw.Draw(card)
    x0, y0 = pad * 2, pad * 2
    card.alpha_composite(_avatar(post, av, st, cache), (x0, y0))
    tx = x0 + av + pad // 1.2
    tx = int(tx)
    if post.get("generic"):
        d.text((tx, y0), "a player", font=fb, fill=hexrgb(st["fg"]))
        meta = "illustrative"
    elif post["platform"] == "x":
        d.text((tx, y0), post.get("name") or post["handle"], font=fb, fill=hexrgb(st["fg"]))
        nx = tx + d.textlength(post.get("name") or post["handle"], font=fb) + int(10 * k)
        dt = datetime.fromisoformat(post["created_at"].replace("Z", "+00:00")) if post.get("created_at") else None
        meta = f"@{post['handle']}" + (f" · {dt.strftime('%b')} {dt.day}, {dt.year}" if dt else "")
        d.text((nx, y0 + int(4 * k)), meta, font=fs, fill=hexrgb(st["muted"]))
        meta = None
    else:
        d.text((tx, y0), "@" + post["handle"], font=fb, fill=hexrgb(st["fg"]))
        nx = tx + d.textlength("@" + post["handle"], font=fb) + int(12 * k)
        d.text((nx, y0 + int(4 * k)), post.get("when") or "", font=fs, fill=hexrgb(st["muted"]))
        meta = None
    if meta:
        d.text((tx + d.textlength("a player", font=fb) + int(12 * k), y0 + int(4 * k)), meta, font=fs,
               fill=hexrgb(st["muted"]))
    y = y0 + int(46 * k)
    for ln in lines:
        d.text((tx, y), ln, font=fr, fill=hexrgb(st["fg"]))
        y += lh
    foot = []
    if post.get("likes") is not None and not post.get("generic"):
        foot.append(f"{short_num(post['likes'])} likes")
    if post["platform"] == "x" and post.get("replies") is not None:
        foot.append(f"{short_num(post['replies'])} replies")
    if post["platform"] == "youtube":
        foot.append("Reply")
    d.text((tx, y + int(6 * k)), "   ·   ".join(foot), font=fs, fill=hexrgb(st["muted"]))
    return card


# ---------------------------------------------------------------- per shot
def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--out", required=True)
    ap.add_argument("--style", help="card_style.json")
    ap.add_argument("--only")
    ap.add_argument("--no-yt", action="store_true")
    a = ap.parse_args()
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    shots = plan.get("shots", plan) if isinstance(plan, dict) else plan
    topic = plan.get("topic", {}) if isinstance(plan, dict) else {}
    style = json.loads(Path(a.style).read_text(encoding="utf-8")) if a.style else {}
    out = Path(a.out)
    mpath = out / "manifest.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {}
    ents = ra.Entities(out / "_real" / "entities.json")
    ra.X_CACHE["dir"] = out / "_real"
    pool = None if a.no_yt else yt_fast.LanePool(yt_fast.load_lanes(), per_lane=1)
    excl = {x.lower().lstrip("@") for x in topic.get("exclude_channels") or []}
    only = set(a.only.split(",")) if a.only else None
    cache = out / "_real" / "posts"
    cache.mkdir(parents=True, exist_ok=True)
    comments_memo = {}
    for s in shots:
        sid, pc = str(s.get("id")), s.get("posts")
        if not pc or (only and sid not in only):
            continue
        n = int(pc.get("n") or 3)
        names = ra.shot_entities(s, topic.get("entities") or [])
        profs = [p for p in (ents.get(x) for x in names) if p.get("qid")]
        window = ra.date_window(dict(s, real={"date": pc["date"]}) if pc.get("date") else s)
        posts, notes = [], []
        if pc.get("x"):
            handles = list(pc.get("handles") or []) or [h for p in profs for h in (p.get("x") or [])] + \
                [h for p in profs for r in p.get("related", []) if r["role"] in ("developer", "publisher") for h in r.get("x", [])[:1]]
            for h in [h for h in dict.fromkeys(handles) if h.lower() not in excl][:3]:
                got = [p for p in ra.x_posts_near(h, window, n=n + 3) if not p.get("is_reply")][:n]
                for p in got:
                    p["official"] = True
                posts += got
                if len(posts) >= n:
                    break
            if not posts:
                notes.append("no official X post found in the date window (Wayback index + public embed)")
        if pc.get("youtube_comments"):
            vid = re.search(r"([\w-]{11})$", pc.get("video") or "") and re.search(r"([\w-]{11})$", pc["video"]).group(1) \
                or official_video_for(manifest, sid)
            if not vid:
                notes.append("no official video known for comments (run real_assets.py first, or give posts.video)")
            elif pool is None:
                notes.append("YouTube off (--no-yt)")
            else:
                if vid not in comments_memo:
                    comments_memo[vid] = youtube_comments(vid, n=12, lane_pool=pool)
                cm = comments_memo[vid][: max(n, 3)]
                posts += cm
                if not cm:
                    notes.append(f"no usable public comment under {vid}")
        if not posts:
            fb = pc.get("fallback") or s.get("line")
            posts = [{"platform": "generic", "generic": True, "text": fb, "handle": None}]
            notes.append("nothing real found without an account: one clearly generic card (no name, no handle)")
        entries = []
        (out / sid).mkdir(parents=True, exist_ok=True)
        for i, p in enumerate(posts[: n + 3]):
            img = render_card(p, style, cache)
            f = out / sid / f"card_{p['platform']}_{i + 1}.png"
            img.save(f)
            who = "generic (illustrative, not a real person)" if p.get("generic") else (
                f"{p.get('name') or ''} (@{p['handle']})".strip() if p["platform"] == "x" else f"@{p['handle']}")
            when = p.get("created_at", "")[:10] if p["platform"] == "x" else (p.get("when") or "")
            entries.append({"provider": "x_post" if p["platform"] == "x" else ("yt_comment" if p["platform"] == "youtube" else "generic_card"),
                            "tier": "official" if p.get("official") else ("generic" if p.get("generic") else "real"),
                            "kind": "post", "file": f"{sid}/{f.name}", "page": p.get("url"),
                            "title": (p.get("text") or "")[:90], "author": who, "date": when,
                            "licence": ("quoted public post, text unchanged; credit the author and link it" if not p.get("generic")
                                        else "own text, illustrative card"),
                            "use": "editorial" if not p.get("generic") else "own", "width": img.width, "height": img.height,
                            "post": {k: p.get(k) for k in ("platform", "handle", "name", "text", "created_at", "when",
                                                           "likes", "replies", "url", "video", "video_title", "official")}})
        (out / sid / "posts.json").write_text(json.dumps({"posts": posts, "notes": notes}, indent=1, ensure_ascii=False),
                                              encoding="utf-8")
        def upd(prev):
            m = {"line": s.get("line"), "queries": [], "candidates": [], "rejected": [], **prev}
            m["candidates"] = [c for c in m.get("candidates", []) if c.get("kind") != "post"] + entries
            m["posts_notes"] = notes
            return m
        import manifest_io  # noqa: E402  (scripts/lib)
        fresh = manifest_io.update(mpath, sid, upd)            # re-read + locked: other runs write this file too
        manifest.clear()
        manifest.update(fresh)
        print(f"  {sid}: {len(entries)} cards ({', '.join(sorted({e['provider'] for e in entries}))})"
              + (f"  notes: {'; '.join(notes)}" if notes else ""))


if __name__ == "__main__":
    sys.exit(main())
