#!/usr/bin/env python3
"""Where is this project?   tools/sv status
Reads manifest.json + the files on disk and prints the stage, what is done and the NEXT step, so a new chat (or the user
asking "is it done?") can pick up exactly where the work stopped."""
import glob, json, os, re

P = os.environ.get("PROJ") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
m = {}
try:
    m = json.load(open(os.path.join(P, "manifest.json")))
except Exception:
    pass
ex = lambda *p: os.path.exists(os.path.join(P, *p))
g = lambda pat: sorted(glob.glob(os.path.join(P, pat)))

steps = [
    ("brief", bool(m.get("content_mode")), "write the user's answers into manifest.json (brief, content_mode, target_min)"),
    ("references", len(g("research/ref/*.mp4")) >= 4 or ex("research", "style.json"), "pick + download the 4 reference videos (references/scan.md §1)"),
    ("scan", ex("research", "scan", "compare.md") or ex("research", "style.json"), "tools/sv scan x4 + tools/sv compare"),
    ("style spec", ex("research", "STYLE_SPEC.md") and ex("research", "style.json"), "look at the sheets, write research/STYLE_SPEC.md + research/style.json"),
    ("script", ex("script", "script.md") or bool(g("vo/*.mp3") + g("vo/*.wav")), "write / save the script (references/build.md §1)"),
    ("voice", bool(g("vo/*.words.json")), "voice the parts + tools/sv words"),
    ("plan", ex("edit", "plan.json"), "source pictures + music, write edit/plan.json"),
    ("build", ex("studio", "public", "m", "mix.wav") and ex("edit", "build_report.md"), "tools/sv build (fix ERRORs, read WARNs)"),
    ("self-check", ex("qa", "report.md"), "tools/sv qa pre"),
    ("review", bool(g("qa/review_[0-9]*.md")), "tools/sv review 1 (then fix, rebuild, next round; max 3)"),
    ("match check", ex("qa", "match_fixes.md") or m.get("stage") in ("MATCHED", "RENDERED", "DELIVERED"),
     "draft render (tools/sv render out/draft.mp4 --scale=0.5), tools/sv match out/draft.mp4, write qa/match_fixes.md, fix (references/qa.md)"),
    ("render", m.get("stage") in ("RENDERED", "DELIVERED") or bool(m.get("video")), "tools/sv render, then tools/sv qa post <mp4>"),
    ("delivered", m.get("stage") == "DELIVERED", "write the notes file next to the MP4, set manifest stage DELIVERED, tell the user"),
]
print(f"PROJECT: {m.get('title', os.path.basename(P))}   channel {m.get('channel', '?')}   folder {P}")
print(f"manifest stage: {m.get('stage', '?')}   content: {m.get('content_mode') or '?'}   length: {m.get('target_min') or '?'} min")
nxt = None
for name, done, todo in steps:
    print(f"  [{'x' if done else ' '}] {name}")
    if not done and nxt is None:
        nxt = todo
br = os.path.join(P, "edit", "build_report.md")
if os.path.exists(br):
    t = open(br).read()
    e = re.search(r"## ERRORS \((\d+)\)", t); w = re.search(r"## WARNINGS \((\d+)\)", t)
    print(f"last build: {e.group(1) if e else '?'} errors, {w.group(1) if w else '?'} warnings")
qa = os.path.join(P, "qa", "report.md")
if os.path.exists(qa):
    t = open(qa).read()
    print(f"last self-check: {t.count('**FAIL**')} FAIL, {t.count('**WARN**')} WARN")
revs = g("qa/review_[0-9]*.md")
if revs:
    last = open(revs[-1]).read()
    v = re.search(r"VERDICT:\s*(\w+)", last)
    print(f"last review ({os.path.basename(revs[-1])}): {v.group(1) if v else '?'}")
if m.get("video"):
    print(f"video: {m['video']}")
print(f"\nNEXT: {nxt or 'nothing - the video is delivered'}")
