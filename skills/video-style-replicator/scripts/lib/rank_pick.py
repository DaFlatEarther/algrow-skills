#!/usr/bin/env python3
"""
Rank the candidates of every shot, pick one with its reasons and a fallback chain, draw a review sheet per line,
and write the credits. Works on the manifest that source.py real, source.py posts and source.py stock fill.

    python source.py vision BROLL_DIR --plan PLAN.json
        -> BROLL_DIR/_vision/<shot>.jpg: the line on top, every candidate as 3 frames (start, middle, end) with a
           letter. LOOK at each one (Read the jpg) and write BROLL_DIR/_vision/verdicts.json:
           {"s05": {"A": ["match", "castle built on a table in AR, from the trailer"], "B": ["reject", "a logo card"]}}
           verdict = match (shows what the words say) | weak (related, not the line) | reject (wrong, unusable).
           A template with every letter is written next to it (verdicts.template.json).
    python source.py pick BROLL_DIR --plan PLAN.json [--before before.json] [--sheets DIR] [--credits CREDITS.md]
        -> BROLL_DIR/picks.json (pick, score, reasons, fallback chain, cards), one sheet per line
           (<sheets>/<shot>.jpg, 1920 px wide), the shot mix of the picks against plan["mix"], and the sourcing
           block of CREDITS.md (between <!-- sourcing:start --> and <!-- sourcing:end -->; the rest of the file is kept).

Scoring (higher is better; every term is written into the reasons):
  tier          official +4 (rights holder: trailer, store page, official post, logo) | real +3 (wiki, Commons,
                archives: the real subject) | generic +0 (stock)
  vision        match +4 | weak +1 | reject: out | not looked at: -1 (do the vision pass)
  quality       short side >= 1080 +2, >= 720 +1, smaller -2 (screens and logos on the long side); real motion +1,
                a still inside a video -3; soft -1; dark -1
  fit           the shot's "role" (footage | game | graphics | cards) wants this kind +1; a good moment (SigLIP on
                the line's subject) up to +2
  doubts        maybe_watermark -1.5, caption -1, maybe_render -1, talking head -1 (unless official / event), scene text -0.3
  card first    when the best picture's vision verdict is not "match" and the line has a real post card (official
                or real tier), the card leads and the picture follows in the fallback chain
  variety       the same source as the previous shot's pick -1.5; the very same picture or clip already picked
                for an earlier line -3 (one trailer or store page can serve many lines, one asset only once)
Posts (kind "post") are not backgrounds: the best ones are listed as the shot's cards (official first, then likes).
Fallback chain: the next candidates in score order, then "graphic device from the style".
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sources  # noqa: E402  (the original video of a clip)

VIDEO = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ROLE_KINDS = {"footage": {"video"}, "game": {"video", "screen"}, "graphics": {"logo", "screen", "photo"},
              "cards": {"post"}}


def font(size, bold=False):
    from real_posts import font as f
    return f(size, bold)


def frames(path, n=3, width=480):
    """n frames (PIL RGB) spread over a clip, or the picture itself (on a neutral grey when transparent)"""
    from PIL import Image
    p = Path(path)
    if p.suffix.lower() not in VIDEO:
        try:
            im = Image.open(p)
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                bg = Image.new("RGBA", im.size, (110, 110, 110, 255))
                bg.alpha_composite(im)
                im = bg
            return [im.convert("RGB")]
        except Exception:
            return []
    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                        capture_output=True, text=True)
    try:
        dur = float(pr.stdout.strip())
    except ValueError:
        return []
    out = []
    for k in range(n):
        t = dur * (k + 0.5) / n
        q = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(p), "-frames:v", "1", "-vf",
                            f"scale={width}:-2", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True)
        try:
            import io
            out.append(Image.open(io.BytesIO(q.stdout)).convert("RGB"))
        except Exception:
            pass
    return out


def fit(im, w, h, bg=(24, 24, 24)):
    from PIL import Image
    c = Image.new("RGB", (w, h), bg)
    if im is None:
        return c
    sc = min(w / im.width, h / im.height)
    r = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))))
    c.paste(r, ((w - r.width) // 2, (h - r.height) // 2))
    return c


def wrap(draw, text, f, width, max_lines=3):
    lines, cur = [], ""
    for w in str(text).split():
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= width:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    lines = [ln for ln in lines if ln]
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][: max(0, len(lines[-1]) - 3)] + "..."
    return lines


def load(broll):
    root = Path(broll)
    man = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    return root, man


def plan_shots(path):
    if not path:
        return {}
    p = json.loads(Path(path).read_text(encoding="utf-8"))
    shots = p.get("shots", p) if isinstance(p, dict) else p
    return {str(s["id"]): s for s in shots}, (p.get("mix") if isinstance(p, dict) else None)


def lettered(cands):
    return {LETTERS[i]: c for i, c in enumerate(c for c in cands if c.get("kind") != "post")}


# ---------------------------------------------------------------- vision strips
def cmd_vision(a):
    from PIL import Image, ImageDraw
    root, man = load(a.broll)
    shots, _ = plan_shots(a.plan) if a.plan else ({}, None)
    vd = root / "_vision"
    vd.mkdir(exist_ok=True)
    tmpl = {}
    for sid, v in man.items():
        if not isinstance(v, dict) or "candidates" not in v:
            continue
        cands = lettered(v["candidates"])
        if not cands:
            continue
        shot = shots.get(sid, {})
        W, th = 1920, 300
        H = 120 + len(cands) * (th // 1 + 50)
        im = Image.new("RGB", (W, H), (18, 18, 20))
        d = ImageDraw.Draw(im)
        f1, f2, f3 = font(34, True), font(24), font(22)
        d.text((24, 16), f"{sid}  \"{v.get('line') or shot.get('line')}\"", font=f1, fill=(255, 255, 255))
        d.text((24, 66), f"must show: {shot.get('subject') or v.get('subject') or '-'}", font=f2, fill=(255, 210, 120))
        y = 120
        for L, c in cands.items():
            fr = frames(root / c["file"], 3, 534)
            for k in range(3):
                im.paste(fit(fr[k] if k < len(fr) else (fr[0] if fr else None), 533, th), (90 + k * 545, y))
            d.text((24, y + th // 2 - 30), L, font=font(60, True), fill=(255, 255, 255))
            d.text((90, y + th + 8), f"{c['file']}  |  {c.get('provider')} / {c.get('tier', 'generic')} / {c.get('kind')}"
                   f"  |  {str(c.get('title') or '')[:90]}", font=f3, fill=(170, 200, 255))
            y += th + 50
        im.save(vd / f"{sid}.jpg", quality=88)
        tmpl[sid] = {L: ["", ""] for L in cands}
        print(vd / f"{sid}.jpg")
    (vd / "verdicts.template.json").write_text(json.dumps(tmpl, indent=1), encoding="utf-8")
    print(f"look at every strip, then write {vd / 'verdicts.json'} (same shape as verdicts.template.json)")


# ---------------------------------------------------------------- scoring
def score(c, shot, verdict, prev_source, used_assets=()):
    s, why = 0.0, []
    tier, kind = c.get("tier") or "generic", c.get("kind") or "video"
    t = {"official": 4, "real": 3}.get(tier, 0)
    s += t
    why.append(f"{tier} source +{t}" if t else "generic stock +0")
    if verdict:
        v, reason = verdict
        dv = {"match": 4, "weak": 1}.get(v)
        if v == "reject":
            return None, [f"vision: reject ({reason})"]
        s += dv or 0
        why.append(f"vision {v} +{dv}" + (f" ({reason})" if reason else ""))
    else:
        s -= 1
        why.append("not vision-checked -1")
    met = c.get("metrics") or {}
    w, h = c.get("width") or 0, c.get("height") or 0
    if kind in ("video", "photo"):
        sh = min(w, h)
        q = 2 if sh >= 1080 else (1 if sh >= 720 else -2)
        why.append(f"{w}x{h} {q:+d}")
    elif kind == "screen":
        q = 1.5 if max(w, h) >= 1920 else (0.5 if max(w, h) >= 1200 else -1)
        why.append(f"screen {w}x{h} {q:+g}")
    elif kind == "logo":
        q = 1 if max(w, h) >= 1000 else (0 if max(w, h) >= 500 else -0.5)
        why.append(f"logo {w}x{h} {q:+g}")
    else:
        q = 0
    s += q
    if kind == "video":
        mv = met.get("moving")
        if mv is not None:
            if mv < 0.01:
                s -= 3
                why.append("still picture in a video -3")
            else:
                s += 1
                why.append("real motion +1")
    if met.get("sharp") is not None and met["sharp"] < 60 and kind in ("video", "photo"):
        s -= 1
        why.append("soft -1")
    if met.get("luma") is not None and met["luma"] < 55 and kind != "logo":
        s -= 1
        why.append("dark -1")
    role = shot.get("role")
    if role and kind in ROLE_KINDS.get(role, set()):
        s += 1
        why.append(f"fits role '{role}' +1")
    if c.get("moment_score") is not None:
        b = min(2.0, float(c["moment_score"]) * 10)
        s += b
        why.append(f"moment match {b:+.1f}")
    soft = set(c.get("soft_flags") or [])
    for f_, pen in (("maybe_watermark", 1.5), ("caption", 1), ("maybe_caption", 0.5), ("maybe_render", 1),
                    ("scene_text", 0.3)):
        if f_ in soft and not (f_ == "scene_text" and tier == "official"):
            s -= pen
            why.append(f"{f_} -{pen}")
    if "talking_head" in soft and tier not in ("official",) and not shot.get("people_ok"):
        s -= 1
        why.append("talking head -1")
    src = source_key(c)
    if prev_source and src == prev_source:
        s -= 1.5
        why.append("same source as the previous shot -1.5")
    if asset_key(c) in used_assets:
        s -= 3
        why.append("same asset already picked for an earlier line -3")
    return round(s, 2), why


def asset_key(c):
    """one picture or clip: copies of it under different lines share the provider's page / url. The stock run names
    its files <provider>_<n>.mp4 in every line's folder, so the file name alone made every 'mixkit_1.mp4' the
    "same asset" as the first one picked (-3 on the best clip of most later lines; real-test 2026-12-13)."""
    key = c.get("page") or c.get("url") or c.get("source_id")
    return f"{c.get('provider')}:{key}" if key else f"{c.get('provider')}:{Path(c.get('file') or '').name}"


def source_key(c):
    """the original video (sources.py: YouTube id, page without time parameters, or the file's stem)"""
    return sources.source_id(c)


def mix_role(c, shot):
    kind = c.get("kind")
    if shot.get("role") and kind in ROLE_KINDS.get(shot["role"], set()):
        return shot["role"]
    return {"video": "footage", "screen": "game", "post": "cards"}.get(kind, "graphics")


# ---------------------------------------------------------------- sheets
def sheet(root, sid, shot, entry, ranked, rejected, cards, before, out_path):
    from PIL import Image, ImageDraw
    W = 1920
    f_t, f_b, f_s, f_x = font(36, True), font(26, True), font(24), font(21)
    rows = ranked[:6]
    H = 110 + 600 + 70 + len(rows) * 205 + (330 if cards else 0) + 40 + 34 * min(4, len(rejected)) + 60
    im = Image.new("RGB", (W, H), (16, 16, 18))
    d = ImageDraw.Draw(im)
    d.text((28, 20), sid, font=f_t, fill=(255, 196, 64))
    ln = wrap(d, f"\"{shot.get('line') or entry.get('line')}\"", f_t, W - 180, 2)
    for i, t in enumerate(ln):
        d.text((150, 20 + i * 44), t, font=f_t, fill=(255, 255, 255))
    y = 110
    # before / after
    pw, ph = 930, 523
    bimg = None
    if before.get("image") and Path(before["image"]).exists():
        bimg = Image.open(before["image"]).convert("RGB")
    im.paste(fit(bimg, pw, ph), (20, y + 36))
    d.text((20, y), "BEFORE (current sample)", font=f_b, fill=(200, 200, 200))
    d.text((20, y + 36 + ph + 6), str(before.get("label") or "")[:80], font=f_s, fill=(190, 190, 190))
    pick = ranked[0] if ranked else None
    d.text((970, y), "AFTER (new pick)", font=f_b, fill=(120, 230, 140))
    if pick:
        c, sc, why = pick
        fr = frames(root / c["file"], 3, 960)
        im.paste(fit(fr[len(fr) // 2] if fr else None, pw, ph), (970, y + 36))
        d.text((970, y + 36 + ph + 6), f"{c.get('provider')} / {c.get('tier', 'generic')} / {c.get('kind')}  -  score {sc}",
               font=f_s, fill=(120, 230, 140))
    else:
        d.text((990, y + 260), "no usable candidate: graphic device from the style", font=f_b, fill=(255, 120, 120))
    y += 36 + ph + 40
    if pick:
        for i, t in enumerate(wrap(d, "Why: " + "; ".join(pick[2]), f_x, W - 40, 2)):
            d.text((20, y + i * 26), t, font=f_x, fill=(230, 230, 230))
    y += 70
    # ranked candidates
    for k, (c, sc, why) in enumerate(rows):
        fr = frames(root / c["file"], 3, 400)
        for j in range(3):
            im.paste(fit(fr[j] if j < len(fr) else (fr[0] if fr else None), 300, 169), (20 + j * 306, y))
        x = 20 + 3 * 306 + 14
        col = (120, 230, 140) if k == 0 else (235, 235, 235)
        d.text((x, y), f"#{k + 1}  {sc:+.1f}   {c.get('provider')} / {c.get('tier', 'generic')} / {c.get('kind')}"
               f"   {c.get('width')}x{c.get('height')}", font=f_b, fill=col)
        d.text((x, y + 36), str(c.get("title") or c.get("file"))[:78], font=f_s, fill=(200, 200, 200))
        for i, t in enumerate(wrap(d, "; ".join(why), f_x, W - x - 20, 3)):
            d.text((x, y + 70 + i * 26), t, font=f_x, fill=(170, 170, 170))
        d.text((x, y + 152), str(c.get("licence") or "")[:95], font=f_x, fill=(140, 170, 220))
        y += 205
    if cards:
        d.text((20, y), "Real posts / comments as cards (real text, handle, date; credited)", font=f_b, fill=(255, 196, 64))
        x = 20
        for c in cards[:4]:
            try:
                ci = Image.open(root / c["file"]).convert("RGBA")
                bg = Image.new("RGBA", ci.size, (70, 70, 74, 255))
                bg.alpha_composite(ci)
                t = fit(bg.convert("RGB"), 460, 260, (16, 16, 18))
                im.paste(t, (x, y + 40))
                d.text((x, y + 304), f"{c.get('author')}  {c.get('date')}"[:46], font=f_x, fill=(200, 200, 200))
            except Exception:
                pass
            x += 470
        y += 330
    chain = [f"#{k + 2} {c.get('provider')}:{Path(c['file']).name}" for k, (c, _, _) in enumerate(ranked[1:4])]
    d.text((20, y), "Fallback chain: " + "  ->  ".join(chain + ["graphic device from the style"]), font=f_x,
           fill=(220, 220, 220))
    y += 34
    for r in rejected[:4]:
        d.text((20, y), f"rejected: {r.get('provider')} {Path(str(r.get('file'))).name}: {', '.join(r.get('flags') or [])}"[:150],
               font=f_x, fill=(255, 120, 120))
        y += 34
    im = im.crop((0, 0, W, min(H, y + 20)))
    im.save(out_path, quality=90)


# ---------------------------------------------------------------- credits
def _clean_author(a):
    """Commons "Artist" fields come as HTML text: Wikidata ids (Q352438), the same name twice ("Unknown artistUnknown
    artist"), line breaks"""
    a = re.sub(r"\bQ\d{3,}\b", " ", str(a or ""))
    a = re.sub(r"\s+", " ", a).strip(" ,;")
    n = len(a)
    if n and n % 2 == 0 and a[:n // 2] == a[n // 2:]:
        a = a[:n // 2]
    return a or "unknown"


def _title_of(c):
    """the source's own name: a stock file saved as commons_1.jpg is named after its page (File:...)"""
    t = c.get("title")
    if not t and c.get("page") and "File:" in str(c.get("page")):
        from urllib.parse import unquote
        t = unquote(str(c["page"]).split("File:", 1)[1]).replace("_", " ")
    return t or Path(c["file"]).name


def credits_block(picks):
    lines = ["<!-- sourcing:start -->", "## Footage, images and posts (written by rank_pick.py)", ""]
    for sid, p in picks.items():
        c = p.get("pick")
        if c:
            seg = f" (from {c['segment_from']} s)" if c.get("segment_from") is not None else ""
            lic = re.sub(r"[;\s]+$", "", str(c.get("licence") or "")) or "licence: see page"
            lines.append(f"- {sid}: \"{_title_of(c)}\" by {_clean_author(c.get('author'))}, "
                         f"{c.get('page') or c.get('url')}{seg}. {lic}")
        for k in p.get("cards", []):
            lines.append(f"- {sid} card: {k.get('author')}, {k.get('date') or ''}, {k.get('page') or ''}. {k.get('licence')}")
    lines += ["", "Editorial-use items are short excerpts of the rights holders' own material, used for commentary and "
              "credited here; logos are shown unaltered. Nothing is burnt into the picture as a credit.",
              "<!-- sourcing:end -->"]
    return "\n".join(lines)


def write_credits(path, picks):
    p = Path(path)
    block = credits_block(picks)
    old = p.read_text(encoding="utf-8") if p.exists() else "# Credits\n"
    if "<!-- sourcing:start -->" in old:
        new = re.sub(r"<!-- sourcing:start -->.*?<!-- sourcing:end -->", lambda m: block, old, flags=re.S)
    else:
        new = old.rstrip() + "\n\n" + block + "\n"
    p.write_text(new, encoding="utf-8")


# ---------------------------------------------------------------- pick
def cmd_pick(a):
    root, man = load(a.broll)
    shots, mix = plan_shots(a.plan) if a.plan else ({}, None)
    vpath = root / "_vision" / "verdicts.json"
    verdicts = json.loads(vpath.read_text(encoding="utf-8")) if vpath.exists() else {}
    before = json.loads(Path(a.before).read_text(encoding="utf-8")) if a.before else {}
    sheets = Path(a.sheets) if a.sheets else root / "_sheets"
    sheets.mkdir(parents=True, exist_ok=True)
    order = list(shots) or list(man)
    picks, prev, roles, used_assets = {}, None, {}, set()
    for sid in order:
        v = man.get(sid)
        shot = shots.get(sid, {})
        if not isinstance(v, dict):
            continue
        letters = lettered(v.get("candidates", []))
        vd = verdicts.get(sid, {})
        ranked, out_ = [], []
        for L, c in letters.items():
            ver = vd.get(L) if vd.get(L) and vd[L][0] else None
            sc, why = score(c, shot, ver, prev, used_assets)
            if sc is None:
                out_.append({"file": c["file"], "provider": c.get("provider"), "flags": why})
            else:
                ranked.append((c, sc, why))
        ranked.sort(key=lambda r: -r[1])
        posts = [c for c in v.get("candidates", []) if c.get("kind") == "post"]
        posts.sort(key=lambda c: ({"official": 0, "real": 1}.get(c.get("tier"), 2), -((c.get("post") or {}).get("likes") or 0)))
        n_cards = int((shot.get("posts") or {}).get("n") or 3)
        cards = posts[:n_cards]
        pick = ranked[0][0] if ranked else None
        reasons = ranked[0][2] if ranked else ["no usable candidate"]
        top_ver = (vd.get(next((L for L, c in letters.items() if c is pick), ""), [""])[0]) if pick else ""
        if cards and cards[0].get("tier") in ("official", "real") and (not pick or top_ver != "match"):
            # a real post on screen says more than a picture that only half fits the line
            ranked.insert(0, (cards[0], (ranked[0][1] if ranked else 0) + 0.01,
                              ["real post card leads: the best picture is only '" + (top_ver or "none") + "'"]))
            pick, reasons = cards[0], ranked[0][2]
        picks[sid] = {"line": v.get("line") or shot.get("line"), "pick": pick, "score": ranked[0][1] if ranked else None,
                      "reasons": reasons,
                      "fallback": [{"file": c["file"], "score": s_, "provider": c.get("provider"),
                                    "source_id": sources.source_id(c), "segment_from": c.get("segment_from"),
                                    "kind": c.get("kind"), "page": c.get("page")} for c, s_, _ in ranked[1:4]]
                      + [{"file": None, "provider": "graphic device from the style"}],
                      "cards": cards, "rejected_by_vision": out_, "posts_notes": v.get("posts_notes")}
        if pick:
            sources.tag([pick])
            prev = source_key(pick)
            used_assets.add(asset_key(pick))
            r = mix_role(pick, shot)
            roles[r] = roles.get(r, 0) + 1
        sheet(root, sid, shot, v, ranked, out_ + (v.get("rejected") or []), cards,
              before.get(sid, {"label": shot.get("before")}), sheets / f"{sid}.jpg")
        tier = pick.get("tier", "generic") if pick else "-"
        print(f"  {sid}: {pick['provider'] + ' ' + Path(pick['file']).name if pick else 'graphic'}  [{tier}]"
              f"  {picks[sid]['score']}" + (f"  + {len(cards)} cards" if cards else ""))
    (root / "picks.json").write_text(json.dumps(picks, indent=1, ensure_ascii=False), encoding="utf-8")
    tot = sum(roles.values()) or 1
    if mix:
        print("shot mix of the picks vs the reference:")
        for k in sorted(set(mix) | set(roles)):
            print(f"  {k:9} {roles.get(k, 0) / tot:5.0%}  (reference {mix.get(k, 0):.0%})")
    if a.credits:
        write_credits(a.credits, picks)
        print(f"credits -> {a.credits}")
    print(f"-> {root / 'picks.json'}, sheets in {sheets}")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("vision")
    v.add_argument("broll")
    v.add_argument("--plan")
    p = sub.add_parser("pick")
    p.add_argument("broll")
    p.add_argument("--plan")
    p.add_argument("--before", help='{"s01": {"image": "frame.jpg", "label": "what the old version showed"}}')
    p.add_argument("--sheets")
    p.add_argument("--credits")
    a = ap.parse_args()
    {"vision": cmd_vision, "pick": cmd_pick}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
